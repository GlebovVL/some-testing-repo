import asyncio
import json
from collections.abc import Callable
from typing import Any

import aio_pika
from aiormq.exceptions import AMQPConnectionError
from loguru import logger

from src.core.config import settings


class RabbitMQClient:
    """RabbitMQ client for task queue management."""

    def __init__(self) -> None:
        """Initialize RabbitMQ client."""
        self.connection = None
        self.channel = None
        self.queues: dict[str, aio_pika.Queue] = {}

    async def connect(self) -> None:
        """Connect to RabbitMQ server."""
        if self.connection is None:
            connection_url = (
                f"amqp://{settings.rabbitmq.USER}:{settings.rabbitmq.PASSWORD}"
                f"@{settings.rabbitmq.HOST}:{settings.rabbitmq.PORT}/{settings.rabbitmq.VHOST}"
            )
            for attempt in range(settings.rabbitmq.CONNECTION_RETRIES):
                try:
                    self.connection = await aio_pika.connect_robust(connection_url)
                    self.channel = await self.connection.channel()
                    logger.success("Connected to RabbitMQ!")
                    for parameter_name, parameter_value in settings.rabbitmq:
                        if parameter_name.endswith("QUEUE"):
                            self.queues[parameter_value] = await self.channel.declare_queue(
                                parameter_value,
                                durable=True,
                            )
                            logger.debug(f"Declared queue: {parameter_value}")
                    return
                except AttributeError as e:
                    logger.error(f"Connection attempt {attempt + 1} failed: {e}")
                    break
                except Exception as e:
                    logger.error(f"Connection attempt {attempt + 1} failed: {e}")
                    await asyncio.sleep(settings.rabbitmq.RETRY_DELAY)

            raise AMQPConnectionError("Failed to connect to RabbitMQ after multiple attempts")
        return self

    async def publish_task(
        self,
        task_id: str,
        queue_name: str,
        *columns: tuple[str, Any],
    ) -> None:
        """
        Publish task to RabbitMQ queue.

        Args:
            task_id: Unique identifier for the task
            queue_name: Name of the queue to publish to
            columns: Key-value pairs to include in the message

        Raises:
            AMQPConnectionError: If connection to RabbitMQ fails
            Exception: If message publishing fails
        """
        await self.connect()
        message = {
            "task_id": task_id,
            **dict(columns),
        }

        logger.debug(f"Publishing task {task_id} to queue: {queue_name}")

        await self.channel.default_exchange.publish(
            aio_pika.Message(
                body=json.dumps(message).encode(),
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
            ),
            routing_key=queue_name,
        )

    async def consume_tasks(self, queue_name: str, callback: Callable) -> None:
        """Consume tasks from RabbitMQ queue."""
        await self.connect()
        await self.queues[queue_name].consume(callback)

    async def close(self) -> None:
        """Close RabbitMQ connection."""
        if self.connection:
            await self.connection.close()
            self.connection = None
            self.channel = None
            self.queues = {}


rabbitmq_client = RabbitMQClient()
