from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import router as api_router
from src.core.config import settings
from src.services.cache.redis import redis_client
from src.services.queue.rabbit import rabbitmq_client

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.API_V1_STR)


@app.on_event("startup")
async def startup_event() -> None:
    """Connect to services on startup."""
    await rabbitmq_client.connect()
    await redis_client.connect()


@app.on_event("shutdown")
async def shutdown_event() -> None:
    """Close connections on shutdown."""
    await rabbitmq_client.close()
    await redis_client.close()
