from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
import pytest_asyncio
from bson import ObjectId
from httpx import ASGITransport, AsyncClient
from pymongo.errors import DuplicateKeyError

from app.config import Settings, get_settings
from app.db.mongo import get_database
from app.db.redis import RedisManager, get_redis
from app.main import create_app
from app.routers import auth as auth_router


class InMemoryCollection:
    """Minimal async in-memory stand-in for a Motor MongoDB collection."""

    def __init__(self) -> None:
        self.docs: list[dict[str, Any]] = []

    async def insert_one(self, doc: dict[str, Any]) -> Any:
        for existing in self.docs:
            if existing["email"] == doc["email"]:
                raise DuplicateKeyError("duplicate key error")
        stored = deepcopy(doc)
        stored["_id"] = ObjectId()
        self.docs.append(stored)

        class InsertResult:
            inserted_id = stored["_id"]

        return InsertResult()

    async def find_one(self, query: dict[str, Any]) -> dict[str, Any] | None:
        for doc in self.docs:
            if all(doc.get(k) == v for k, v in query.items()):
                return deepcopy(doc)
        return None

    async def find_one_and_update(
        self,
        query: dict[str, Any],
        update: dict[str, Any],
        return_document: bool = True,
    ) -> dict[str, Any] | None:
        for doc in self.docs:
            if all(doc.get(k) == v for k, v in query.items()):
                for key, value in update.get("$set", {}).items():
                    doc[key] = deepcopy(value)
                return deepcopy(doc) if return_document else None
        return None


class InMemoryDatabase:
    """Minimal async in-memory stand-in for AsyncIOMotorDatabase."""

    def __init__(self) -> None:
        self.users = InMemoryCollection()


class InMemoryRedisClient:
    """Minimal async in-memory stand-in for redis.asyncio.Redis."""

    def __init__(self) -> None:
        self.store: dict[str, Any] = {}

    async def ping(self) -> bool:
        return True

    async def set(self, key: str, value: str, ex: int | None = None) -> bool:
        self.store[key] = value
        return True

    async def get(self, key: str) -> str | None:
        val = self.store.get(key)
        return str(val) if val is not None else None

    async def delete(self, key: str) -> int:
        return 1 if self.store.pop(key, None) is not None else 0

    async def incr(self, key: str) -> int:
        current = int(self.store.get(key, 0)) + 1
        self.store[key] = current
        return current

    async def expire(self, _key: str, _seconds: int) -> bool:
        return True


@pytest_asyncio.fixture
async def client() -> AsyncClient:
    """Provide an HTTPX AsyncClient wired to in-memory MongoDB and Redis."""
    test_settings = Settings(
        environment="test",
        cookie_secure=False,
        login_rate_limit=5,
        register_rate_limit=5,
    )
    fake_db = InMemoryDatabase()
    fake_redis = RedisManager()
    fake_redis.client = InMemoryRedisClient()  # type: ignore[assignment]

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_database] = lambda: fake_db
    app.dependency_overrides[get_redis] = lambda: fake_redis

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


@pytest.mark.asyncio
async def test_register_login_profile_and_logout_flow(client: AsyncClient) -> None:
    # 1. Register new user
    reg_res = await client.post(
        "/api/auth/register",
        json={
            "full_name": "Alice Johnson",
            "email": "Alice@Example.com",
            "password": "StrongPassword123!",
        },
    )
    assert reg_res.status_code == 201
    reg_data = reg_res.json()
    assert reg_data["user"]["email"] == "alice@example.com"
    assert "password_hash" not in reg_data["user"]

    # 2. Duplicate registration blocked with 409
    dup_res = await client.post(
        "/api/auth/register",
        json={
            "full_name": "Alice Two",
            "email": "alice@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert dup_res.status_code == 409

    # 3. Unauthenticated profile access rejected
    unauth_res = await client.get("/api/profile")
    assert unauth_res.status_code == 401

    # 4. Wrong password rejected
    bad_login = await client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    # 5. Successful login sets HttpOnly cookie
    login_res = await client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "StrongPassword123!"},
    )
    assert login_res.status_code == 200
    assert "session_id" in login_res.cookies

    # 6. Access profile after login
    profile_res = await client.get("/api/profile")
    assert profile_res.status_code == 200
    profile_data = profile_res.json()
    assert profile_data["full_name"] == "Alice Johnson"
    assert profile_data["email"] == "alice@example.com"

    # 7. Update profile
    update_res = await client.put(
        "/api/profile",
        json={
            "full_name": "Alice M. Johnson",
            "age": 27,
            "dob": "1999-05-14",
            "phone": "+1-555-0199",
            "bio": "Backend & React developer",
        },
    )
    assert update_res.status_code == 200
    updated = update_res.json()
    assert updated["full_name"] == "Alice M. Johnson"
    assert updated["profile"]["age"] == 27
    assert updated["profile"]["bio"] == "Backend & React developer"

    # 8. Logout invalidates Redis session and blocks further profile access
    logout_res = await client.post("/api/auth/logout")
    assert logout_res.status_code == 200

    after_logout = await client.get("/api/profile")
    assert after_logout.status_code == 401


