"""
A2AClient — async HTTP client for sending A2A task requests between agents.

Usage:
    client = A2AClient()
    response = await client.send_task(
        agent_card=L2_AGENT_CARD,
        task=TaskRequest(id=str(uuid4()), agent_id="l2_agent", input=query, context=state_dict)
    )

    # Or with agent discovery:
    card = await client.discover_agent("l2_agent")
    response = await client.send_task_by_id(
        agent_id="l2_agent", input=query, context=state_dict
    )

The client also exposes send_task_sync() / send_task_by_id_sync() for use
inside synchronous LangGraph nodes.
"""
import logging
import uuid
from typing import Optional

import httpx

from backend.a2a.schemas import AgentCard, TaskRequest, TaskResponse
from backend.a2a.agent_cards import AGENT_REGISTRY

logger = logging.getLogger(__name__)


class A2AClient:
    """
    Async HTTP client for the A2A protocol.

    Sends TaskRequest to an agent's task endpoint and returns TaskResponse.
    Includes sync wrappers for use inside synchronous LangGraph nodes.

    Agent discovery is available via discover_agent(), which reads the
    AGENT_REGISTRY (or hits the /agents/{agent_id} discovery endpoint).
    """

    def __init__(self, base_url: Optional[str] = None, timeout: float = 120.0):
        if base_url is None:
            from backend.config import get_settings
            base_url = get_settings().a2a_base_url
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._http_client: Optional[httpx.AsyncClient] = None

    # ── Discovery ───────────────────────────────────────────────

    def discover_agent(self, agent_id: str) -> Optional[AgentCard]:
        """
        Look up an agent card from the local AGENT_REGISTRY by agent_id.

        Falls back to HTTP discovery (GET /agents/{agent_id}) if the
        agent is not found in the local registry.
        """
        card = AGENT_REGISTRY.get(agent_id)
        if card is not None:
            logger.info("[A2A] Discovered agent '%s' from local registry: %s", agent_id, card.name)
            return card

        # Fallback: HTTP discovery against the running server
        try:
            import asyncio
            import concurrent.futures

            async def _discover():
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(f"{self._base_url}/agents/{agent_id}")
                    resp.raise_for_status()
                    return AgentCard(**resp.json())

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(asyncio.run, _discover())
                card = future.result(timeout=10.0)

            if card:
                logger.info("[A2A] Discovered agent '%s' via HTTP discovery", agent_id)
            return card
        except Exception as exc:
            logger.error("[A2A] Discovery failed for agent '%s': %s", agent_id, exc)
            return None

    # ── Async interface ────────────────────────────────────────
    async def send_task(
        self,
        agent_card: AgentCard,
        task: TaskRequest,
    ) -> TaskResponse:
        """
        Send a TaskRequest to the agent's task endpoint and return a TaskResponse.

        The endpoint is constructed from agent_card.url.
        """
        endpoint = agent_card.url
        payload = task.model_dump()

        logger.info(
            "[A2A] Sending task %s → '%s' at %s",
            task.id,
            task.agent_id,
            endpoint,
        )

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            try:
                response = await client.post(endpoint, json=payload)
                response.raise_for_status()
                data = response.json()
                result = TaskResponse(**data)
                logger.info(
                    "[A2A] Task %s response from '%s': status=%s",
                    task.id,
                    task.agent_id,
                    result.status,
                )
                return result
            except httpx.HTTPStatusError as exc:
                logger.error(
                    "[A2A] HTTP %s sending task to '%s': %s",
                    exc.response.status_code,
                    task.agent_id,
                    exc,
                )
                return TaskResponse(
                    id=task.id,
                    agent_id=task.agent_id,
                    status="failed",
                    output={},
                    error=f"{exc.response.status_code}:{exc.response.text[:200]}",
                    metadata={"error_code": "AGENT_UNAVAILABLE" if exc.response.status_code == 503 else "HTTP_ERROR"},
                )
            except httpx.TimeoutException as exc:
                logger.error("[A2A] Timeout sending task to '%s': %s", task.agent_id, exc)
                return TaskResponse(
                    id=task.id,
                    agent_id=task.agent_id,
                    status="failed",
                    output={},
                    error="Timeout: agent did not respond within {:.0f}s".format(self._timeout),
                    metadata={"error_code": "TIMEOUT"},
                )
            except Exception as exc:
                logger.error("[A2A] send_task failed for '%s': %s", task.agent_id, exc)
                return TaskResponse(
                    id=task.id,
                    agent_id=task.agent_id,
                    status="failed",
                    output={},
                    error=f"{type(exc).__name__}:{str(exc)[:200]}",
                    metadata={"error_code": "AGENT_ERROR"},
                )

    async def send_task_by_id(
        self,
        agent_id: str,
        input: str,
        context: Optional[dict] = None,
        metadata: Optional[dict] = None,
    ) -> TaskResponse:
        """
        Discover an agent by ID and send a TaskRequest to it.

        This is the convenience interface used by LangGraph nodes:
            response = await client.send_task_by_id(
                agent_id="l2_agent",
                input="investigate VPN failure",
                context={...state...},
                metadata={"source_agent": "l1_agent"},
            )
        """
        card = self.discover_agent(agent_id)
        if card is None:
            logger.error("[A2A] Agent '%s' not found in registry", agent_id)
            return TaskResponse(
                id=f"task-{uuid.uuid4().hex[:12]}",
                agent_id=agent_id,
                status="failed",
                output={},
                error=f"Agent '{agent_id}' not found",
                metadata={"error_code": "INVALID_AGENT_ID"},
            )

        task = TaskRequest(
            id=f"task-{uuid.uuid4().hex[:12]}",
            agent_id=agent_id,
            input=input,
            context=context or {},
            metadata=metadata or {},
        )
        return await self.send_task(card, task)

    # ── Sync wrappers ──────────────────────────────────────────
    def send_task_sync(
        self,
        agent_card: AgentCard,
        task: TaskRequest,
    ) -> TaskResponse:
        """Synchronously send an A2A task (blocks until complete).

        Always dispatches to a fresh ThreadPoolExecutor thread and calls
        asyncio.run() there.  This works correctly inside AnyIO/uvicorn worker
        threads, which have no current event loop of their own.
        """
        # Same-process target: call the router handler directly (no HTTP round-trip).
        try:
            from backend.config import get_settings
            if self._base_url == get_settings().a2a_base_url.rstrip("/"):
                from backend.a2a.router import submit_task
                return submit_task(task.agent_id, task)
        except Exception as exc:
            logger.error("[A2A] in-process dispatch failed: %s", exc)
            return TaskResponse(
                id=task.id, agent_id=task.agent_id, status="failed", output={},
                error=f"{type(exc).__name__}:{str(exc)[:200]}",
                metadata={"error_code": "AGENT_ERROR"},
            )

        import asyncio
        import concurrent.futures

        async def _run():
            return await self.send_task(agent_card, task)

        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(asyncio.run, _run())
                return future.result(timeout=self._timeout)
        except Exception as exc:
            logger.error("[A2A] send_task_sync failed: %s", exc)
            return TaskResponse(
                id=task.id,
                agent_id=task.agent_id,
                status="failed",
                output={},
                error=f"{type(exc).__name__}:{str(exc)[:200]}",
                metadata={"error_code": "SYNC_ERROR"},
            )

    def send_task_by_id_sync(
        self,
        agent_id: str,
        input: str,
        context: Optional[dict] = None,
        metadata: Optional[dict] = None,
    ) -> TaskResponse:
        """Synchronous convenience wrapper: discover agent, build task, send via A2A."""
        card = self.discover_agent(agent_id)
        if card is None:
            logger.error("[A2A] Agent '%s' not found in registry", agent_id)
            return TaskResponse(
                id=f"task-{uuid.uuid4().hex[:12]}",
                agent_id=agent_id,
                status="failed",
                output={},
                error=f"Agent '{agent_id}' not found",
                metadata={"error_code": "INVALID_AGENT_ID"},
            )

        task = TaskRequest(
            id=f"task-{uuid.uuid4().hex[:12]}",
            agent_id=agent_id,
            input=input,
            context=context or {},
            metadata=metadata or {},
        )
        return self.send_task_sync(card, task)
