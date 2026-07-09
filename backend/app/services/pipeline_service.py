import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.schemas.backtest import BacktestRunRequest
from backend.app.services import analysis_service, backtest_service, experiment_service
from core.dsl.dsl_validator import validate_dsl
from database.models import (
    AnalysisReportModel,
    BacktestResult,
    Experiment,
    ExperimentLog,
    PipelineRun,
    StrategyScore,
    StrategyVersion,
    utc_now,
)
from knowledge import knowledge_engine


class ExperimentPipeline:
    def __init__(self, db: Session):
        self.db = db

    def run(
        self,
        experiment_id: str,
        symbols: list[str],
        start_date: str,
        end_date: str,
        initial_cash: float = 1_000_000,
        strategy_version_id: str | None = None,
        force_refresh: bool = False,
    ) -> dict[str, Any]:
        experiment = self.db.get(Experiment, experiment_id)
        if experiment is None:
            raise LookupError("Experiment not found")

        input_payload = {
            "experiment_id": experiment_id,
            "strategy_version_id": strategy_version_id,
            "symbols": symbols,
            "start_date": start_date,
            "end_date": end_date,
            "initial_cash": initial_cash,
            "force_refresh": force_refresh,
        }
        pipeline_run = PipelineRun(
            experiment_id=experiment_id,
            strategy_version_id=strategy_version_id,
            status="running",
            input_json=_json_dumps(input_payload),
            errors_json="[]",
            warnings_json="[]",
        )
        self.db.add(pipeline_run)
        experiment.status = "running"
        experiment_service.add_experiment_log(
            self.db,
            experiment_id=experiment_id,
            step="pipeline_started",
            message="Experiment pipeline started",
            level="info",
            commit=False,
        )
        self.db.commit()
        self.db.refresh(pipeline_run)

        warnings: list[str] = []
        dsl_validation: dict[str, Any] = {}
        strategy_version: StrategyVersion | None = None
        backtest_result: BacktestResult | None = None
        score: StrategyScore | None = None
        report: AnalysisReportModel | None = None
        knowledge_count = 0
        dna_count = 0
        knowledge_warnings: list[str] = []

        try:
            strategy_version, draft_warnings = self._resolve_strategy_version(experiment, strategy_version_id)
            warnings.extend(draft_warnings)
            pipeline_run.strategy_version_id = strategy_version.id

            experiment_service.add_experiment_log(
                self.db,
                experiment_id=experiment_id,
                step="dsl_validation_started",
                message=f"DSL validation started for strategy_version_id={strategy_version.id}",
                level="info",
                commit=False,
            )
            validation = validate_dsl(strategy_version.dsl_yaml)
            dsl_validation = validation.to_dict()
            warnings.extend(validation.warnings)
            if not validation.valid:
                strategy_version.validation_status = "invalid"
                return self._complete_failed(
                    pipeline_run=pipeline_run,
                    experiment=experiment,
                    errors=validation.errors,
                    warnings=warnings,
                    dsl_validation=dsl_validation,
                    failure_step="dsl_validation_failed",
                    failure_message="DSL validation failed: " + "; ".join(validation.errors),
                )

            strategy_version.validation_status = "valid"
            experiment_service.add_experiment_log(
                self.db,
                experiment_id=experiment_id,
                step="dsl_validation_completed",
                message="DSL validation completed",
                level="info",
                commit=False,
            )
            self.db.commit()

            experiment_service.add_experiment_log(
                self.db,
                experiment_id=experiment_id,
                step="backtest_started",
                message="Pipeline backtest stage started",
                level="info",
                commit=False,
            )
            self.db.commit()
            try:
                backtest_result, backtest_warnings = backtest_service.run_backtest_for_request(
                    self.db,
                    BacktestRunRequest(
                        experiment_id=experiment_id,
                        strategy_version_id=strategy_version.id,
                        symbols=symbols,
                        start_date=start_date,
                        end_date=end_date,
                        initial_cash=initial_cash,
                        force_refresh=force_refresh,
                    ),
                )
            except Exception as exc:
                return self._complete_failed(
                    pipeline_run=pipeline_run,
                    experiment=experiment,
                    errors=[str(exc)],
                    warnings=warnings,
                    dsl_validation=dsl_validation,
                    failure_step="backtest_failed",
                    failure_message=str(exc),
                )

            warnings.extend(backtest_warnings)
            pipeline_run.backtest_result_id = backtest_result.id
            experiment_service.add_experiment_log(
                self.db,
                experiment_id=experiment_id,
                step="backtest_completed",
                message=f"Pipeline backtest stage completed with backtest_result_id={backtest_result.id}",
                level="info",
                commit=False,
            )
            self.db.commit()

            try:
                score, report = analysis_service.run_analysis_for_backtest(self.db, backtest_result.id)
            except Exception as exc:
                return self._complete_failed(
                    pipeline_run=pipeline_run,
                    experiment=experiment,
                    errors=[str(exc)],
                    warnings=warnings,
                    dsl_validation=dsl_validation,
                    backtest_result=backtest_result,
                    failure_step="analysis_failed",
                    failure_message=str(exc),
                )

            pipeline_run.score_id = score.id
            pipeline_run.analysis_report_id = report.id
            experiment.status = "analyzed"
            try:
                knowledge_result = knowledge_engine.generate_knowledge_for_experiment(self.db, experiment_id)
                knowledge_count = knowledge_result.knowledge_count
                dna_count = knowledge_result.dna_count
                knowledge_warnings.extend(knowledge_result.warnings)
            except Exception as exc:
                message = f"Knowledge extraction warning: {exc}"
                warnings.append(message)
                knowledge_warnings.append(message)
                experiment_service.add_experiment_log(
                    self.db,
                    experiment_id=experiment_id,
                    step="knowledge_extraction_failed",
                    message=message,
                    level="warning",
                    commit=False,
                )
            experiment_service.add_experiment_log(
                self.db,
                experiment_id=experiment_id,
                step="pipeline_completed",
                message="Experiment pipeline completed",
                level="info",
                commit=False,
            )
            return self._complete_success(
                pipeline_run=pipeline_run,
                experiment=experiment,
                strategy_version=strategy_version,
                backtest_result=backtest_result,
                score=score,
                report=report,
                dsl_validation=dsl_validation,
                warnings=warnings,
                knowledge_count=knowledge_count,
                dna_count=dna_count,
                knowledge_warnings=knowledge_warnings,
            )
        except Exception as exc:
            return self._complete_failed(
                pipeline_run=pipeline_run,
                experiment=experiment,
                errors=[str(exc)],
                warnings=warnings,
                dsl_validation=dsl_validation,
                strategy_version=strategy_version,
                backtest_result=backtest_result,
                score=score,
                report=report,
                failure_step="pipeline_failed",
                failure_message=str(exc),
            )

    def _resolve_strategy_version(
        self,
        experiment: Experiment,
        strategy_version_id: str | None,
    ) -> tuple[StrategyVersion, list[str]]:
        if strategy_version_id:
            strategy_version = self.db.get(StrategyVersion, strategy_version_id)
            if strategy_version is None or strategy_version.experiment_id != experiment.id:
                raise ValueError("Strategy version not found for experiment")
            experiment_service.add_experiment_log(
                self.db,
                experiment_id=experiment.id,
                step="dsl_loaded",
                message=f"Loaded requested strategy_version_id={strategy_version.id}",
                level="info",
                commit=True,
            )
            return strategy_version, []

        latest = experiment_service.get_latest_strategy_version(self.db, experiment.id)
        if latest is not None:
            experiment_service.add_experiment_log(
                self.db,
                experiment_id=experiment.id,
                step="dsl_loaded",
                message=f"Loaded latest strategy_version_id={latest.id}",
                level="info",
                commit=True,
            )
            return latest, []

        if not (experiment.raw_prompt or "").strip():
            raise ValueError("Experiment has no StrategyVersion and no raw_prompt for DSL draft generation")

        draft = experiment_service.create_draft_strategy_version(self.db, experiment.id)
        strategy_version = self.db.get(StrategyVersion, draft["strategy_version_id"])
        if strategy_version is None:
            raise ValueError("DSL draft generation did not create a StrategyVersion")
        experiment_service.add_experiment_log(
            self.db,
            experiment_id=experiment.id,
            step="dsl_drafted",
            message=f"Generated draft strategy_version_id={strategy_version.id} from raw_prompt",
            level="info",
            commit=True,
        )
        return strategy_version, list(draft.get("warnings", []))

    def _complete_success(
        self,
        pipeline_run: PipelineRun,
        experiment: Experiment,
        strategy_version: StrategyVersion,
        backtest_result: BacktestResult,
        score: StrategyScore,
        report: AnalysisReportModel,
        dsl_validation: dict[str, Any],
        warnings: list[str],
        knowledge_count: int = 0,
        dna_count: int = 0,
        knowledge_warnings: list[str] | None = None,
    ) -> dict[str, Any]:
        knowledge_warnings = knowledge_warnings or []
        pipeline_run.status = "completed"
        pipeline_run.finished_at = utc_now()
        pipeline_run.errors_json = "[]"
        pipeline_run.warnings_json = _json_dumps(_dedupe(warnings))
        result = self._build_result(
            pipeline_run=pipeline_run,
            experiment=experiment,
            strategy_version=strategy_version,
            backtest_result=backtest_result,
            score=score,
            report=report,
            dsl_validation=dsl_validation,
            warnings=_dedupe(warnings),
            errors=[],
            knowledge_count=knowledge_count,
            dna_count=dna_count,
            knowledge_warnings=_dedupe(knowledge_warnings),
            include_logs=False,
        )
        pipeline_run.output_json = _json_dumps(result)
        self.db.commit()
        return self._with_logs(result, experiment.id)

    def _complete_failed(
        self,
        pipeline_run: PipelineRun,
        experiment: Experiment,
        errors: list[str],
        warnings: list[str],
        dsl_validation: dict[str, Any],
        failure_step: str,
        failure_message: str,
        strategy_version: StrategyVersion | None = None,
        backtest_result: BacktestResult | None = None,
        score: StrategyScore | None = None,
        report: AnalysisReportModel | None = None,
    ) -> dict[str, Any]:
        experiment.status = "failed"
        experiment_service.add_experiment_log(
            self.db,
            experiment_id=experiment.id,
            step=failure_step,
            message=failure_message,
            level="error",
            commit=False,
        )
        if failure_step != "pipeline_failed":
            experiment_service.add_experiment_log(
                self.db,
                experiment_id=experiment.id,
                step="pipeline_failed",
                message=failure_message,
                level="error",
                commit=False,
            )
        pipeline_run.status = "failed"
        pipeline_run.finished_at = utc_now()
        if strategy_version is not None:
            pipeline_run.strategy_version_id = strategy_version.id
        if backtest_result is not None:
            pipeline_run.backtest_result_id = backtest_result.id
        if score is not None:
            pipeline_run.score_id = score.id
        if report is not None:
            pipeline_run.analysis_report_id = report.id
        pipeline_run.errors_json = _json_dumps(_dedupe(errors))
        pipeline_run.warnings_json = _json_dumps(_dedupe(warnings))
        result = self._build_result(
            pipeline_run=pipeline_run,
            experiment=experiment,
            strategy_version=strategy_version,
            backtest_result=backtest_result,
            score=score,
            report=report,
            dsl_validation=dsl_validation,
            warnings=_dedupe(warnings),
            errors=_dedupe(errors),
            include_logs=False,
        )
        pipeline_run.output_json = _json_dumps(result)
        self.db.commit()
        return self._with_logs(result, experiment.id)

    def _build_result(
        self,
        pipeline_run: PipelineRun,
        experiment: Experiment,
        strategy_version: StrategyVersion | None,
        backtest_result: BacktestResult | None,
        score: StrategyScore | None,
        report: AnalysisReportModel | None,
        dsl_validation: dict[str, Any],
        warnings: list[str],
        errors: list[str],
        knowledge_count: int = 0,
        dna_count: int = 0,
        knowledge_warnings: list[str] | None = None,
        include_logs: bool = True,
    ) -> dict[str, Any]:
        knowledge_warnings = knowledge_warnings or []
        result = {
            "pipeline_run_id": pipeline_run.id,
            "experiment_id": experiment.id,
            "strategy_version_id": strategy_version.id if strategy_version else pipeline_run.strategy_version_id,
            "backtest_result_id": backtest_result.id if backtest_result else pipeline_run.backtest_result_id,
            "score_id": score.id if score else pipeline_run.score_id,
            "analysis_report_id": report.id if report else pipeline_run.analysis_report_id,
            "final_status": experiment.status,
            "dsl_validation": dsl_validation,
            "metrics": json.loads(backtest_result.metrics_json) if backtest_result else {},
            "score": analysis_service._score_to_dict(score)["score_detail"] if score else {},
            "report": analysis_service._report_to_dict(report)["report"] if report else {},
            "knowledge_count": knowledge_count,
            "dna_count": dna_count,
            "knowledge_warnings": knowledge_warnings,
            "warnings": warnings,
            "errors": errors,
            "logs": [],
        }
        if include_logs:
            result["logs"] = _logs_to_dicts(experiment_service.list_experiment_logs(self.db, experiment.id))
        return result

    def _with_logs(self, result: dict[str, Any], experiment_id: str) -> dict[str, Any]:
        result["logs"] = _logs_to_dicts(experiment_service.list_experiment_logs(self.db, experiment_id))
        return result


