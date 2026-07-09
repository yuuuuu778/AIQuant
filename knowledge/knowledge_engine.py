import hashlib
import json
from typing import Any

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.services.experiment_service import add_experiment_log
from core.dsl.dsl_schema import StrategyDSL
from database.models import (
    AnalysisReportModel,
    BacktestResult,
    Experiment,
    KnowledgeNode,
    StrategyDNA,
    StrategyScore,
    StrategyVersion,
)
from knowledge.dna_extractor import extract_strategy_dna
from knowledge.knowledge_schema import KnowledgeExtractionResult
from knowledge.pattern_rules import build_knowledge_node_drafts


def generate_knowledge_for_experiment(db: Session, experiment_id: str) -> KnowledgeExtractionResult:
    experiment = db.get(Experiment, experiment_id)
    if experiment is None:
        raise LookupError("Experiment not found")

    report = _latest_analysis_report(db, experiment_id)
    if report is None:
        raise ValueError("No analysis report found for experiment")
    score = db.get(StrategyScore, report.score_id)
    backtest_result = db.get(BacktestResult, report.backtest_result_id)
    strategy_version = db.get(StrategyVersion, report.strategy_version_id)
    if score is None or backtest_result is None or strategy_version is None:
        raise ValueError("Analysis report references missing score, backtest result, or strategy version")

    add_experiment_log(
        db,
        experiment_id=experiment_id,
        step="knowledge_extraction_started",
        message=f"Knowledge extraction started for analysis_report_id={report.id}",
        level="info",
        commit=False,
    )

    dna_result = extract_strategy_dna(
        dsl_yaml=strategy_version.dsl_yaml,
        strategy_score=score,
        analysis_report=report,
        backtest_result=backtest_result,
    )
    saved_dna = [
        _save_dna_item(db, item.to_dict(), experiment_id, strategy_version.id, backtest_result.id, score.id)
        for item in dna_result.dna_items
    ]

    metrics = json.loads(backtest_result.metrics_json)
    score_detail = json.loads(score.score_detail_json)
    report_payload = json.loads(report.report_json)
    dsl = StrategyDSL.model_validate(yaml.safe_load(strategy_version.dsl_yaml))
    node_drafts = build_knowledge_node_drafts(
        metrics=metrics,
        score_detail=score_detail,
        report=report_payload,
        dna_items=dna_result.dna_items,
        tags=list(dsl.tags),
    )
    saved_nodes = [
        node
        for node in (
            _save_knowledge_node(
                db=db,
                draft=draft.to_dict(),
                experiment_id=experiment_id,
                strategy_version_id=strategy_version.id,
                backtest_result_id=backtest_result.id,
                analysis_report_id=report.id,
                score_id=score.id,
            )
            for draft in node_drafts
        )
        if node is not None
    ]

    add_experiment_log(
        db,
        experiment_id=experiment_id,
        step="knowledge_extraction_completed",
        message=f"Knowledge extraction completed. dna_count={len(saved_dna)}, knowledge_count={len(saved_nodes)}",
        level="info",
        commit=False,
    )
    db.commit()

    return KnowledgeExtractionResult(
        experiment_id=experiment_id,
        dna_items=[_dna_to_dict(item) for item in saved_dna],
        knowledge_nodes=[_knowledge_node_to_dict(node) for node in saved_nodes],
        dna_count=len(saved_dna),
        knowledge_count=len(saved_nodes),
    )


def list_knowledge_nodes(
    db: Session,
    type: str | None = None,
    experiment_id: str | None = None,
    tag: str | None = None,
    min_confidence: float | None = None,
) -> list[dict[str, Any]]:
    query = select(KnowledgeNode).order_by(KnowledgeNode.created_at.desc())
    if type:
        query = query.where(KnowledgeNode.type == type)
    if experiment_id:
        query = query.where(KnowledgeNode.source_experiment_id == experiment_id)
    if min_confidence is not None:
        query = query.where(KnowledgeNode.confidence >= min_confidence)
    nodes = list(db.scalars(query).all())
    if tag:
        nodes = [node for node in nodes if tag in json.loads(node.tags_json)]
    return [_knowledge_node_to_dict(node) for node in nodes]


def list_strategy_dna(
    db: Session,
    experiment_id: str | None = None,
    factor: str | None = None,
    factor_type: str | None = None,
) -> list[dict[str, Any]]:
    query = select(StrategyDNA).order_by(StrategyDNA.created_at.desc())
    if experiment_id:
        query = query.where(StrategyDNA.experiment_id == experiment_id)
    if factor:
        query = query.where(StrategyDNA.factor == factor)
    if factor_type:
        query = query.where(StrategyDNA.factor_type == factor_type)
    return [_dna_to_dict(item) for item in db.scalars(query).all()]