@pytest.mark.asyncio
async def test_login_rate_limiting(client: AsyncClient) -> None:
    for _ in range(5):
        res = await client.post(
            "/api/auth/login",
            json={"email": "nobody@example.com", "password": "Password123!"},
        )
        assert res.status_code == 401

    blocked = await client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "Password123!"},
    )
    assert blocked.status_code == 429


@pytest.mark.asyncio
async def test_spoofed_xff_ignored_locally(client: AsyncClient) -> None:
    for idx in range(5):
        res = await client.post(
            "/api/auth/login",
            headers={"X-Forwarded-For": f"203.0.113.{idx + 1}"},
            json={"email": f"user{idx}@example.com", "password": "Password123!"},
        )
        assert res.status_code == 401

    blocked = await client.post(
        "/api/auth/login",
        headers={"X-Forwarded-For": "203.0.113.99"},
        json={"email": "user99@example.com", "password": "Password123!"},
    )
    assert blocked.status_code == 429


@pytest.mark.asyncio
async def test_per_email_login_rate_limit_across_ips(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    counter = 0

    def distinct_ip(_request: Any, _settings: Any = None) -> str:
        nonlocal counter
        counter += 1
        return f"198.51.100.{counter}"

    monkeypatch.setattr(auth_router, "get_client_ip", distinct_ip)

    for _ in range(5):
        res = await client.post(
            "/api/auth/login",
            json={"email": "Target@Example.com", "password": "WrongPassword!"},
        )
        assert res.status_code == 401

    blocked = await client.post(
        "/api/auth/login",
        json={"email": "target@example.com", "password": "WrongPassword!"},
    )
    assert blocked.status_code == 429


@pytest.mark.asyncio
async def test_spa_serving_api_404_and_path_traversal(tmp_path: Path) -> None:
    static_dir = tmp_path / "static"
    assets_dir = static_dir / "assets"
    assets_dir.mkdir(parents=True)

    (static_dir / "index.html").write_text("<html><body>SPA Root</body></html>", encoding="utf-8")
    (static_dir / "favicon.ico").write_bytes(b"icon-bytes")
    (assets_dir / "app.js").write_text("console.log('ok');", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("top-secret", encoding="utf-8")

    app = create_app(static_dir=static_dir)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        for spa_path in ["/", "/login", "/register", "/profile"]:
            res = await ac.get(spa_path)
            assert res.status_code == 200
            assert "SPA Root" in res.text

        asset_res = await ac.get("/assets/app.js")
        assert asset_res.status_code == 200
        assert "console.log('ok');" in asset_res.text

        favicon_res = await ac.get("/favicon.ico")
        assert favicon_res.status_code == 200
        assert favicon_res.content == b"icon-bytes"

        for unknown_api in ["/api", "/api/does-not-exist", "/api/auth/unknown"]:
            api_404 = await ac.get(unknown_api)
            assert api_404.status_code == 404
            assert api_404.headers["content-type"].startswith("application/json")
            assert api_404.json() == {"detail": "Not found"}

        for traversal_path in [
            "/..%2Fsecret.txt",
            "/%2e%2e/secret.txt",
            "/assets/..%2F..%2Fsecret.txt",
        ]:
            traversal_res = await ac.get(traversal_path)
            assert traversal_res.status_code == 404
            assert "top-secret" not in traversal_res.text
