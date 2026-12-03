from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.config import Settings


class MongoManager:
    """Manages the async Motor MongoDB client and database reference."""

    def __init__(self) -> None:
        self.client: AsyncIOMotorClient | None = None
        self.db: AsyncIOMotorDatabase | None = None

    async def connect(self, settings: Settings) -> None:
        """Initialize the MongoDB client and ensure required indexes exist."""
        self.client = AsyncIOMotorClient(
            settings.mongo_uri,
            serverSelectionTimeoutMS=5000,
        )
        self.db = self.client[settings.mongo_db_name]
        await self.db.users.create_index("email", unique=True)

    async def close(self) -> None:
        """Close the MongoDB client connection pool."""
        if self.client is not None:
            self.client.close()
            self.client = None
            self.db = None

    async def ping(self) -> bool:
        """Return True if MongoDB responds to a ping command."""
        if self.client is None:
            return False
        await self.client.admin.command("ping")
        return True


mongo_manager = MongoManager()


def get_database() -> AsyncIOMotorDatabase:
    """Return the active MongoDB database instance."""
    if mongo_manager.db is None:
        raise RuntimeError("MongoDB database is not initialized")
    return mongo_manager.db
