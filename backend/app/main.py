"""Create and configure the FastAPI application served by the backend."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.ai.llm import factory as llm
from app.api.routes import router


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Load the LLM settings saved from the Settings page (if any) before serving."""
    try:
        from app.db import SessionLocal
        with SessionLocal() as db:
            llm.load_saved(db)
    except Exception:          # no DB yet: fall back to .env, the app still starts
        pass
    yield


# The local Vite origin is allowed so the browser client can call the API directly.
app = FastAPI(title="ResolveIQ", version="0.2.0-demo", lifespan=lifespan,
              description="Progress demo: deterministic core, rules R1–R22, decision table, execution policy, audit log.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])
app.include_router(router)
