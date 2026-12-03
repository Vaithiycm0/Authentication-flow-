import logging
import os
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import Depends, HTTPException, Request, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import Settings, get_settings
from app.db.mongo import get_database
from app.db.redis import RedisManager, get_redis

logger = logging.getLogger("app.security.ip")
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(levelname)s [%(name)s] %(message)s"))
    logger.addHandler(_handler)
logger.setLevel(logging.INFO)
logger.propagate = False


def get_client_ip(request: Request, settings: Settings | None = None) -> str:
    """Return the client IP, ignoring forwarding headers unless behind a trusted proxy."""
    peer_ip = request.client.host if request.client else "unknown"
    xff = request.headers.get("x-forwarded-for")
    cf_ip = request.headers.get("cf-connecting-ip")
    true_client_ip = request.headers.get("true-client-ip")

    # Temporary logging to observe actual proxy headers on Render before locking down the source.
    logger.info(
        "Client IP headers | X-Forwarded-For=%r | CF-Connecting-IP=%r | True-Client-IP=%r | request.client.host=%r",
        xff,
        cf_ip,
        true_client_ip,
        peer_ip,
    )

    resolved_settings = settings or get_settings()
    behind_proxy = resolved_settings.trust_proxy_headers or os.getenv("RENDER", "").lower() == "true"
    if not behind_proxy:
        return peer_ip

    # Temporary fallback while behind proxy until Render header behavior is verified from logs.
    return peer_ip


async def get_current_user(
    request: Request,
    settings: Settings = Depends(get_settings),
    db: AsyncIOMotorDatabase = Depends(get_database),
    redis: RedisManager = Depends(get_redis),
) -> dict[str, Any]:
    """Resolve the current authenticated user from the Redis session cookie."""
    token = request.cookies.get(settings.cookie_name)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    session = await redis.get_session(token)
    if not session or "user_id" not in session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid.",
        )

    try:
        object_id = ObjectId(session["user_id"])
    except InvalidId as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid session user.",
        ) from exc

    user = await db.users.find_one({"_id": object_id})
    if not user or not user.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account not found or inactive.",
        )

    user["id"] = str(user["_id"])
    user.pop("password_hash", None)
    return user
