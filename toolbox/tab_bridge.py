"""Bridge between the toolbox and the Chrome extension.

The agent's tool call goes into a queue. The extension picks it up
(GET /tab/next), runs it in the user's ÖBB tab, and posts the result
(POST /tab/result). call_tool() waits for that result.

Drop into the toolbox:
    from tab_bridge import bridge, router
    app.include_router(router)                       # FastAPI app
    result = await bridge.call_tool("search_connections", {...})

Token: set TAB_TOKEN in .env. The extension sends it as "Authorization: Bearer <token>".
"""
import asyncio
import os
import uuid

from fastapi import APIRouter, Header, HTTPException, Response

TAB_TOKEN = os.environ.get("TAB_TOKEN", "")


class TabBridge:
    def __init__(self):
        self.jobs: asyncio.Queue = asyncio.Queue()
        self.waiting: dict[str, asyncio.Future] = {}

    async def call_tool(self, tool: str, args: dict, timeout: float = 60) -> dict:
        job_id = uuid.uuid4().hex
        fut = asyncio.get_running_loop().create_future()
        self.waiting[job_id] = fut
        await self.jobs.put({"id": job_id, "tool": tool, "args": args})
        try:
            reply = await asyncio.wait_for(fut, timeout)
        except asyncio.TimeoutError:
            return {"ok": False, "error": "The browser extension did not answer. Is Chrome open with the extension?"}
        finally:
            self.waiting.pop(job_id, None)
        return reply

    def next_job(self):
        try:
            return self.jobs.get_nowait()
        except asyncio.QueueEmpty:
            return None

    def deliver(self, reply: dict):
        fut = self.waiting.get(reply.get("id"))
        if fut and not fut.done():
            fut.set_result(reply)


bridge = TabBridge()
router = APIRouter()


def _check(authorization: str | None):
    if not TAB_TOKEN or authorization != f"Bearer {TAB_TOKEN}":
        raise HTTPException(status_code=401)


@router.get("/tab/next")
async def tab_next(authorization: str | None = Header(default=None)):
    _check(authorization)
    job = bridge.next_job()
    if job is None:
        return Response(status_code=204)
    return job


@router.post("/tab/result", status_code=204)
async def tab_result(reply: dict, authorization: str | None = Header(default=None)):
    _check(authorization)
    bridge.deliver(reply)
    return Response(status_code=204)
