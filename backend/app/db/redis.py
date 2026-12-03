import json
import secrets
from datetime import datetime, timezone
from typing import Any

from redis.asyncio import Redis

from app.config import Settings


class RedisManager:
    """Manages async Redis connections, sessions, rate limits, and profile cache."""

    def __init__(self) -> None:
        self.client: Redis | None = None

    async def connect(self, settings: Settings) -> None:
        """Initialize the async Redis client."""
        self.client = Redis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
        )

    async def close(self) -> None:
        """Close the Redis client."""
        if self.client is not None:
            await self.client.aclose()
            self.client = None

    async def ping(self) -> bool:
        """Return True if Redis responds to PING."""
        if self.client is None:
            return False
        return bool(await self.client.ping())

    async def create_session(
        self,
        user_id: str,
        email: str,
        ttl_seconds: int,
    ) -> str:
        """Create a cryptographically random session token stored in Redis."""
        if self.client is None:
            raise RuntimeError("Redis client is not initialized")

        token = secrets.token_urlsafe(32)
        payload = json.dumps(
            {
                "user_id": user_id,
                "email": email,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        await self.client.set(f"session:{token}", payload, ex=ttl_seconds)
        return token

    async def get_session(self, token: str) -> dict[str, Any] | None:
        """Retrieve session payload for a token, or None if expired/missing."""
        if self.client is None or not token:
            return None
        raw = await self.client.get(f"session:{token}")
        if not raw:
            return None
        return json.loads(raw)

    async def delete_session(self, token: str) -> None:
        """Delete a session from Redis (instant revocation)."""
        if self.client is None or not token:
            return
        await self.client.delete(f"session:{token}")

    async def check_rate_limit(
        self,
        key: str,
        limit: int,
        window_seconds: int,
    ) -> bool:
        """Increment a rate-limit counter; return True if request is allowed."""
        if self.client is None:
            return True
        count = await self.client.incr(key)
        if count == 1:
            await self.client.expire(key, window_seconds)
        return count <= limit

    async def get_cached_profile(self, user_id: str) -> dict[str, Any] | None:
        """Fetch cached user profile JSON from Redis if present."""
        if self.client is None:
            return None
        raw = await self.client.get(f"profile:{user_id}")
        return json.loads(raw) if raw else None

    async def set_cached_profile(
        self,
        user_id: str,
        profile_data: dict[str, Any],
        ttl_seconds: int = 300,
    ) -> None:
        """Cache a serialized user profile in Redis."""
        if self.client is None:
            return
        await self.client.set(
            f"profile:{user_id}",
            json.dumps(profile_data),
            ex=ttl_seconds,
        )

    async def invalidate_cached_profile(self, user_id: str) -> None:
        """Invalidate cached user profile after an update."""
        if self.client is None:
            return
        await self.client.delete(f"profile:{user_id}")


redis_manager = RedisManager()


def get_redis() -> RedisManager:
    """Return the active RedisManager instance."""
    return redis_manager
