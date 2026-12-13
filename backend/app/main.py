import json
import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.config import settings
from app.rate_limit import limiter
from app.auth import decode_access_token
from app.api.documents import router as documents_router
from app.api.dashboard import router as dashboard_router
from app.api.export import router as export_router
from app.api.auth import router as auth_router
from sqlalchemy import text
from app.db import SessionLocal
from datetime import datetime, timezone
import os
import subprocess
import sys
from contextlib import asynccontextmanager


# Structured JSON logger
logger = logging.getLogger("doc_agent")
logging.basicConfig(level=logging.INFO)

worker_process = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global worker_process

    backend_dir = os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))
    )

    logger.info("Starting background document worker...")

    worker_process = subprocess.Popen(
        [sys.executable, "-m", "app.worker"],
        cwd=backend_dir,
    )

    try:
        yield
    finally:
        if worker_process and worker_process.poll() is None:
            logger.info("Stopping background document worker...")
            worker_process.terminate()

            try:
                worker_process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                worker_process.kill()
                worker_process.wait()


app = FastAPI(
    title="Document Processing Agent API",
    version="0.1.0",
    lifespan=lifespan,
)
app.state.limiter = limiter


def rate_limit_exceeded_handler(
    request: Request,
    exc: RateLimitExceeded,
):
    return JSONResponse(
        status_code=429,
        content={
            "error": (
                "Too many requests. Please slow down "
                "and try again shortly."
            )
        },
    )


app.add_exception_handler(
    RateLimitExceeded,
    rate_limit_exceeded_handler,
)

async def global_exception_handler(
    request: Request,
    exc: Exception,
):
    request_id = getattr(request.state, "request_id", "unknown")

    logger.error(
        json.dumps(
            {
                "event": "unhandled_exception",
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "error_type": type(exc).__name__,
            }
        ),
        exc_info=(type(exc), exc, exc.__traceback__),
    )

    return JSONResponse(
        status_code=500,
        content={
            "error": "An unexpected server error occurred. Please try again later.",
            "request_id": request_id,
        },
    )


app.add_exception_handler(Exception, global_exception_handler)

app.add_middleware(SlowAPIMiddleware)


@app.middleware("http")
async def structured_request_logging(request: Request, call_next):
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id

    start_time = time.perf_counter()
    status_code = 500
    user_id = None

    # Extract user ID from a valid bearer token without logging the token.
    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")

    if scheme.lower() == "bearer" and token.strip():
        payload = decode_access_token(token.strip())
        if payload:
            user_id = payload.get("sub")

    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response

    except Exception:
        logger.exception(
            json.dumps(
                {
                    "event": "request_exception",
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "user_id": user_id,
                }
            )
        )
        raise

    finally:
        duration_ms = round(
            (time.perf_counter() - start_time) * 1000,
            2,
        )

        logger.info(
            json.dumps(
                {
                    "event": "http_request",
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                    "user_id": user_id,
                }
            )
        )


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3002",
        "http://127.0.0.1:3002",
        settings.FRONTEND_ORIGIN.rstrip("/"),
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(documents_router)
app.include_router(dashboard_router)
app.include_router(export_router)
app.include_router(auth_router)


@app.get("/api/health")
def get_health():
    db_status = "unavailable"
    worker_status = "unavailable"
    worker_age_seconds = None

    if SessionLocal is not None:
        db = SessionLocal()
        try:
            # Check database connectivity.
            db.execute(text("SELECT 1"))
            db_status = "ok"

            # Check worker heartbeat.
            result = db.execute(
                text("SELECT beat_at FROM worker_heartbeat WHERE id = 1")
            ).scalar_one_or_none()

            if result is not None:
                now = datetime.now(timezone.utc)

                # Ensure the heartbeat timestamp is timezone-aware.
                if result.tzinfo is None:
                    result = result.replace(tzinfo=timezone.utc)

                worker_age_seconds = max(
                    0,
                    int((now - result).total_seconds()),
                )

                worker_status = (
                    "ok" if worker_age_seconds <= 120 else "stale"
                )
            else:
                worker_status = "missing"

        except Exception:
            logger.exception(
                json.dumps(
                    {
                        "event": "health_check_error",
                    }
                )
            )
            db_status = "unavailable"
            worker_status = "unavailable"
            db_status = "unavailable"
            worker_status = "unavailable"

        finally:
            db.close()

    overall_status = (
        "ok"
        if db_status == "ok" and worker_status == "ok"
        else "degraded"
    )

    return {
        "status": overall_status,
        "version": "0.1.0",
        "database": db_status,
        "worker": worker_status,
        "worker_age_seconds": worker_age_seconds,
    }