from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.agent.workflow_spec import export_workflow_json
from app.api import (
    routes_dashboard,
    routes_demo,
    routes_evaluation,
    routes_invoices,
    routes_pos,
    routes_reports,
    routes_reviews,
)
from app.config import settings
from app.database.seed import init_db, seed_purchase_orders
from app.database.session import SessionLocal


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_purchase_orders(db)
    finally:
        db.close()
    export_workflow_json()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Autonomous AI Agent for Intelligent Invoice Verification & Discrepancy Detection",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(routes_dashboard.router)
app.include_router(routes_invoices.router)
app.include_router(routes_pos.router)
app.include_router(routes_reviews.router)
app.include_router(routes_reports.router)
app.include_router(routes_demo.router)
app.include_router(routes_evaluation.router)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "gemini_configured": bool(settings.GEMINI_API_KEY.strip()),
        "extraction_mode": "gemini_api" if settings.GEMINI_API_KEY.strip() else "local_fallback_parser",
    }
