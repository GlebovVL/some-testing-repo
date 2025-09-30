import json
from typing import Any

import redis.asyncio as redis
from redis.exceptions import ConnectionError

from src.core.config import settings


class RedisClient:
    """Redis client for caching task statuses and results."""

    def __init__(self) -> None:
        """Initialize Redis client."""
        self.redis = None

    async def connect(self) -> "RedisClient":
        """Connect to Redis."""
        if self.redis is None:
            self.redis = redis.Redis(
                host=settings.redis.HOST,
                port=settings.redis.PORT,
                db=settings.redis.DB,
                password=settings.redis.PASSWORD,
                decode_responses=True,
            )
            try:
                await self.redis.ping()
            except ConnectionError as e:
                raise ConnectionError(f"Failed to connect to Redis: {e}") from e

        return self

    async def set_task_status(
        self,
        task_id: str,
        status: str,
        result: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> None:
        """
        Set task status and result in Redis.

        Args:
            task_id: Unique task identifier
            status: Task status (pending, completed, failed)
            result: Task result (if completed)
            error: Error message (if failed)
        """
        task_data = {"status": status, "result": result or {}}

        if error is not None:
            task_data["error"] = error

        await self.redis.set(
            f"task:{task_id}",
            json.dumps(task_data),
            ex=settings.redis.TASK_RESULT_TTL,
        )

    async def get_task_data(self, task_id: str) -> dict[str, Any] | None:
        """
        Get task data from Redis.

        Args:
            task_id: Unique task identifier

        Returns:
            Task data or None if not found
        """
        data = await self.redis.get(f"task:{task_id}")
        return json.loads(data) if data else None

    async def close(self) -> None:
        """Close Redis connection."""
        await self.redis.close()


redis_client = RedisClient()
