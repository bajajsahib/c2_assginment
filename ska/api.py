"""REST API: POST /ask with API-key authentication."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, Field

from .agent import Agent
from .service import KnowledgeService, Unauthorized


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


class Citation(BaseModel):
    doc_id: str
    title: str
    section: str
    section_id: str
    version: str
    date: str


class AskResponse(BaseModel):
    answer: str
    found: bool
    citations: list[Citation]


def extract_key(x_api_key: str | None, authorization: str | None) -> str | None:
    if x_api_key:
        return x_api_key
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:]
    return None


def create_app(service: KnowledgeService | None = None) -> FastAPI:
    state: dict = {}

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        svc = service or KnowledgeService.build()
        state["svc"], state["agent"] = svc, Agent(svc)
        yield

    app = FastAPI(title="Secure Knowledge Assistant", version="1.0", lifespan=lifespan)
    if service is not None:  # tests and eval can use the app without running lifespan
        state["svc"], state["agent"] = service, Agent(service)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/ask", response_model=AskResponse)
    def ask(body: AskRequest, request: Request,
            x_api_key: str | None = Header(
                default=None, alias="x-api-key",
                description="Your API key, e.g. sk-demo-hr-3f9a1c7e5b2d (the key sets your team).")):
        svc: KnowledgeService = state["svc"]
        try:
            # "Authorization: Bearer <key>" is also accepted; it is read here so it stays out of /docs.
            principal = svc.authenticate(
                extract_key(x_api_key, request.headers.get("authorization")), "ask", body.question)
        except Unauthorized:
            raise HTTPException(status_code=401, detail="Invalid or missing API key",
                                headers={"WWW-Authenticate": "ApiKey"})
        result = state["agent"].ask(principal, body.question)
        svc.audit.record(team=principal.team, key_id=principal.key_id, tool="ask",
                         query=body.question,
                         outcome="answered" if result["found"] else "not_found")
        return AskResponse(answer=result["answer"], found=result["found"],
                           citations=result["citations"])

    return app


def app_factory() -> FastAPI:  # uvicorn --factory ska.api:app_factory
    return create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("ska.api:app_factory", factory=True, host="0.0.0.0",
                port=int(os.getenv("PORT", "8000")))
