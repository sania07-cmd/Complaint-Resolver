"""FastAPI app factory."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router

app = FastAPI(title="GenAI Complaint Resolver", version="0.1.0-demo",
              description="Progress demo: deterministic core, rules R1–R22, decision table, execution policy, audit log.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])
app.include_router(router)
