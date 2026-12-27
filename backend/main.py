import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi import HTTPException
from pymongo.errors import PyMongoError
from starlette.routing import Mount

from backend.app.api.auth import router as auth_router
from backend.app.api.commerce import router as commerce_router
from backend.app.api.agent import router as agent_router
from backend.app.core.config import get_settings
from backend.app.core.database import ensure_indexes, get_database
from backend.mcp_server.server import JwtMcpMiddleware, mcp, mcp_app


logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        ensure_indexes(get_database())
    except Exception:
        logger.exception("Application startup failed while ensuring database indexes")
        raise
    logger.info("Database indexes are ready")
    mcp._session_manager = None
    rebuilt_mcp_app = JwtMcpMiddleware(mcp.streamable_http_app())
    for route in app.router.routes:
        if isinstance(route, Mount) and route.path == "/":
            route.app = rebuilt_mcp_app
    async with mcp.session_manager.run():
        yield

app = FastAPI(
    title="Twiggy Genie Commerce API",
    version="0.2.0",
    lifespan=lifespan,
)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(commerce_router)
app.include_router(agent_router)
@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready")
def readiness() -> dict[str, str]:
    try:
        get_database().command("ping")
    except PyMongoError as exc:
        logger.warning("Database readiness probe failed: %s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ready", "database": "ok"}


app.mount("/", mcp_app)

