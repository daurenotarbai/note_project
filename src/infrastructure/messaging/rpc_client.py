import asyncio
import json
import uuid
from typing import Any

from aio_pika import Message
from aio_pika.abc import AbstractIncomingMessage, AbstractQueue

from src.config import get_settings
from src.infrastructure.messaging.connection import RabbitMQConnection
from src.infrastructure.messaging.schemas import RPCRequest, RPCResponse


class RPCTimeoutError(Exception):
    """RPC call timed out."""

    pass


class RPCError(Exception):
    """RPC call failed."""

    def __init__(self, message: str, error_code: str = "RPC_ERROR") -> None:
        super().__init__(message)
        self.error_code = error_code


class RPCClient:
    """Async RPC client for sending requests to worker via RabbitMQ."""

    def __init__(self, connection: RabbitMQConnection) -> None:
        self._connection = connection
        self._callback_queue: AbstractQueue | None = None
        self._futures: dict[str, asyncio.Future[RPCResponse]] = {}
        self._consumer_tag: str | None = None
        settings = get_settings()
        self._queue_name = settings.notes_queue
        self._timeout = settings.rpc_timeout

    async def setup(self) -> None:
        """Setup callback queue for receiving responses."""
        channel = self._connection.channel

        # Declare exclusive callback queue
        self._callback_queue = await channel.declare_queue(
            exclusive=True,
            auto_delete=True,
        )

        # Start consuming responses
        self._consumer_tag = await self._callback_queue.consume(
            self._on_response,
            no_ack=True,
        )

    async def close(self) -> None:
        """Close client and cleanup."""
        if self._callback_queue and self._consumer_tag:
            await self._callback_queue.cancel(self._consumer_tag)
        self._futures.clear()

    async def _on_response(self, message: AbstractIncomingMessage) -> None:
        """Handle incoming response message."""
        correlation_id = message.correlation_id
        if correlation_id and correlation_id in self._futures:
            try:
                data = json.loads(message.body.decode())
                response = RPCResponse.from_dict(data)
                self._futures[correlation_id].set_result(response)
            except Exception as e:
                self._futures[correlation_id].set_exception(e)

    async def call(self, request: RPCRequest) -> Any:
        """Send RPC request and wait for response."""
        if not self._callback_queue:
            raise RuntimeError("RPC client not setup. Call setup() first.")

        correlation_id = str(uuid.uuid4())
        future: asyncio.Future[RPCResponse] = asyncio.Future()
        self._futures[correlation_id] = future

        channel = self._connection.channel

        # Declare target queue
        await channel.declare_queue(self._queue_name, durable=True)

        # Send request
        message = Message(
            body=json.dumps(request.to_dict()).encode(),
            correlation_id=correlation_id,
            reply_to=self._callback_queue.name,
            content_type="application/json",
        )

        await channel.default_exchange.publish(
            message,
            routing_key=self._queue_name,
        )

        try:
            # Wait for response with timeout
            response = await asyncio.wait_for(future, timeout=self._timeout)

            if not response.success:
                raise RPCError(
                    response.error or "Unknown error",
                    response.error_code or "RPC_ERROR",
                )

            return response.data

        except asyncio.TimeoutError:
            raise RPCTimeoutError(f"RPC call timed out after {self._timeout}s")

        finally:
            self._futures.pop(correlation_id, None)