def run_pipeline(
    db: Session,
    experiment_id: str,
    symbols: list[str],
    start_date: str,
    end_date: str,
    initial_cash: float = 1_000_000,
    strategy_version_id: str | None = None,
    force_refresh: bool = False,
) -> dict[str, Any]:
    return ExperimentPipeline(db).run(
        experiment_id=experiment_id,
        symbols=symbols,
        start_date=start_date,
        end_date=end_date,
        initial_cash=initial_cash,
        strategy_version_id=strategy_version_id,
        force_refresh=force_refresh,
    )


def get_pipeline_summary(db: Session, experiment_id: str) -> dict[str, Any] | None:
    experiment = db.get(Experiment, experiment_id)
    if experiment is None:
        return None

    strategy_version = experiment_service.get_latest_strategy_version(db, experiment_id)
    backtest_result = db.scalar(
        select(BacktestResult)
        .where(BacktestResult.experiment_id == experiment_id)
        .order_by(BacktestResult.created_at.desc())
        .limit(1)
    )
    score = db.scalar(
        select(StrategyScore)
        .where(StrategyScore.experiment_id == experiment_id)
        .order_by(StrategyScore.created_at.desc())
        .limit(1)
    )
    report = db.scalar(
        select(AnalysisReportModel)
        .where(AnalysisReportModel.experiment_id == experiment_id)
        .order_by(AnalysisReportModel.created_at.desc())
        .limit(1)
    )

    return {
        "experiment": _experiment_to_dict(experiment),
        "latest_strategy_version": _strategy_version_to_dict(strategy_version) if strategy_version else None,
        "latest_backtest_result": _backtest_to_dict(backtest_result) if backtest_result else None,
        "latest_score": analysis_service._score_to_dict(score) if score else None,
        "latest_analysis_report": analysis_service._report_to_dict(report) if report else None,
        "logs": _logs_to_dicts(experiment_service.list_experiment_logs(db, experiment_id)),
    }


