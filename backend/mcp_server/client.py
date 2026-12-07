"""
MCPClient — async HTTP client for calling the MCP server from LangGraph nodes.

Usage:
    client = MCPClient()
    result = await client.call_tool("search_knowledge_base", {"query": "VPN issue"})

The base URL is resolved from settings (MCP_SERVER_URL env var, default http://127.0.0.1:8001).
"""
import logging
from typing import Any, Dict

import httpx

logger = logging.getLogger(__name__)


class MCPClient:
    """
    Async client for the MCP server.

    Wraps httpx.AsyncClient and exposes a single call_tool() coroutine.
    Can also be used synchronously via call_tool_sync() for use in sync LangGraph nodes.
    """

    def __init__(self, base_url: str | None = None, timeout: float = 30.0):
        if base_url is None:
            from backend.config import get_settings
            base_url = get_settings().mcp_server_url
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    # ── Async interface ───────────────────────────────────────
    async def call_tool(self, name: str, arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
        """Call a named MCP tool asynchronously and return its result dict."""
        payload = {"name": name, "arguments": arguments or {}}
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            try:
                response = await client.post(
                    f"{self._base_url}/tools/call",
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                if data.get("error"):
                    logger.warning("[MCPClient] Tool '%s' returned error: %s", name, data["error"])
                return data.get("result", {})
            except httpx.HTTPStatusError as exc:
                logger.error("[MCPClient] HTTP %s calling '%s': %s", exc.response.status_code, name, exc)
                return {"error": f"HTTP {exc.response.status_code}"}
            except Exception as exc:
                logger.error("[MCPClient] Failed calling tool '%s': %s", name, exc)
                return {"error": str(type(exc).__name__)}

    async def list_tools(self) -> list:
        """Return the list of tool descriptors from the MCP server."""
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            try:
                response = await client.get(f"{self._base_url}/tools/list")
                response.raise_for_status()
                return response.json().get("tools", [])
            except Exception as exc:
                logger.error("[MCPClient] list_tools failed: %s", exc)
                return []

    # ── Sync interface (for use inside sync LangGraph nodes) ──
    def call_tool_sync(self, name: str, arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
        """Call a named MCP tool synchronously (blocks until complete).

        asyncio.get_event_loop() raises RuntimeError inside AnyIO/uvicorn worker
        threads because they have no current event loop.  The safe pattern is to
        always dispatch to a fresh thread and call asyncio.run() there, which
        creates its own event loop for the duration of the call.
        """
        import asyncio
        import concurrent.futures
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(asyncio.run, self.call_tool(name, arguments))
                return future.result(timeout=self._timeout)
        except Exception as exc:
            logger.error("[MCPClient] call_tool_sync failed for '%s': %s", name, exc)
            return {"error": str(type(exc).__name__)}
