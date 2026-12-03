from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db.mongo import get_database
from app.db.redis import RedisManager, get_redis
from app.models.schemas import ProfileDetails, ProfileResponse, ProfileUpdateRequest
from app.security.dependencies import get_current_user

router = APIRouter(prefix="/api/profile", tags=["Profile"])


def _serialize_profile(user_doc: dict[str, Any]) -> dict[str, Any]:
    """Build a serializable profile dictionary from a MongoDB user document."""
    raw_profile = user_doc.get("profile") or {}
    details = ProfileDetails(
        age=raw_profile.get("age"),
        dob=raw_profile.get("dob"),
        phone=raw_profile.get("phone"),
        bio=raw_profile.get("bio"),
    )
    return {
        "id": str(user_doc.get("_id", user_doc.get("id"))),
        "email": user_doc["email"],
        "full_name": user_doc["full_name"],
        "profile": details.model_dump(),
        "created_at": user_doc["created_at"],
        "updated_at": user_doc["updated_at"],
    }


@router.get("", response_model=ProfileResponse)
async def get_profile(
    current_user: dict[str, Any] = Depends(get_current_user),
    redis: RedisManager = Depends(get_redis),
) -> ProfileResponse:
    """Return the authenticated user's profile, using Redis read-through cache."""
    user_id = current_user["id"]
    cached = await redis.get_cached_profile(user_id)
    if cached is not None:
        return ProfileResponse(**cached)

    payload = _serialize_profile(current_user)
    await redis.set_cached_profile(user_id, payload)
    return ProfileResponse(**payload)


@router.put("", response_model=ProfileResponse)
async def update_profile(
    payload: ProfileUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
    redis: RedisManager = Depends(get_redis),
) -> ProfileResponse:
    """Update the authenticated user's profile in MongoDB and invalidate cache."""
    user_id = current_user["id"]
    now = datetime.now(timezone.utc).isoformat()
    profile_fields = ProfileDetails(
        age=payload.age,
        dob=payload.dob,
        phone=payload.phone,
        bio=payload.bio,
    ).model_dump()

    updated_doc = await db.users.find_one_and_update(
        {"_id": ObjectId(user_id)},
        {
            "$set": {
                "full_name": payload.full_name,
                "profile": profile_fields,
                "updated_at": now,
            }
        },
        return_document=True,
    )
    if not updated_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User profile not found.",
        )

    await redis.invalidate_cached_profile(user_id)
    serialized = _serialize_profile(updated_doc)
    await redis.set_cached_profile(user_id, serialized)
    return ProfileResponse(**serialized)
