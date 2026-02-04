import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.api.exceptions import auth_exception_handler
from src.api.v1.router import router as api_router
from src.application.auth.service import AuthError
from src.infrastructure.database import init_db
from src.infrastructure.messaging import RabbitMQConnection, RPCClient
from src.infrastructure.messaging.rpc_client import RPCError, RPCTimeoutError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Global RPC client instance
_rpc_client: RPCClient | None = None


def get_app_rpc_client() -> RPCClient:
    """Get global RPC client instance."""
    if _rpc_client is None:
        raise RuntimeError("RPC client not initialized")
    return _rpc_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    global _rpc_client

    logger.info("Starting application...")

    # Initialize database connection
    await init_db()
    logger.info("Database initialized")

    # Initialize RabbitMQ connection
    rabbit_conn = await RabbitMQConnection.get_instance()
    await rabbit_conn.connect()
    logger.info("RabbitMQ connected")

    # Initialize RPC client
    _rpc_client = RPCClient(rabbit_conn)
    await _rpc_client.setup()
    logger.info("RPC client ready")

    yield

    # Cleanup
    logger.info("Shutting down...")

    if _rpc_client:
        await _rpc_client.close()

    await rabbit_conn.close()
    logger.info("Shutdown complete")


app = FastAPI(
    title="Notes API",
    description="FastAPI Notes Service with RabbitMQ",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Exception handlers
app.add_exception_handler(AuthError, auth_exception_handler)


@app.exception_handler(RPCTimeoutError)
async def rpc_timeout_handler(request: Request, exc: RPCTimeoutError) -> JSONResponse:
    """Handle RPC timeout errors."""
    logger.error(f"RPC timeout: {exc}")
    return JSONResponse(
        status_code=status.HTTP_504_GATEWAY_TIMEOUT,
        content={"detail": "Service temporarily unavailable"},
    )


@app.exception_handler(RPCError)
async def rpc_error_handler(request: Request, exc: RPCError) -> JSONResponse:
    """Handle RPC errors."""
    logger.error(f"RPC error: {exc}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": str(exc)},
    )


# Include routers
app.include_router(api_router)


@app.get("/health", tags=["health"])
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
