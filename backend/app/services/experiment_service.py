from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.dsl.dsl_draft_generator import generate_dsl_draft
from core.dsl.dsl_hash import compute_dsl_hash
from core.dsl.dsl_validator import validate_dsl
from database.models import Experiment, ExperimentLog, ResearchProject, StrategyVersion
from backend.app.schemas.experiment import ExperimentCreate


def add_experiment_log(
    db: Session,
    experiment_id: str,
    step: str,
    message: str,
    level: str = "info",
    commit: bool = True,
) -> ExperimentLog:
    log = ExperimentLog(
        experiment_id=experiment_id,
        step=step,
        message=message,
        level=level,
    )
    db.add(log)
    if commit:
        db.commit()
        db.refresh(log)
    return log


def create_experiment(db: Session, payload: ExperimentCreate) -> Experiment:
    if db.get(ResearchProject, payload.project_id) is None:
        raise ValueError("Research project not found")

    experiment = Experiment(**payload.model_dump(), status="draft")
    db.add(experiment)
    db.flush()
    add_experiment_log(
        db,
        experiment_id=experiment.id,
        step="experiment.create",
        message="Experiment created",
        level="info",
        commit=False,
    )
    db.commit()
    db.refresh(experiment)
    return experiment


def list_experiments(db: Session) -> list[Experiment]:
    return list(db.scalars(select(Experiment).order_by(Experiment.created_at.desc())).all())


def get_experiment(db: Session, experiment_id: str) -> Experiment | None:
    return db.get(Experiment, experiment_id)


def add_strategy_version(db: Session, experiment_id: str, dsl_yaml: str) -> StrategyVersion:
    experiment = db.get(Experiment, experiment_id)
    if experiment is None:
        raise LookupError("Experiment not found")

    validation = validate_dsl(dsl_yaml)
    if not validation.valid:
        add_experiment_log(
            db,
            experiment_id=experiment_id,
            step="dsl.validate",
            message="Invalid DSL: " + "; ".join(validation.errors),
            level="error",
            commit=True,
        )
        raise ValueError("; ".join(validation.errors))

    if validation.warnings:
        add_experiment_log(
            db,
            experiment_id=experiment_id,
            step="dsl.validate",
            message="DSL validation warnings: " + "; ".join(validation.warnings),
            level="warning",
            commit=False,
        )

    latest_version = db.scalar(
        select(func.max(StrategyVersion.version)).where(StrategyVersion.experiment_id == experiment_id)
    )
    next_version = int(latest_version or 0) + 1
    strategy_version = StrategyVersion(
        experiment_id=experiment_id,
        version=next_version,
        dsl_yaml=dsl_yaml,
        dsl_hash=compute_dsl_hash(dsl_yaml),
        validation_status="valid",
    )
    db.add(strategy_version)
    experiment.status = "ready"
    add_experiment_log(
        db,
        experiment_id=experiment_id,
        step="dsl.save",
        message=f"DSL version {next_version} saved and validated",
        level="info",
        commit=False,
    )
    db.commit()
    db.refresh(strategy_version)
    return strategy_version


def create_draft_strategy_version(
    db: Session,
    experiment_id: str,
    natural_language_text: str | None = None,
) -> dict:
    experiment = db.get(Experiment, experiment_id)
    if experiment is None:
        raise LookupError("Experiment not found")

    source_text = (natural_language_text or experiment.raw_prompt or "").strip()
    if not source_text:
        add_experiment_log(
            db,
            experiment_id=experiment_id,
            step="dsl.draft",
            message="Cannot generate DSL draft because no natural language text or raw_prompt was provided",
            level="error",
            commit=True,
        )
        raise ValueError("natural_language_text is required when experiment.raw_prompt is empty")

    draft = generate_dsl_draft(source_text)
    validation = validate_dsl(draft.draft_dsl_yaml)

    latest_version = db.scalar(
        select(func.max(StrategyVersion.version)).where(StrategyVersion.experiment_id == experiment_id)
    )
    next_version = int(latest_version or 0) + 1
    strategy_version = StrategyVersion(
        experiment_id=experiment_id,
        version=next_version,
        dsl_yaml=draft.draft_dsl_yaml,
        dsl_hash=compute_dsl_hash(draft.draft_dsl_yaml),
        validation_status="draft",
    )
    db.add(strategy_version)
    experiment.status = "ready" if validation.valid else "draft"
    add_experiment_log(
        db,
        experiment_id=experiment_id,
        step="dsl.draft",
        message=f"DSL draft version {next_version} generated from natural language text",
        level="info",
        commit=False,
    )
    if validation.errors:
        add_experiment_log(
            db,
            experiment_id=experiment_id,
            step="dsl.validate",
            message="Draft DSL validation errors: " + "; ".join(validation.errors),
            level="error",
            commit=False,
        )
    if validation.warnings or draft.warnings:
        combined_warnings = list(dict.fromkeys([*draft.warnings, *validation.warnings]))
        add_experiment_log(
            db,
            experiment_id=experiment_id,
            step="dsl.validate",
            message="Draft DSL validation warnings: " + "; ".join(combined_warnings),
            level="warning",
            commit=False,
        )
    db.commit()
    db.refresh(strategy_version)

    return {
        "strategy_version_id": strategy_version.id,
        "draft_dsl_yaml": draft.draft_dsl_yaml,
        "validation_result": validation.to_dict(),
        "missing_fields": draft.missing_fields,
        "warnings": list(dict.fromkeys([*draft.warnings, *validation.warnings])),
    }


def get_latest_strategy_version(db: Session, experiment_id: str) -> StrategyVersion | None:
    return db.scalar(
        select(StrategyVersion)
        .where(StrategyVersion.experiment_id == experiment_id)
        .order_by(StrategyVersion.version.desc())
        .limit(1)
    )


def list_experiment_logs(db: Session, experiment_id: str) -> list[ExperimentLog]:
    return list(
        db.scalars(
            select(ExperimentLog)
            .where(ExperimentLog.experiment_id == experiment_id)
            .order_by(ExperimentLog.created_at.asc())
        ).all()
    )