def get_experiment_knowledge(db: Session, experiment_id: str) -> dict[str, Any] | None:
    if db.get(Experiment, experiment_id) is None:
        return None
    return {
        "experiment_id": experiment_id,
        "knowledge_nodes": list_knowledge_nodes(db, experiment_id=experiment_id),
        "strategy_dna": list_strategy_dna(db, experiment_id=experiment_id),
    }


def _latest_analysis_report(db: Session, experiment_id: str) -> AnalysisReportModel | None:
    return db.scalar(
        select(AnalysisReportModel)
        .where(AnalysisReportModel.experiment_id == experiment_id)
        .order_by(AnalysisReportModel.created_at.desc())
        .limit(1)
    )


def _save_dna_item(
    db: Session,
    item: dict[str, Any],
    experiment_id: str,
    strategy_version_id: str,
    backtest_result_id: str,
    score_id: str,
) -> StrategyDNA:
    existing = db.scalar(
        select(StrategyDNA)
        .where(StrategyDNA.experiment_id == experiment_id)
        .where(StrategyDNA.strategy_version_id == strategy_version_id)
        .where(StrategyDNA.backtest_result_id == backtest_result_id)
        .where(StrategyDNA.score_id == score_id)
        .where(StrategyDNA.factor == item["factor"])
        .where(StrategyDNA.factor_type == item["factor_type"])
        .limit(1)
    )
    if existing is not None:
        return existing
    model = StrategyDNA(
        experiment_id=experiment_id,
        strategy_version_id=strategy_version_id,
        backtest_result_id=backtest_result_id,
        score_id=score_id,
        factor=item["factor"],
        factor_type=item["factor_type"],
        weight=item["weight"],
        evidence_json=_json_dumps(item.get("evidence") or {}),
    )
    db.add(model)
    db.flush()
    return model


def _save_knowledge_node(
    db: Session,
    draft: dict[str, Any],
    experiment_id: str,
    strategy_version_id: str,
    backtest_result_id: str,
    analysis_report_id: str,
    score_id: str,
) -> KnowledgeNode | None:
    content_hash = compute_knowledge_content_hash(
        source_experiment_id=experiment_id,
        type=draft["type"],
        title=draft["title"],
        content=draft["content"],
    )
    existing = db.scalar(
        select(KnowledgeNode)
        .where(KnowledgeNode.source_experiment_id == experiment_id)
        .where(KnowledgeNode.content_hash == content_hash)
        .limit(1)
    )
    if existing is not None:
        return None
    model = KnowledgeNode(
        type=draft["type"],
        title=draft["title"],
        content=draft["content"],
        confidence=float(draft["confidence"]),
        source_experiment_id=experiment_id,
        source_strategy_version_id=strategy_version_id,
        source_backtest_result_id=backtest_result_id,
        source_analysis_report_id=analysis_report_id,
        source_score_id=score_id,
        tags_json=_json_dumps(draft.get("tags") or []),
        evidence_json=_json_dumps(draft.get("evidence") or {}),
        content_hash=content_hash,
    )
    db.add(model)
    db.flush()
    return model


def compute_knowledge_content_hash(source_experiment_id: str, type: str, title: str, content: str) -> str:
    payload = {
        "source_experiment_id": source_experiment_id,
        "type": type,
        "title": title,
        "content": content,
    }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _knowledge_node_to_dict(node: KnowledgeNode) -> dict[str, Any]:
    return {
        "id": node.id,
        "type": node.type,
        "title": node.title,
        "content": node.content,
        "confidence": node.confidence,
        "source_experiment_id": node.source_experiment_id,
        "source_strategy_version_id": node.source_strategy_version_id,
        "source_backtest_result_id": node.source_backtest_result_id,
        "source_analysis_report_id": node.source_analysis_report_id,
        "source_score_id": node.source_score_id,
        "tags": json.loads(node.tags_json),
        "evidence": json.loads(node.evidence_json),
        "content_hash": node.content_hash,
        "created_at": node.created_at,
    }


def _dna_to_dict(item: StrategyDNA) -> dict[str, Any]:
    return {
        "id": item.id,
        "experiment_id": item.experiment_id,
        "strategy_version_id": item.strategy_version_id,
        "backtest_result_id": item.backtest_result_id,
        "score_id": item.score_id,
        "factor": item.factor,
        "factor_type": item.factor_type,
        "weight": item.weight,
        "evidence": json.loads(item.evidence_json),
        "created_at": item.created_at,
    }


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)

