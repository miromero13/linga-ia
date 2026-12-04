"""HTTP application entry point for the LingaIA clinical application."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.router import router as api_router
from .core.config import settings
from .modules.translator.service import shutdown_calls, watchdog_loop


frontend_origin = settings.frontend_origin
allowed_origins = [settings.frontend_origin]
if frontend_origin and frontend_origin not in allowed_origins:
    allowed_origins.append(frontend_origin)

@asynccontextmanager
async def lifespan(_app: FastAPI):
    watchdog = asyncio.create_task(watchdog_loop())
    try:
        yield
    finally:
        watchdog.cancel()
        try:
            await watchdog
        except asyncio.CancelledError:
            pass
        await shutdown_calls()


app = FastAPI(
    title=settings.app_title,
    version=settings.app_version,
    description="Clinical application API.",
    lifespan=lifespan,
)
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)
