import asyncio
from contextlib import asynccontextmanager
from typing import Self

from aio_pika import connect_robust
from aio_pika.abc import AbstractChannel, AbstractRobustConnection

from src.config import get_settings


class RabbitMQConnection:
    """Manages RabbitMQ connection with automatic reconnection."""

    _instance: Self | None = None
    _lock: asyncio.Lock = asyncio.Lock()

    def __init__(self) -> None:
        self._connection: AbstractRobustConnection | None = None
        self._channel: AbstractChannel | None = None
        settings = get_settings()
        self._url = settings.rabbitmq_url

    @classmethod
    async def get_instance(cls) -> Self:
        """Get singleton instance of connection manager."""
        async with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    async def connect(self) -> None:
        """Establish connection to RabbitMQ."""
        if self._connection is None or self._connection.is_closed:
            self._connection = await connect_robust(self._url)
            self._channel = await self._connection.channel()
            await self._channel.set_qos(prefetch_count=10)

    async def close(self) -> None:
        """Close connection."""
        if self._channel:
            await self._channel.close()
            self._channel = None
        if self._connection:
            await self._connection.close()
            self._connection = None

    @property
    def channel(self) -> AbstractChannel:
        """Get current channel."""
        if self._channel is None:
            raise RuntimeError("Not connected to RabbitMQ")
        return self._channel

    @property
    def connection(self) -> AbstractRobustConnection:
        """Get current connection."""
        if self._connection is None:
            raise RuntimeError("Not connected to RabbitMQ")
        return self._connection

    @asynccontextmanager
    async def acquire_channel(self):
        """Acquire a new channel for operations."""
        channel = await self._connection.channel()
        try:
            yield channel
        finally:
            await channel.close()
