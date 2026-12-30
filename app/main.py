import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime
from urllib.error import URLError
from urllib.request import Request, urlopen

from fastapi import Depends, FastAPI, HTTPException, Request as FastAPIRequest
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import STATIC_DIR, TEMPLATE_DIR, settings
from app.database import AuditLog, Incident, Playbook, SessionLocal, User, create_tables
from app.engine.executor import PlaybookError, execute_playbook, load_playbooks
from app.engine.policy import decide

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
templates = Jinja2Templates(directory=str(TEMPLATE_DIR))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    create_tables()
    seed_data()
    yield


app = FastAPI(title=settings.app_name, version="1.0.0", description="Automação governada de operações de infraestrutura.", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def seed_data() -> None:
    with SessionLocal() as db:
        catalog = load_playbooks()
        for item in catalog.values():
            playbook = db.scalar(select(Playbook).where(Playbook.name == item["id"]))
            if playbook is None:
                playbook = Playbook(name=item["id"])
                db.add(playbook)
            playbook.title = item["title"]
            playbook.description = item["description"]
            playbook.risk = item["risk"]
            playbook.automatic = item["automatic"]
            playbook.estimated_minutes = item["estimated_minutes"]
        for username, role in (("system", "system"), (settings.approval_actor, "approver")):
            user = db.scalar(select(User).where(User.username == username))
            if user is None:
                db.add(User(username=username, role=role))
            else:
                user.role = role
        db.commit()
        if db.scalar(select(func.count(AuditLog.id))) == 0:
            examples = [
                (101, "collect_diag", "Baixo", "system", None, "Concluído", "Exemplo histórico\n$ uptime\n 14:02:01 up 12 days, 2 users, load average: 0.08, 0.04, 0.01"),
                (102, "cleanup_disk", "Baixo", "on-call", None, "Concluído", "Exemplo histórico\nEspaço liberado: 5242880 bytes"),
                (103, "restart_nginx", "Médio", "system", "ops-admin", "Concluído", "Exemplo histórico\nHTTP 200"),
            ]
            for incident_id, pb_id, risk, actor, approver, status, output in examples:
                pb = db.scalar(select(Playbook).where(Playbook.name == pb_id))
                incident = db.get(Incident, incident_id)
                if not incident:
                    incident = Incident(
                        id=incident_id,
                        playbook_id=pb.id,
                        status=status,
                        triggered_by=actor,
                        approved_by=approver,
                        created_at=datetime.utcnow(),
                        completed_at=datetime.utcnow(),
                        output=output,
                    )
                    db.add(incident)
                db.add(AuditLog(
                    incident_id=incident_id,
                    playbook_name=pb_id,
                    risk=risk,
                    triggered_by=actor,
                    approved_by=approver,
                    status=status,
                    output=output,
                    timestamp=datetime.utcnow(),
                ))
            db.commit()


class IncidentRequest(BaseModel):
    playbook_id: str = Field(min_length=1, max_length=100)
    triggered_by: str = Field(default="operator", min_length=1, max_length=100)


class ActorRequest(BaseModel):
    actor: str = Field(default="ops-admin", min_length=1, max_length=100)


def notify(message: str) -> None:
    if not settings.alert_webhook_url:
        return
    if settings.alert_webhook_platform not in {"discord", "telegram", "generic"}:
        logger.error("ALERT_WEBHOOK_PLATFORM inválida: %s", settings.alert_webhook_platform)
        return
    if settings.alert_webhook_platform == "discord":
        payload = {"content": message}
    elif settings.alert_webhook_platform == "telegram":
        if not settings.alert_telegram_chat_id:
            logger.error("ALERT_TELEGRAM_CHAT_ID é obrigatório para alertas Telegram")
            return
        payload = {"chat_id": settings.alert_telegram_chat_id, "text": message}
    else:
        payload = {"text": message}
    request = Request(
        settings.alert_webhook_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=5) as response:
            if not 200 <= response.status < 300:
                logger.error("Webhook retornou HTTP %s", response.status)
    except (URLError, TimeoutError, OSError):
        logger.exception("Falha ao enviar alerta webhook")


def write_audit(db: Session, incident: Incident) -> None:
    db.add(AuditLog(
        incident_id=incident.id,
        playbook_name=incident.playbook.name,
        risk=incident.playbook.risk,
        triggered_by=incident.triggered_by,
        approved_by=incident.approved_by,
        status=incident.status,
        output=incident.output,
    ))


def run_incident(db: Session, incident: Incident) -> None:
    incident.status = "Executando"
    db.commit()
    try:
        incident.output = execute_playbook(incident.playbook.name)
        incident.status = "Concluído"
    except PlaybookError as exc:
        incident.output = str(exc)
        incident.status = "Falhou"
        logger.warning("Playbook %s falhou: %s", incident.playbook.name, exc)
    incident.completed_at = datetime.utcnow()
    write_audit(db, incident)
    db.commit()
    notify("OpsPilot: incidente #" + str(incident.id) + " — " + incident.status)


def incident_json(item: Incident) -> dict:
    return {
        "id": item.id,
        "playbook_id": item.playbook.name,
        "playbook_title": item.playbook.title,
        "risk": item.playbook.risk,
        "status": item.status,
        "triggered_by": item.triggered_by,
        "approved_by": item.approved_by,
        "created_at": item.created_at.isoformat(),
        "output": item.output,
    }


@app.get("/", response_class=HTMLResponse)
def dashboard(request: FastAPIRequest, db: Session = Depends(get_db)):
    incidents = db.scalars(select(Incident).order_by(Incident.created_at.desc()).limit(8)).all()
    pending = db.scalars(select(Incident).where(Incident.status == "Aguardando Aprovação").order_by(Incident.created_at.desc())).all()
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={"incidents": incidents, "pending": pending, "app_name": settings.app_name},
    )


