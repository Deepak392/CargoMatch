import json
import logging
import time
from uuid import uuid4
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from app.api.routes.health import router
from app.api.routes.data import router as data_router
from app.api.routes.shipments import router as shipment_router
from app.core.config import settings

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("cargomatch")

def create_app():
    app = FastAPI(title="CargoMatch", version="0.3.0")
    app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin], allow_methods=["GET", "POST"], allow_headers=["Content-Type", "Authorization"], expose_headers=["X-Correlation-ID"])
    def error(request, status, code, message):
        return JSONResponse({"error":{"code":code,"message":message,"details":[],"correlation_id":request.state.correlation_id}}, status_code=status)
    @app.middleware("http")
    async def correlation(request: Request, call_next):
        request.state.correlation_id = str(uuid4())
        start = time.monotonic()
        try:
            response = await call_next(request)
        except Exception:
            response = error(request, 500, "INTERNAL_ERROR", "Unexpected server error")
        response.headers["X-Correlation-ID"] = request.state.correlation_id
        log.info(json.dumps({"correlation_id":request.state.correlation_id,"method":request.method,"status":response.status_code,"latency_ms":round((time.monotonic()-start)*1000,2)}))
        return response
    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        return error(request, exc.status_code, "HTTP_ERROR", "Request could not be completed")
    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        return error(request, 422, "VALIDATION_ERROR", "Invalid request")
    app.include_router(router)
    app.include_router(data_router)
    app.include_router(shipment_router)
    @app.get("/api/v1/info")
    def info():
        return {"name":"CargoMatch", "phase":3, "prototype":True}
    return app

app = create_app()