def _experiment_to_dict(experiment: Experiment) -> dict[str, Any]:
    return {
        "id": experiment.id,
        "project_id": experiment.project_id,
        "name": experiment.name,
        "hypothesis": experiment.hypothesis,
        "source_type": experiment.source_type,
        "raw_prompt": experiment.raw_prompt,
        "raw_response": experiment.raw_response,
        "status": experiment.status,
        "created_at": experiment.created_at,
        "updated_at": experiment.updated_at,
    }


def _strategy_version_to_dict(strategy_version: StrategyVersion) -> dict[str, Any]:
    return {
        "id": strategy_version.id,
        "experiment_id": strategy_version.experiment_id,
        "version": strategy_version.version,
        "dsl_yaml": strategy_version.dsl_yaml,
        "dsl_hash": strategy_version.dsl_hash,
        "validation_status": strategy_version.validation_status,
        "created_at": strategy_version.created_at,
    }


def _backtest_to_dict(backtest_result: BacktestResult) -> dict[str, Any]:
    return {
        "id": backtest_result.id,
        "experiment_id": backtest_result.experiment_id,
        "strategy_version_id": backtest_result.strategy_version_id,
        "start_date": backtest_result.start_date,
        "end_date": backtest_result.end_date,
        "symbols": json.loads(backtest_result.symbols),
        "initial_cash": backtest_result.initial_cash,
        "final_equity": backtest_result.final_equity,
        "total_return": backtest_result.total_return,
        "annual_return": backtest_result.annual_return,
        "max_drawdown": backtest_result.max_drawdown,
        "win_rate": backtest_result.win_rate,
        "trade_count": backtest_result.trade_count,
        "benchmark_return": backtest_result.benchmark_return,
        "metrics": json.loads(backtest_result.metrics_json),
        "warnings": json.loads(backtest_result.warnings_json),
        "created_at": backtest_result.created_at,
    }


def _logs_to_dicts(logs: list[ExperimentLog]) -> list[dict[str, Any]]:
    return [
        {
            "id": log.id,
            "experiment_id": log.experiment_id,
            "step": log.step,
            "message": log.message,
            "level": log.level,
            "created_at": log.created_at,
        }
        for log in logs
    ]


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def _dedupe(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        if value and value not in result:
            result.append(value)
    return result