@app.get("/audit", response_class=HTMLResponse)
def audit_page(request: FastAPIRequest, db: Session = Depends(get_db)):
    entries = db.scalars(select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(200)).all()
    return templates.TemplateResponse(request=request, name="audit.html", context={"entries": entries, "app_name": settings.app_name})


@app.get("/playbooks", response_class=HTMLResponse)
def playbooks_page(request: FastAPIRequest, db: Session = Depends(get_db)):
    items = db.scalars(select(Playbook).order_by(Playbook.name)).all()
    return templates.TemplateResponse(request=request, name="playbooks.html", context={"playbooks": items, "app_name": settings.app_name})


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "opspilot-core"}


@app.get("/api/playbooks")
def list_playbooks(db: Session = Depends(get_db)):
    items = db.scalars(select(Playbook).order_by(Playbook.name)).all()
    return [{"id": item.name, "title": item.title, "description": item.description, "risk": item.risk,
             "automatic": item.automatic, "estimated_minutes": item.estimated_minutes} for item in items]


@app.get("/api/incidents")
def list_incidents(db: Session = Depends(get_db)):
    return [incident_json(item) for item in db.scalars(select(Incident).order_by(Incident.created_at.desc()).limit(100)).all()]


@app.get("/api/stats")
def stats(db: Session = Depends(get_db)):
    all_incidents = db.scalars(select(Incident)).all()
    terminal = [item for item in all_incidents if item.status in {"Concluído", "Falhou"}]
    completed = sum(item.status == "Concluído" for item in terminal)
    total = len(terminal)
    pending = sum(item.status == "Aguardando Aprovação" for item in all_incidents)
    saved_hours = sum(item.playbook.estimated_minutes for item in all_incidents if item.status == "Concluído") / 60
    recent = db.scalars(select(Incident).order_by(Incident.created_at.desc()).limit(12)).all()
    return {
        "resolved": completed,
        "success_rate": round(completed / total * 100, 1) if total else 0,
        "pending_approval": pending,
        "hours_saved": round(saved_hours, 1),
        "recent": [{"label": item.created_at.strftime("%d/%m %H:%M"), "status": item.status, "playbook": item.playbook.title} for item in reversed(recent)],
    }


@app.get("/api/audit")
def list_audit(db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(200)).all()
    return [{
        "id": row.id, "incident_id": row.incident_id, "timestamp": row.timestamp.isoformat(),
        "playbook": row.playbook_name, "risk": row.risk, "triggered_by": row.triggered_by,
        "approved_by": row.approved_by, "status": row.status, "output": row.output,
    } for row in rows]


@app.post("/api/incidents", status_code=201)
def trigger_incident(payload: IncidentRequest, db: Session = Depends(get_db)):
    playbook = db.scalar(select(Playbook).where(Playbook.name == payload.playbook_id))
    if not playbook:
        raise HTTPException(status_code=404, detail="Playbook não encontrado.")
    incident = Incident(playbook_id=playbook.id, status="Novo", triggered_by=payload.triggered_by)
    db.add(incident)
    db.commit()
    db.refresh(incident)
    decision = decide(playbook.risk, playbook.automatic)
    if decision.execute_now:
        run_incident(db, incident)
    else:
        incident.status = decision.status
        incident.output = "A execução está bloqueada até aprovação de um operador autorizado."
        write_audit(db, incident)
        db.commit()
        notify("OpsPilot: incidente #" + str(incident.id) + " aguarda aprovação — " + playbook.title)
    return incident_json(incident)


@app.post("/api/incidents/{incident_id}/approve")
def approve_incident(incident_id: int, payload: ActorRequest, db: Session = Depends(get_db)):
    incident = db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incidente não encontrado.")
    if incident.status != "Aguardando Aprovação":
        raise HTTPException(status_code=409, detail="Incidente não está aguardando aprovação.")
    incident.approved_by = payload.actor
    incident.output += "\n\nAprovado por " + payload.actor + ".\n"
    db.commit()
    run_incident(db, incident)
    return incident_json(incident)


@app.post("/api/incidents/{incident_id}/reject")
def reject_incident(incident_id: int, payload: ActorRequest, db: Session = Depends(get_db)):
    incident = db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incidente não encontrado.")
    if incident.status != "Aguardando Aprovação":
        raise HTTPException(status_code=409, detail="Incidente não está aguardando aprovação.")
    incident.approved_by = payload.actor
    incident.status = "Recusado"
    incident.completed_at = datetime.utcnow()
    incident.output += "\n\nExecução recusada por " + payload.actor + "."
    write_audit(db, incident)
    db.commit()
    notify("OpsPilot: incidente #" + str(incident.id) + " — execução recusada por " + payload.actor)
    return incident_json(incident)


@app.get("/{path:path}")
def legacy_redirect(path: str):
    if path == "favicon.ico":
        return RedirectResponse("/")
    raise HTTPException(status_code=404, detail="Página não encontrada.")
