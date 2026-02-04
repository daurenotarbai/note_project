import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aio_pika import Message
from aio_pika.abc import AbstractIncomingMessage

from src.config import get_settings
from src.infrastructure.messaging.connection import RabbitMQConnection
from src.infrastructure.messaging.schemas import RPCRequest, RPCResponse

logger = logging.getLogger(__name__)

# Handler type: async function taking RPCRequest and returning any data
HandlerFunc = Callable[[RPCRequest], Awaitable[Any]]


class RPCServer:
    """RPC server for processing requests from the queue."""

    def __init__(self, connection: RabbitMQConnection) -> None:
        self._connection = connection
        self._handlers: dict[str, HandlerFunc] = {}
        self._consumer_tag: str | None = None
        settings = get_settings()
        self._queue_name = settings.notes_queue

    def register(self, action: str) -> Callable[[HandlerFunc], HandlerFunc]:
        """Decorator to register a handler for an action."""

        def decorator(func: HandlerFunc) -> HandlerFunc:
            self._handlers[action] = func
            return func

        return decorator

    def add_handler(self, action: str, handler: HandlerFunc) -> None:
        """Register handler for action."""
        self._handlers[action] = handler

    async def start(self) -> None:
        """Start consuming messages from queue."""
        channel = self._connection.channel

        # Declare queue
        queue = await channel.declare_queue(
            self._queue_name,
            durable=True,
        )

        # Start consuming
        self._consumer_tag = await queue.consume(self._on_message)
        logger.info(f"RPC Server started, listening on '{self._queue_name}'")

    async def stop(self) -> None:
        """Stop consuming messages."""
        if self._consumer_tag:
            channel = self._connection.channel
            queue = await channel.declare_queue(self._queue_name, durable=True)
            await queue.cancel(self._consumer_tag)
            self._consumer_tag = None
            logger.info("RPC Server stopped")

    async def _on_message(self, message: AbstractIncomingMessage) -> None:
        """Process incoming RPC request."""
        async with message.process():
            response = await self._handle_message(message)

            # Send response if reply_to is set
            if message.reply_to:
                await self._send_response(
                    response,
                    message.reply_to,
                    message.correlation_id,
                )

    async def _handle_message(self, message: AbstractIncomingMessage) -> RPCResponse:
        """Handle single message and return response."""
        try:
            # Parse request
            data = json.loads(message.body.decode())
            request = RPCRequest.from_dict(data)

            # Find handler
            handler = self._handlers.get(request.action)
            if not handler:
                logger.warning(f"Unknown action: {request.action}")
                return RPCResponse.fail(
                    f"Unknown action: {request.action}",
                    "UNKNOWN_ACTION",
                )

            # Execute handler
            result = await handler(request)
            return RPCResponse.ok(result)

        except json.JSONDecodeError:
            logger.error("Invalid JSON in message")
            return RPCResponse.fail("Invalid JSON", "INVALID_JSON")

        except KeyError as e:
            logger.error(f"Missing required field: {e}")
            return RPCResponse.fail(f"Missing field: {e}", "MISSING_FIELD")

        except Exception as e:
            logger.exception(f"Handler error: {e}")
            return RPCResponse.fail(str(e), "HANDLER_ERROR")

    async def _send_response(
        self,
        response: RPCResponse,
        reply_to: str,
        correlation_id: str | None,
    ) -> None:
        """Send response to callback queue."""
        channel = self._connection.channel

        message = Message(
            body=json.dumps(response.to_dict()).encode(),
            correlation_id=correlation_id,
            content_type="application/json",
        )

        await channel.default_exchange.publish(
            message,
            routing_key=reply_to,
        )

    async def run_forever(self) -> None:
        """Run server until cancelled."""
        await self.start()
        try:
            while True:
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            await self.stop()
            raise
