"""Load requests and the bank's starting tables. Sealed requests need the freeze."""

import copy
import json
from functools import lru_cache
from pathlib import Path

from freeze import confirm_frozen

ROOT = Path(__file__).resolve().parent.parent
BANK = ROOT / "data" / "tau2-bench" / "data" / "tau2" / "domains" / "banking_knowledge"
OPEN_TASKS = ROOT / "data" / "raw" / "qwen3-8-max" / "results.json"
SEALED = ROOT / "results" / "sealed_test_ids.json"


@lru_cache
def sealed_ids() -> frozenset:
    return frozenset(json.loads(SEALED.read_text(encoding="utf-8"))["sealed_task_ids"])


def load_open_tasks() -> list[dict]:
    tasks = json.loads(OPEN_TASKS.read_text(encoding="utf-8"))["tasks"]
    return [task for task in tasks if task["id"] not in sealed_ids()]


def load_sealed_tasks() -> list[dict]:
    """The 20 sealed requests, for the final run only."""
    confirm_frozen()
    return [json.loads((BANK / "tasks" / f"{name}.json").read_text(encoding="utf-8")) for name in sorted(sealed_ids())]


@lru_cache
def _shared_tables() -> dict:
    database = json.loads((BANK / "db.json").read_text(encoding="utf-8"))
    return {name: table["data"] for name, table in database.items()}


def starting_tables(task: dict) -> dict:
    """The shared bank tables plus the rows this request adds to them."""
    tables = copy.deepcopy(_shared_tables())
    setup = (task.get("initial_state") or {}).get("initialization_data") or {}
    for name, table in (setup.get("agent_data") or {}).items():
        tables.setdefault(name, {}).update(copy.deepcopy(table["data"]))
    return tables


def tool_call(name: str, arguments: dict | None) -> tuple[str, dict]:
    """Unwrap call_discoverable_agent_tool, which hides the real tool inside."""
    arguments = arguments or {}
    if name != "call_discoverable_agent_tool":
        return name, arguments
    inner = arguments.get("arguments") or "{}"
    if isinstance(inner, str):
        try:
            inner = json.loads(inner)
        except json.JSONDecodeError:
            inner = {}
    return arguments.get("agent_tool_name", ""), inner if isinstance(inner, dict) else {}
