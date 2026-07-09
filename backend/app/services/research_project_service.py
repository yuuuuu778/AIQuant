from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import ResearchProject
from backend.app.schemas.research_project import ResearchProjectCreate


def create_project(db: Session, payload: ResearchProjectCreate) -> ResearchProject:
    project = ResearchProject(**payload.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def list_projects(db: Session) -> list[ResearchProject]:
    return list(db.scalars(select(ResearchProject).order_by(ResearchProject.created_at.desc())).all())


def get_project(db: Session, project_id: str) -> ResearchProject | None:
    return db.get(ResearchProject, project_id)

