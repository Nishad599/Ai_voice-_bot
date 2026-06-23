import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database.engine import engine
from app.services.qdrant_service import qdrant_service
from app.services.redis_service import redis_service


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Lifespan context manager to handle app startup and shutdown events."""
    # Startup tasks:
    # 1. Connect to Redis pool
    await redis_service.connect()
    # 2. Connect to Qdrant client
    try:
        await qdrant_service.connect()
    except Exception as e:
        print(f"Warning: Failed to connect to Qdrant on startup: {e}")

    yield

    # Shutdown tasks:
    # 1. Close database engine pool
    await engine.dispose()
    # 2. Close Redis client
    await redis_service.disconnect()
    # 3. Close Qdrant client
    await qdrant_service.disconnect()


app = FastAPI(
    title=settings.APP_NAME,
    description="Autonomous Voice and Coding AI Interviewer Platform API",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS middleware configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict this to candidate site origin in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from app.auth.router import router as auth_router
from app.users.router import router as users_router
from app.resumes.router import router as resumes_router
from app.interviews.router import router as interviews_router
from app.coding.router import router as coding_router
from app.websocket.router import router as websocket_router
from app.reports.router import router as reports_router
from app.study.router import router as study_router
from app.frontend.router import router as frontend_router
from app.routers.admin.interview_templates import router as admin_interview_templates_router

# API routers first (so /api/* routes match before frontend catch-alls)
app.include_router(auth_router, prefix="/api")
app.include_router(users_router, prefix="/api")
app.include_router(resumes_router, prefix="/api")
app.include_router(interviews_router, prefix="/api")
app.include_router(coding_router, prefix="/api")
app.include_router(websocket_router, prefix="/api")
app.include_router(reports_router, prefix="/api")
app.include_router(study_router)
app.include_router(admin_interview_templates_router)

# Ensure static directory exists
static_dir = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "static"
)
os.makedirs(static_dir, exist_ok=True)

# Mount static files folder
app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/health", tags=["System"])
async def health_check() -> dict:
    """App status health check endpoint."""
    return {"status": "healthy", "service": settings.APP_NAME}


@app.get("/health/gpu", tags=["System"])
async def gpu_health_check() -> dict:
    """Check connectivity to all GPU AI services."""
    import httpx
    import asyncio

    services = {
        "vLLM (LLM)": {"url": f"{settings.VLLM_BASE_URL}/models", "method": "GET"},
        "Whisper (STT)": {"url": f"{settings.WHISPER_API_URL.removesuffix('/v1')}/", "method": "GET"},
        "TTS": {"url": f"{settings.TTS_API_URL.removesuffix('/v1')}/", "method": "GET"},
        "Embeddings": {"url": f"{settings.EMBEDDING_API_URL.removesuffix('/v1')}/", "method": "GET"},
        "Reranker": {"url": f"{settings.RERANKER_API_URL}/", "method": "GET"},
    }

    results = {}

    async def check_service(name: str, config: dict) -> None:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                if config["method"] == "GET":
                    resp = await client.get(config["url"])
                else:
                    resp = await client.post(config["url"])
                results[name] = {
                    "status": "✅ connected",
                    "url": config["url"],
                    "http_code": resp.status_code,
                }
        except httpx.ConnectError:
            results[name] = {
                "status": "❌ connection refused",
                "url": config["url"],
                "error": "Service is not running or port is blocked",
            }
        except httpx.ConnectTimeout:
            results[name] = {
                "status": "❌ timeout",
                "url": config["url"],
                "error": "Service did not respond within 5 seconds",
            }
        except Exception as e:
            results[name] = {
                "status": "❌ error",
                "url": config["url"],
                "error": str(e),
            }

    await asyncio.gather(*[check_service(name, cfg) for name, cfg in services.items()])

    all_connected = all("connected" in r["status"] for r in results.values())

    return {
        "gpu_vm": "10.212.9.161",
        "overall": "✅ All services connected" if all_connected else "⚠️ Some services unavailable",
        "services": results,
    }


# Frontend HTML routes last (catch-all pages like / and /dashboard)
app.include_router(frontend_router)

