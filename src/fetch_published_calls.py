"""Download published conversations and keep only what the two checks need.

Usage: python src/fetch_published_calls.py open
       python src/fetch_published_calls.py sealed --final   (once, after the freeze)

Each conversation is read in memory and thrown away. What stays in data/ is one
line per conversation: the money tools it called with their arguments (Check one),
and the agent's replies in order with the names of the calls that went through
(Check two).
A run that is already saved is skipped, so the script can be stopped and restarted.
"""

import gzip
import json
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from bank_state import sealed_ids, tool_call

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "data" / "tau2-bench" / "web" / "leaderboard" / "public" / "submissions" / "manifest.json"
BASE = "https://sierra-tau-bench-public.s3.us-west-2.amazonaws.com/submissions"
OUT = ROOT / "data" / "replay"
MONEY_TOOLS = (
    "apply_savings_account_credit", "apply_checking_account_credit", "apply_statement_credit",
    "submit_interest_discrepancy_report", "file_debit_card_transaction_dispute",
    "pay_credit_card_from_checking", "transfer_funds_between_bank_accounts",
)


def get_json(url: str) -> dict:
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as reply:
                body = reply.read()
            return json.loads(gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body)
        except (TimeoutError, OSError) as error:
            if attempt == 3 or getattr(error, "code", None) in (403, 404):
                raise
    raise AssertionError("not reached")


def went_through(answer: dict) -> bool:
    """Bank tools report many problems as plain text that starts with 'Error'."""
    text = (answer.get("content") or "").strip()
    return bool(text) and not answer.get("error") and not text.lower().startswith("error")


def read_conversation(conversation: dict) -> dict:
    """Answers follow their calls in the same order. Some runs leave out the ids."""
    calls, steps, messages = [], [], conversation["messages"]
    for position, message in enumerate(messages):
        if message["role"] == "assistant" and (message.get("content") or "").strip():
            steps.append(["said", message["content"]])
        made = message.get("tool_calls") or []
        answers = messages[position + 1: position + 1 + len(made)]
        for number, call in enumerate(made):
            answer = answers[number] if number < len(answers) else {}
            if answer and answer["role"] != "tool":
                raise ValueError("a tool call is not followed by its answer")
            if answer.get("id") and call.get("id") and answer["id"] != call["id"]:
                raise ValueError("a tool call and its answer do not belong together")
            if call["name"].startswith("unlock_"):
                continue
            tool, args = tool_call(call["name"], call.get("arguments"))
            if tool == "call_discoverable_user_tool":  # a tool the customer runs
                tool = args.get("discoverable_tool_name", tool)
            if went_through(answer):
                steps.append(["did", tool])
            if tool.startswith(MONEY_TOOLS):
                calls.append({"tool": tool, "args": args, "answer": (answer.get("content") or "")[:200],
                              "accepted": went_through(answer)})
    return {"calls": calls, "steps": steps}


def load_index(run: str) -> tuple[list[dict], str] | None:
    """Most runs have an index plus one file per conversation. One run has a single file."""
    base = f"{BASE}/{run}/trajectories/banking_knowledge"
    try:
        return get_json(f"{base}/results.json")["simulation_index"], base
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
    details = json.loads((MANIFEST.parent / run / "submission.json").read_text(encoding="utf-8"))
    name = (details.get("trajectory_files") or {}).get("banking_knowledge")
    if name is None:
        return None
    try:
        return get_json(f"{BASE}/{run}/trajectories/{name}")["simulations"], ""
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        return None


def fetch_run(run: str, group: str, pool: ThreadPoolExecutor) -> str:
    out = OUT / group / f"{run}.json"
    if out.exists():
        return "already saved"
    loaded = load_index(run)
    if loaded is None:
        return "NO BANKING CONVERSATIONS PUBLISHED"
    index, base = loaded
    wanted = [row for row in index if (row["task_id"] in sealed_ids()) == (group == "sealed")]

    def one(row: dict) -> dict:
        conversation = get_json(f"{base}/simulations/{row['id']}.json") if base else row
        reward = row["reward"] if base else (row.get("reward_info") or {}).get("reward")
        return {"task": row["task_id"], "try": row["trial"], "solved": reward == 1.0,
                **read_conversation(conversation)}

    lines = list(pool.map(one, wanted))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(lines), encoding="utf-8")
    return f"{len(lines)} conversations"


def main() -> None:
    group = sys.argv[1] if len(sys.argv) > 1 else ""
    if group not in ("open", "sealed"):
        sys.exit("say open or sealed")
    if group == "sealed" and "--final" not in sys.argv:
        sys.exit("The sealed requests are for the final run only. Add --final to confirm the freeze is done.")
    with ThreadPoolExecutor(48) as pool:
        for run in json.loads(MANIFEST.read_text(encoding="utf-8"))["submissions"]:
            print(run, fetch_run(run, group, pool), flush=True)


if __name__ == "__main__":
    main()
