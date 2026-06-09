"""
Supply Chain Command Centre — FastAPI application.
Replaces the old OpenAI/Neo4j-based main.py.
"""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.config import settings
from app.database import init_db
from app.routers import forecast, simulate, optimize, procurement, validation

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initialising database…")
    await init_db()
    logger.info("Database ready.")
    yield
    logger.info("Shutting down.")


app = FastAPI(
    title="Supply Chain Command Centre",
    description="Agentic AI procurement intelligence powered by MiroFish + LangGraph + Ollama",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PREFIX = settings.api_prefix

app.include_router(forecast.router,    prefix=PREFIX)
app.include_router(simulate.router,    prefix=PREFIX)
app.include_router(optimize.router,    prefix=PREFIX)
app.include_router(procurement.router, prefix=PREFIX)
app.include_router(validation.router,  prefix=PREFIX)


@app.get(f"{PREFIX}/health")
async def root_health():
    from app.services.llm import check_ollama_health
    ollama = await check_ollama_health()
    return {
        "status": "ok",
        "version": "2.0.0",
        "ollama": "online" if ollama else "offline (keyword fallback active)",
        "prefix": PREFIX,
    }


# Serve the frontend HTML at root — must come after API routes
FRONTEND_DIR = Path(__file__).parent.parent.parent  # supply-chain-command-center-v4/
HTML_FILE = FRONTEND_DIR / "procurement-world-simulator.html"


@app.get("/")
async def serve_frontend():
    return FileResponse(HTML_FILE)


@app.get("/procurement-world-simulator.html")
async def serve_frontend_explicit():
    return FileResponse(HTML_FILE)
