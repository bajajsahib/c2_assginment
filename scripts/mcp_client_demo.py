"""Call the running MCP server with a real MCP client.

  python scripts/mcp_client_demo.py http sk-demo-finance-8d2e6a4b1c90
  python scripts/mcp_client_demo.py stdio sk-demo-hr-3f9a1c7e5b2d
"""
import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client


async def run(session: ClientSession):
    await session.initialize()
    tools = await session.list_tools()
    print("tools:", [t.name for t in tools.tools])
    for name, args in [("list_sources", {}),
                       ("search_knowledge", {"query": "salary bands"}),
                       ("search_knowledge", {"query": "How many days can I work abroad?", "top_k": 2}),
                       ("get_document_section", {"doc_id": "hr-salary-bands", "section_id": "band-structure"})]:
        res = await session.call_tool(name, args)
        print(f"\n> {name} {args}\n{res.content[0].text[:400]}")


async def main(mode: str, key: str):
    if mode == "http":
        async with streamablehttp_client("http://localhost:8001/mcp", headers={"X-API-Key": key}) as (r, w, _):
            async with ClientSession(r, w) as s:
                await run(s)
    else:
        params = StdioServerParameters(command=sys.executable, args=["-m", "ska.mcp_server", "--stdio"],
                                       env={"SKA_API_KEY": key, "PYTHONPATH": "."})
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await run(s)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], sys.argv[2]))
