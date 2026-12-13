import os
from contextlib import asynccontextmanager
from typing import AsyncIterator

from dotenv import load_dotenv
load_dotenv()  # no-op in production when .env is absent

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from langgraph.checkpoint.memory import MemorySaver

from app.graph import build_graph
from app.routers import health, runs


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    checkpointer = MemorySaver()
    app.state.graph = build_graph(checkpointer=checkpointer)
    yield


app = FastAPI(
    title="Talent Market Scout",
    description="AI-powered job market intelligence agent.",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health.router, prefix="/api")
app.include_router(runs.router, prefix="/api")

# Serve the chat UI — static/ must exist (it is committed to the repo)
if os.path.isdir("static"):
    app.mount("/", StaticFiles(directory="static", html=True), name="static")
