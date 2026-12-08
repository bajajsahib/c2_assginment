"""MCP server exposing search_knowledge, get_document_section and list_sources.

Transports:
  * streamable HTTP (default, port 8001): the API key is read from the X-API-Key header
    (or "Authorization: Bearer <key>"). Missing or bad keys get HTTP 401 before MCP runs.
  * stdio (--stdio): for Claude Desktop / Claude Code. The key comes from SKA_API_KEY in the
    server's environment, set once when the server is configured.

The team is always derived from the key. No tool accepts a team argument.
"""
from __future__ import annotations

import json
import os
import sys

from mcp.server.fastmcp import Context, FastMCP
from starlette.responses import JSONResponse

from . import config
from .service import KnowledgeService, Unauthorized

_service: KnowledgeService | None = None


def get_service() -> KnowledgeService:
    global _service
    if _service is None:
        _service = KnowledgeService.build()
    return _service


def _header_key(headers) -> str | None:
    key = headers.get("x-api-key")
    if key:
        return key
    auth = headers.get("authorization", "")
    return auth[7:] if auth.lower().startswith("bearer ") else None


def _raw_key(ctx: Context) -> str | None:
    req = ctx.request_context.request  # starlette Request over HTTP, None over stdio
    if req is not None:
        return _header_key(req.headers)
    return os.getenv("SKA_API_KEY")


def create_mcp(service: KnowledgeService | None = None) -> FastMCP:
    svc_ref = service

    def svc() -> KnowledgeService:
        return svc_ref or get_service()

    mcp = FastMCP(
        "secure-knowledge-assistant",
        instructions=("Search company documents. Results are limited to what the caller's API key "
                      "allows. If nothing is found, say you don't know."),
        host="0.0.0.0", port=int(os.getenv("MCP_PORT", "8001")),
        stateless_http=True, json_response=True,
    )

    @mcp.tool()
    def search_knowledge(query: str, ctx: Context, top_k: int = 5) -> str:
        """Search the company knowledge base. Returns the most relevant document sections with
        title, section, version, date and text, or a not-found message."""
        s = svc()
        try:
            p = s.authenticate(_raw_key(ctx), "search_knowledge", query)
        except Unauthorized:
            raise PermissionError("401 Unauthorized")
        hits = s.search(p, query, top_k)
        if not hits:
            return config.NOT_FOUND_MESSAGE
        return json.dumps({"results": [
            {**h.chunk.citation(), "score": round(h.score, 2), "text": h.chunk.text} for h in hits]})

    @mcp.tool()
    def get_document_section(doc_id: str, section_id: str, ctx: Context) -> str:
        """Fetch the full text of one section, using doc_id and section_id from search_knowledge
        or list_sources. Missing and restricted sections give the same not-found message."""
        s = svc()
        try:
            p = s.authenticate(_raw_key(ctx), "get_document_section", f"{doc_id}/{section_id}")
        except Unauthorized:
            raise PermissionError("401 Unauthorized")
        chunk = s.get_section(p, doc_id, section_id)
        if chunk is None:
            return config.NOT_FOUND_MESSAGE
        return json.dumps({**chunk.citation(), "text": chunk.text})

    @mcp.tool()
    def list_sources(ctx: Context) -> str:
        """List the documents the caller may read (title, doc_id, version, date, section ids)."""
        s = svc()
        try:
            p = s.authenticate(_raw_key(ctx), "list_sources")
        except Unauthorized:
            raise PermissionError("401 Unauthorized")
        return json.dumps({"sources": s.list_sources(p)})

    return mcp


class ApiKeyMiddleware:
    """Pure ASGI middleware: rejects requests without a valid key with HTTP 401."""

    def __init__(self, app, service_getter):
        self.app, self.service_getter = app, service_getter

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = {k.decode().lower(): v.decode() for k, v in scope["headers"]}
            svc = self.service_getter()
            if svc.keys.authenticate(_header_key(headers)) is None:
                svc.audit.record(team="-", key_id="-", tool="mcp", query="", outcome="denied_401")
                resp = JSONResponse({"error": "Invalid or missing API key"}, status_code=401,
                                    headers={"WWW-Authenticate": "ApiKey"})
                return await resp(scope, receive, send)
        await self.app(scope, receive, send)


def create_http_app(service: KnowledgeService | None = None):
    mcp = create_mcp(service)
    return ApiKeyMiddleware(mcp.streamable_http_app(), lambda: service or get_service())


def main() -> None:
    if "--stdio" in sys.argv:
        create_mcp().run(transport="stdio")
    else:
        import uvicorn
        get_service()
        uvicorn.run(create_http_app(), host="0.0.0.0", port=int(os.getenv("MCP_PORT", "8001")))


if __name__ == "__main__":
    main()
