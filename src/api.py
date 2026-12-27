"""The amount check and the agent as a small web service.

Run:  uvicorn api:app --app-dir src        then open http://127.0.0.1:8000/docs

POST /check               works out one amount again. No model, no key, nothing stored.
POST /conversations       runs the agent on one open request. Needs the access code.
GET  /conversations/{id}  the result, once the chat has finished.

/check uses version 2 of the amount check. Live chats use version 1, which was
frozen for the final test.
"""

import os
import secrets
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Annotated, Literal

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from bank_state import load_open_tasks
from checks.recalculate import COVERED
from v2.amounts import check_payment

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
MOST_ROWS = 500
MOST_BYTES = 1_000_000
MOST_WAITING = 3  # chats running or waiting at one time
Rows = Annotated[dict[str, dict], Field(max_length=MOST_ROWS)]
Text = Annotated[str, Field(max_length=100)]

app = FastAPI(title="Right action, wrong amount", version="1.0.0")
worker = ThreadPoolExecutor(1)  # one chat at a time keeps inside the free limit
chats: dict[str, dict] = {}


class Proposal(BaseModel):
    """One action an agent wants to take, with the records needed to check it."""
    model_config = ConfigDict(extra="forbid")
    tool: Text
    arguments: Annotated[dict[Text, str | int | float | bool | None], Field(max_length=20)]
    accounts: Rows = {}
    credit_card_accounts: Rows = {}
    bank_account_transaction_history: Rows = {}


class Decision(BaseModel):
    decision: Literal["allow", "hold", "not_covered"]
    rule: str
    reason: str
    proposed: str | None
    allowed: list[str]


class NewChat(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: Annotated[str, Field(pattern=r"^task_\d{3}$")]
    version: Literal["baseline", "self_check", "code_checks"] = "code_checks"


def needs_code(x_access_code: Annotated[str, Header()] = "") -> None:
    expected = os.getenv("SERVICE_ACCESS_CODE", "")
    if not expected:
        raise HTTPException(503, "Live chats are switched off. Set SERVICE_ACCESS_CODE to turn them on.")
    if not secrets.compare_digest(x_access_code.encode(), expected.encode()):
        raise HTTPException(401, "The access code is missing or wrong.")


@app.middleware("http")
async def refuse_large_bodies(request: Request, go_on):
    """The size is read from the header, so a large body is refused before it is loaded."""
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "Content-Length is needed."}, 411)
        if int(size) > MOST_BYTES:
            return JSONResponse({"detail": "The request is too large."}, 413)
    return await go_on(request)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "live_chats": bool(os.getenv("SERVICE_ACCESS_CODE"))}


@app.post("/check")
def check(proposal: Proposal) -> Decision:
    if proposal.tool not in COVERED:
        return Decision(decision="not_covered", rule="", reason="no money rule for this tool", proposed=None, allowed=[])
    tables = proposal.model_dump(include={"accounts", "credit_card_accounts", "bank_account_transaction_history"})
    try:
        verdict = check_payment(proposal.tool, proposal.arguments, tables)
    except (KeyError, TypeError, AttributeError) as error:
        raise HTTPException(422, f"A record is missing a field the rule needs: {type(error).__name__}") from error
    return Decision(decision=verdict.status, rule=verdict.rule, reason=verdict.reason,
                    proposed=None if verdict.proposed is None else str(verdict.proposed),
                    allowed=[str(amount) for amount in verdict.allowed])


def run_chat(chat_id: str, task: dict, version: str) -> None:
    from run_live import run_one  # the benchmark takes seconds to load, so only when a chat needs it
    try:
        saved = run_one(task, version, 0, Path(__file__).resolve().parent.parent / "data" / "live" / "service" / chat_id)
        chats[chat_id] = {"status": "finished", "solved": saved["reward"] == 1.0, "seconds": saved["seconds"],
                          "amounts": saved["gate_log"], "nudges": saved["nudges"],
                          "messages": [{"role": m["role"], "text": m.get("content")}
                                       for m in saved["simulation"]["messages"] if m["role"] in ("user", "assistant")]}
    except Exception as error:  # the caller must learn that it failed; the details stay in the server log
        chats[chat_id] = {"status": "failed", "reason": type(error).__name__}
        raise


@app.post("/conversations", status_code=202, dependencies=[Depends(needs_code)])
def start_chat(new: NewChat) -> dict:
    task = next((t for t in load_open_tasks() if t["id"] == new.request_id), None)
    if task is None:
        raise HTTPException(404, "There is no open request with this id.")
    if sum(chat["status"] == "running" for chat in chats.values()) >= MOST_WAITING:
        raise HTTPException(429, "Three chats are already waiting. Try again later.")
    chat_id = uuid.uuid4().hex
    chats[chat_id] = {"status": "running"}
    worker.submit(run_chat, chat_id, task, new.version)
    return {"id": chat_id, "status": "running"}


@app.get("/conversations/{chat_id}", dependencies=[Depends(needs_code)])
def read_chat(chat_id: str) -> dict:
    if chat_id not in chats:
        raise HTTPException(404, "There is no chat with this id.")
    return chats[chat_id]
