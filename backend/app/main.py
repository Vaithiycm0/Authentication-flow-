from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.db.mongo import mongo_manager
from app.db.redis import redis_manager
from app.routers import auth, profile

DEFAULT_STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Manage MongoDB and Redis connections across application lifecycle."""
    settings = get_settings()
    await mongo_manager.connect(settings)
    await redis_manager.connect(settings)
    try:
        yield
    finally:
        await redis_manager.close()
        await mongo_manager.close()


def create_app(static_dir: Path | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(auth.router)
    application.include_router(profile.router)

    @application.get("/api/health", tags=["Health"])
    async def health_check() -> JSONResponse:
        """Check connectivity to MongoDB and Redis."""
        mongo_ok = False
        redis_ok = False
        try:
            mongo_ok = await mongo_manager.ping()
        except Exception:
            mongo_ok = False
        try:
            redis_ok = await redis_manager.ping()
        except Exception:
            redis_ok = False

        is_healthy = mongo_ok and redis_ok
        code = status.HTTP_200_OK if is_healthy else status.HTTP_503_SERVICE_UNAVAILABLE
        return JSONResponse(
            status_code=code,
            content={
                "status": "ok" if is_healthy else "degraded",
                "mongo": "up" if mongo_ok else "down",
                "redis": "up" if redis_ok else "down",
            },
        )

    resolved_static = (static_dir or DEFAULT_STATIC_DIR).resolve()
    if resolved_static.is_dir():
        assets_dir = resolved_static / "assets"
        if assets_dir.is_dir():
            application.mount(
                "/assets",
                StaticFiles(directory=assets_dir),
                name="assets",
            )

        @application.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str) -> FileResponse:
            """Serve static build files or index.html for client-side React routes."""
            if full_path == "api" or full_path.startswith("api/"):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Not found",
                )

            normalized = full_path.replace("\\", "/")
            if ".." in normalized.split("/"):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Not found",
                )

            if normalized:
                candidate = (resolved_static / normalized).resolve()
                if not candidate.is_relative_to(resolved_static):
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Not found",
                    )
                if candidate.is_file():
                    return FileResponse(candidate)

            index_file = resolved_static / "index.html"
            if not index_file.is_file():
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Not found",
                )
            return FileResponse(index_file)

    return application


app = create_app()
