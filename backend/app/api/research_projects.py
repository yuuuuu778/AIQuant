from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.schemas.research_project import ResearchProjectCreate, ResearchProjectRead
from backend.app.services import research_project_service
from database.session import get_db


router = APIRouter(prefix="/research-projects", tags=["research-projects"])


@router.post("", response_model=ResearchProjectRead, status_code=201)
def create_research_project(payload: ResearchProjectCreate, db: Session = Depends(get_db)):
    return research_project_service.create_project(db, payload)


@router.get("", response_model=list[ResearchProjectRead])
def list_research_projects(db: Session = Depends(get_db)):
    return research_project_service.list_projects(db)


@router.get("/{project_id}", response_model=ResearchProjectRead)
def get_research_project(project_id: str, db: Session = Depends(get_db)):
    project = research_project_service.get_project(db, project_id)
    if project is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "PROJECT_NOT_FOUND", "message": "Research project not found"},
        )
    return project

