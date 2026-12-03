from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.config import Settings, get_settings
from app.db.mongo import get_database
from app.db.redis import RedisManager, get_redis
from app.models.schemas import AuthResponse, LoginRequest, RegisterRequest, UserPublic
from app.security.dependencies import get_client_ip, get_current_user
from app.security.password import hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _to_user_public(user_doc: dict[str, Any]) -> UserPublic:
    """Convert a MongoDB user document into a sanitized UserPublic schema."""
    return UserPublic(
        id=str(user_doc.get("_id", user_doc.get("id"))),
        email=user_doc["email"],
        full_name=user_doc["full_name"],
        created_at=user_doc["created_at"],
    )


def _set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    """Attach the Redis session cookie to the HTTP response."""
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        max_age=settings.session_ttl_seconds,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    payload: RegisterRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
    db: AsyncIOMotorDatabase = Depends(get_database),
    redis: RedisManager = Depends(get_redis),
) -> AuthResponse:
    """Register a new user account in MongoDB."""
    client_ip = get_client_ip(request, settings)
    allowed = await redis.check_rate_limit(
        f"rl:register:{client_ip}",
        settings.register_rate_limit,
        settings.register_rate_window_seconds,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many registration attempts. Please try again later.",
        )

    now = datetime.now(timezone.utc).isoformat()
    user_doc: dict[str, Any] = {
        "email": str(payload.email),
        "full_name": payload.full_name,
        "password_hash": hash_password(payload.password),
        "profile": {
            "age": None,
            "dob": None,
            "phone": None,
            "bio": None,
        },
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }

    try:
        result = await db.users.insert_one(user_doc)
    except DuplicateKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc

    user_doc["_id"] = result.inserted_id
    return AuthResponse(
        message="Registration successful. Please log in.",
        user=_to_user_public(user_doc),
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: AsyncIOMotorDatabase = Depends(get_database),
    redis: RedisManager = Depends(get_redis),
) -> AuthResponse:
    """Authenticate credentials and create a Redis-backed session cookie."""
    client_ip = get_client_ip(request, settings)
    ip_allowed = await redis.check_rate_limit(
        f"rl:login:{client_ip}",
        settings.login_rate_limit,
        settings.login_rate_window_seconds,
    )
    if not ip_allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please wait and try again.",
        )

    normalized_email = str(payload.email)
    email_allowed = await redis.check_rate_limit(
        f"rl:login:email:{normalized_email}",
        settings.login_rate_limit,
        settings.login_rate_window_seconds,
    )
    if not email_allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts for this account. Please wait and try again.",
        )

    user_doc = await db.users.find_one({"email": normalized_email})
    if not user_doc or not verify_password(payload.password, user_doc["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user_doc.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated.",
        )

    user_id = str(user_doc["_id"])
    token = await redis.create_session(
        user_id=user_id,
        email=user_doc["email"],
        ttl_seconds=settings.session_ttl_seconds,
    )
    _set_session_cookie(response, token, settings)

    return AuthResponse(
        message="Login successful.",
        user=_to_user_public(user_doc),
    )


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    redis: RedisManager = Depends(get_redis),
) -> dict[str, str]:
    """Revoke the active Redis session and clear the session cookie."""
    token = request.cookies.get(settings.cookie_name)
    if token:
        await redis.delete_session(token)

    response.delete_cookie(
        key=settings.cookie_name,
        path="/",
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
    )
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=AuthResponse)
async def get_me(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> AuthResponse:
    """Return the authenticated user's session summary."""
    return AuthResponse(
        message="Authenticated.",
        user=_to_user_public(current_user),
    )
