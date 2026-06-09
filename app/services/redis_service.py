import json
from typing import Any, Optional
from redis.asyncio import ConnectionPool, Redis
from app.config import settings


class RedisService:
    """Service class to wrap Redis operations for session caching, token blacklisting, and WS."""

    def __init__(self) -> None:
        self.pool: Optional[ConnectionPool] = None
        self.client: Optional[Redis] = None

    async def connect(self) -> None:
        """Initialize Redis connection pool."""
        self.pool = ConnectionPool.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            max_connections=20,
        )
        self.client = Redis(connection_pool=self.pool)

    async def disconnect(self) -> None:
        """Close connection pool."""
        if self.client:
            await self.client.close()
        if self.pool:
            await self.pool.disconnect()

    async def set_json(self, key: str, value: Any, expire_seconds: Optional[int] = None) -> None:
        """Serialize and cache JSON objects in Redis."""
        if not self.client:
            raise RuntimeError("Redis client not initialized. Call connect() first.")
        serialized = json.dumps(value)
        await self.client.set(key, serialized, ex=expire_seconds)

    async def get_json(self, key: str) -> Optional[Any]:
        """Fetch and deserialize JSON cached objects."""
        if not self.client:
            raise RuntimeError("Redis client not initialized. Call connect() first.")
        data = await self.client.get(key)
        if data:
            return json.loads(data)
        return None

    async def delete(self, key: str) -> None:
        """Delete key from Redis."""
        if not self.client:
            raise RuntimeError("Redis client not initialized.")
        await self.client.delete(key)

    async def blacklist_token(self, jti: str, expire_seconds: int) -> None:
        """Store JWT ID in blacklist until token naturally expires."""
        if not self.client:
            raise RuntimeError("Redis client not initialized.")
        await self.client.set(f"blacklist:{jti}", "1", ex=expire_seconds)

    async def is_token_blacklisted(self, jti: str) -> bool:
        """Check if a token's JWT ID is in the blacklist."""
        if not self.client:
            raise RuntimeError("Redis client not initialized.")
        return await self.client.exists(f"blacklist:{jti}") > 0

    # WebSocket Session tracking helpers
    async def track_ws_session(self, interview_id: str, user_id: str) -> None:
        """Add candidate/user ID to active set of interview websocket connections."""
        if not self.client:
            raise RuntimeError("Redis client not initialized.")
        key = f"ws:interview:{interview_id}"
        await self.client.sadd(key, user_id)
        await self.client.expire(key, 7200)  # 2 hours default TTL

    async def untrack_ws_session(self, interview_id: str, user_id: str) -> None:
        """Remove user ID from active set of interview websocket connections."""
        if not self.client:
            raise RuntimeError("Redis client not initialized.")
        await self.client.srem(f"ws:interview:{interview_id}", user_id)

    async def get_active_ws_participants(self, interview_id: str) -> set[str]:
        """Get set of active participants in a websocket session."""
        if not self.client:
            raise RuntimeError("Redis client not initialized.")
        participants = await self.client.smembers(f"ws:interview:{interview_id}")
        return set(participants) if participants else set()


# Create singleton instance
redis_service = RedisService()
