from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from redis import Redis
from app.core.config import settings
from app.db.session import engine
from app.graph.client import driver
from app.workers.celery_app import app as celery
router = APIRouter()

def postgres():
    with engine.connect() as c:
        return bool(c.execute(text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname='vector')")).scalar())

def neo4j():
    with driver() as d:
        d.verify_connectivity()
    return True

def redis():
    with Redis.from_url(settings.redis_url, socket_connect_timeout=2, socket_timeout=2) as client:
        return client.ping()

def worker():
    return bool(celery.control.inspect(timeout=2).ping())

@router.get("/health")
def health(request: Request):
    checks = {}
    probes = [("postgres_pgvector", postgres)]
    if not settings.cloud_demo_database_url:
        probes += [("neo4j", neo4j), ("redis", redis), ("worker", worker)]
    for name, probe in probes:
        try:
            checks[name] = "ok" if probe() else "unavailable"
        except Exception:
            checks[name] = "unavailable"
    ok = all(v == "ok" for v in checks.values())
    body = {"status": "ok" if ok else "degraded", "dependencies": checks}
    if not ok:
        body["error"] = {"code":"DEPENDENCY_UNAVAILABLE", "message":"Required dependency unavailable", "details":[], "correlation_id":request.state.correlation_id}
    return JSONResponse(body, status_code=200 if ok else 503)
