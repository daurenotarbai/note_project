import asyncio
import logging
import sys
from typing import Any

from src.application.notes import NoteHandlers
from src.application.notes.handlers import NoteNotFoundError
from src.infrastructure.database.repositories import NoteRepository
from src.infrastructure.database.session import async_session_factory
from src.infrastructure.messaging import RabbitMQConnection, RPCRequest, RPCResponse, RPCServer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


class Worker:
    """Notes worker that processes RPC requests."""

    def __init__(self) -> None:
        self._rabbit_conn: RabbitMQConnection | None = None
        self._rpc_server: RPCServer | None = None
        self._shutdown_event = asyncio.Event()

    async def start(self) -> None:
        """Start the worker."""
        logger.info("Starting worker...")

        # Connect to RabbitMQ
        self._rabbit_conn = await RabbitMQConnection.get_instance()
        await self._rabbit_conn.connect()
        logger.info("RabbitMQ connected")

        # Create RPC server
        self._rpc_server = RPCServer(self._rabbit_conn)

        # Register handlers
        self._register_handlers()

        # Start server
        await self._rpc_server.start()
        logger.info("Worker started, waiting for messages...")

    def _register_handlers(self) -> None:
        """Register all RPC handlers."""

        # Create handler wrapper that manages DB session
        @self._rpc_server.register("note.create")
        async def handle_create(request: RPCRequest) -> Any:
            return await self._with_session(request, "create")

        @self._rpc_server.register("note.get")
        async def handle_get(request: RPCRequest) -> Any:
            return await self._with_session(request, "get")

        @self._rpc_server.register("note.list")
        async def handle_list(request: RPCRequest) -> Any:
            return await self._with_session(request, "list")

        @self._rpc_server.register("note.update")
        async def handle_update(request: RPCRequest) -> Any:
            return await self._with_session(request, "update")

        @self._rpc_server.register("note.archive")
        async def handle_archive(request: RPCRequest) -> Any:
            return await self._with_session(request, "archive")

        @self._rpc_server.register("note.unarchive")
        async def handle_unarchive(request: RPCRequest) -> Any:
            return await self._with_session(request, "unarchive")

        @self._rpc_server.register("note.delete")
        async def handle_delete(request: RPCRequest) -> Any:
            return await self._with_session(request, "delete")

    async def _with_session(self, request: RPCRequest, method: str) -> Any:
        """Execute handler with database session."""
        async with async_session_factory() as session:
            try:
                repo = NoteRepository(session)
                handlers = NoteHandlers(repo)

                handler_method = getattr(handlers, method)
                result = await handler_method(request)

                await session.commit()
                return result

            except NoteNotFoundError:
                await session.rollback()
                raise

            except Exception:
                await session.rollback()
                raise

    async def run(self) -> None:
        """Run worker until shutdown signal."""
        await self.start()

        # Wait for shutdown signal or run forever on Windows
        if sys.platform == "win32":
            # On Windows, just wait indefinitely (stopped by KeyboardInterrupt)
            try:
                while True:
                    await asyncio.sleep(1)
            except asyncio.CancelledError:
                pass
        else:
            await self._shutdown_event.wait()

        await self.stop()

    async def stop(self) -> None:
        """Stop the worker gracefully."""
        logger.info("Stopping worker...")

        if self._rpc_server:
            await self._rpc_server.stop()

        if self._rabbit_conn:
            await self._rabbit_conn.close()

        logger.info("Worker stopped")

    def signal_shutdown(self) -> None:
        """Signal worker to shutdown."""
        self._shutdown_event.set()


async def main() -> None:
    """Main entry point for worker."""
    worker = Worker()

    # Setup signal handlers (Unix only)
    if sys.platform != "win32":
        import signal

        loop = asyncio.get_running_loop()

        def handle_signal():
            logger.info("Received shutdown signal")
            worker.signal_shutdown()

        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, handle_signal)

    try:
        await worker.run()
    except asyncio.CancelledError:
        logger.info("Worker cancelled")
        await worker.stop()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
