from fastapi import APIRouter

from backend.app.api import analysis, backtest, dashboard, data, dsl, experiments, knowledge, pipeline, research_projects


api_router = APIRouter()
api_router.include_router(analysis.router)
api_router.include_router(backtest.router)
api_router.include_router(dashboard.router)
api_router.include_router(data.router)
api_router.include_router(dsl.router)
api_router.include_router(knowledge.router)
api_router.include_router(pipeline.router)
api_router.include_router(research_projects.router)
api_router.include_router(experiments.router)
