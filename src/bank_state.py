"""Load requests and the bank's starting tables. Sealed requests need the freeze."""

import copy
import json
from functools import lru_cache
from pathlib import Path

from freeze import confirm_frozen

ROOT = Path(__file__).resolve().parent.parent
BANK = ROOT / "data" / "tau2-bench" / "data" / "tau2" / "domains" / "banking_knowledge"
SEALED = ROOT / "results" / "sealed_test_ids.json"


@lru_cache
def sealed_ids() -> frozenset:
    return frozenset(json.loads(SEALED.read_text(encoding="utf-8"))["sealed_task_ids"])


def _load(names: list[str]) -> list[dict]:
    return [json.loads((BANK / "tasks" / f"{name}.json").read_text(encoding="utf-8")) for name in sorted(names)]


def load_open_tasks() -> list[dict]:
    """Sealed files are skipped by name and never opened."""
    return _load([file.stem for file in (BANK / "tasks").glob("task_*.json") if file.stem not in sealed_ids()])


def load_sealed_tasks() -> list[dict]:
    """The 20 sealed requests, for the final run only."""
    confirm_frozen()
    return _load(list(sealed_ids()))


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
