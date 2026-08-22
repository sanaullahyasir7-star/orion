"""FastAPI application: auth, audit logging, rate limiting, approvals."""
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from orion.core.database import Base, SessionLocal, engine, get_db
from orion.core.orchestrator import Orchestrator
from orion.models.security import Approval, AuditLog, User
from orion.utils.security import (
    create_access_token,
    get_current_user,
    hash_password,
    rate_limiter,
)
from orion.core.config import settings

HTML_PATH = Path(__file__).parent / "static" / "index.html"

def seed_admin() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if not db.query(User).filter_by(username=settings.ADMIN_USERNAME).first():
            db.add(User(
                username=settings.ADMIN_USERNAME,
                hashed_password=hash_password(settings.ADMIN_PASSWORD),
                permission="DEPLOY_REQUIRES_APPROVAL",
            ))
            db.commit()
    finally:
        db.close()

def create_app() -> FastAPI:
    app = FastAPI(title="ORION", version=settings.VERSION)
    seed_admin()

    @app.middleware("http")
    async def audit_middleware(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/") and request.url.path != "/api/token":
            db = SessionLocal()
            try:
                db.add(AuditLog(
                    username="anonymous",
                    action=request.method,
                    path=request.url.path,
                    status_code=response.status_code,
                ))
                db.commit()
            finally:
                db.close()
        return response

    @app.get("/", response_class=HTMLResponse)
    def serve_dashboard():
        return HTML_PATH.read_text(encoding="utf-8")

    @app.get("/api/health")
    def health():
        return {"status": "ok", "project": settings.PROJECT_NAME}

    @app.post("/api/token")
    def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
        from orion.utils.security import verify_password
        user = db.query(User).filter_by(username=form.username).first()
        if not user or not verify_password(form.password, user.hashed_password):
            raise HTTPException(status_code=401, detail="Bad credentials.")
        return {"access_token": create_access_token(user.username), "token_type": "bearer"}

    @app.get("/api/investigations")
    def list_investigations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
        rate_limiter.check(user.username)
        from orion.models.investigation import Investigation
        rows = db.query(Investigation).order_by(Investigation.created_at.desc()).limit(20).all()
        return [{"id": r.id, "status": r.status, "project_id": r.project_id} for r in rows]

    @app.post("/api/investigations/{investigation_id}/request_apply")
    def request_apply(investigation_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
        rate_limiter.check(user.username)
        orch = Orchestrator(db)
        approval = orch.request_apply_config(investigation_id)
        return {"approval_id": approval.id, "status": approval.status}

    @app.get("/api/approvals")
    def list_approvals(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
        rate_limiter.check(user.username)
        rows = db.query(Approval).order_by(Approval.created_at.desc()).all()
        return [
            {
                "id": r.id, "action": r.action, "reason": r.reason,
                "expected_result": str(r.expected_result), "risk": r.risk,
                "rollback_plan": r.rollback_plan, "estimated_cost": r.estimated_cost,
                "status": r.status,
            }
            for r in rows
        ]

    @app.post("/api/approvals/{approval_id}/approve")
    def approve(approval_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
        rate_limiter.check(user.username)
        if user.permission not in ("DEPLOY_REQUIRES_APPROVAL",):
            raise HTTPException(status_code=403, detail="Insufficient permission.")
        orch = Orchestrator(db)
        approval = orch.mark_approved(approval_id)
        return {"approval_id": approval.id, "status": approval.status}

    return app

app = create_app()
