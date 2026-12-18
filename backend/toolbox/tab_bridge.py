"""Bridge to the ÖBB Chrome extension (from branch C, toolbox/tab_bridge.py, adapted).

Tool calls go into a queue. The extension in the user's own browser polls GET /tab/next, runs the job inside the
user's ÖBB tab (ÖBB blocks calls from servers; we respect that), and posts POST /tab/result. call_tool() waits.
Auth: TAB_TOKEN from deploy/.env; the extension sends "Authorization: Bearer <TAB_TOKEN>". One queue (single-user demo).
"""
from __future__ import annotations

import asyncio
import hmac
import os
import uuid

from fastapi import APIRouter, Header, HTTPException, Response

TAB_TIMEOUT_S = float(os.environ.get("TOOLBOX_TAB_TIMEOUT_S", "40"))   # below the runner's 45 s tool timeout


class TabBridge:
    def __init__(self) -> None:
        self.jobs: asyncio.Queue = asyncio.Queue()
        self.waiting: dict[str, asyncio.Future] = {}
        self.last_poll: float | None = None

    async def call_tool(self, tool: str, args: dict, timeout: float = TAB_TIMEOUT_S) -> dict:
        job_id = uuid.uuid4().hex
        fut = asyncio.get_running_loop().create_future()
        self.waiting[job_id] = fut
        await self.jobs.put({"id": job_id, "tool": tool, "args": args})
        try:
            return await asyncio.wait_for(fut, timeout)
        except asyncio.TimeoutError:
            return {"ok": False, "error": "The browser extension did not answer. Is Chrome open with the extension?"}
        finally:
            self.waiting.pop(job_id, None)

    def next_job(self):
        self.last_poll = asyncio.get_event_loop().time()
        while True:
            try:
                job = self.jobs.get_nowait()
            except asyncio.QueueEmpty:
                return None
            if job["id"] in self.waiting:          # skip jobs whose caller already timed out
                return job

    def deliver(self, reply: dict) -> None:
        fut = self.waiting.get(reply.get("id"))
        if fut and not fut.done():
            fut.set_result(reply)


bridge = TabBridge()
router = APIRouter()


def _check(authorization: str | None) -> None:
    token = os.environ.get("TAB_TOKEN", "")
    if not token or not authorization or not hmac.compare_digest(authorization, f"Bearer {token}"):
        raise HTTPException(status_code=401)


@router.get("/tab/next")
async def tab_next(authorization: str | None = Header(default=None)):
    _check(authorization)
    job = bridge.next_job()
    return Response(status_code=204) if job is None else job


@router.post("/tab/result", status_code=204)
async def tab_result(reply: dict, authorization: str | None = Header(default=None)):
    _check(authorization)
    bridge.deliver(reply)
    return Response(status_code=204)
