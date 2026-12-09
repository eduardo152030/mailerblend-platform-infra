"""Minimal application used by the isolated QA project and contract tests."""
from fastapi import FastAPI
from .routes import router

app = FastAPI(title="EVA Agent Notifications QA")
app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "agent-notifications-qa"}
