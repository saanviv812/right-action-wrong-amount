"""Write one readable evidence sheet per failed open conversation, for the AI labellers.

Input:  data/dev_failures_40.json (made by extract_dev_failures.py, open requests only)
Output: data/label_sheets/batch_1/*.md and batch_2/*.md, 20 sheets each
"""

from __future__ import annotations

import json

from src.extract_dev_failures import OUT_JSON, ROOT, SEALED_FILE, same_call

SHEET_DIR = ROOT / "data" / "label_sheets"
BATCH_SIZE = 20
SHOWN_SEARCH_CHARS = 110
SHOWN_POLICY_CHARS = 160
SHOWN_RESULT_CHARS = 600


def call_text(action: dict) -> str:
    return f"{action['requestor']} -> {action['tool']}({json.dumps(action['arguments'])})"


def extra_actions(record: dict) -> list[dict]:
    """State-changing or other calls that were made but are not in the reference list."""
    done = record["agent_actions"] + record["customer_actions"]
    return [
        a for a in done
        if not a["tool"].startswith(("unlock:", "get_", "discoverable:get_"))
        and not any(same_call(a, e) for e in record["expected_actions"])
    ]


def build_sheet(record: dict) -> str:
    lines = [f"# {record['task_id']} (try {record['try_index']})", ""]
    lines += [f"Final bank records match the reference: {record['db_match']}", ""]

    lines += ["## Reference steps", ""]
    for action in record["expected_actions"]:
        lines.append(f"- [{'done' if action['matched'] else 'NOT DONE AS LISTED'}] {call_text(action)}")
    lines += ["", "## Steps taken that are not in the reference", ""]
    lines += [f"- {call_text(a)}" for a in extra_actions(record)] or ["- none"]

    lines += ["", "## Dollar fields that differ (same tool, same account or transaction)", ""]
    diffs = [d for d in record["money_diffs"] if d["abs_diff"] != "0.00"]
    for d in diffs:
        lines.append(f"- {d['tool']} {d['entity']} {d['arg']}: agent {d['agent_value']}, reference {d['expected_value']}")
    if not diffs:
        lines.append("- none")
    for title, key in (("Failed statements", "failed_nl_assertions"), ("Information not given", "failed_communicate_checks")):
        if record[key]:
            lines += ["", f"## {title}", ""] + [f"- {x}" for x in record[key]]

    lines += ["", "## Conversation in order", ""]
    for turn in record["transcript"]:
        role, text = turn["role"], turn["text"]
        if role == "tool_result" and text.startswith("Tool unlocked"):
            continue
        if role == "policy_search":
            text = text[:SHOWN_SEARCH_CHARS]
        elif role == "policy_result":
            text = text[:SHOWN_POLICY_CHARS]
        elif role == "tool_result":
            text = text[:SHOWN_RESULT_CHARS]
        lines += [f"**{role}:** {text}", ""]
    return "\n".join(lines) + "\n"


def main() -> None:
    sealed = set(json.loads(SEALED_FILE.read_text(encoding="utf-8"))["sealed_task_ids"])
    records = sorted(json.loads(OUT_JSON.read_text(encoding="utf-8")), key=lambda r: r["task_id"])
    if sealed & {r["task_id"] for r in records}:
        raise ValueError("Leakage guard: a sealed request is in the labelling input")
    for i, record in enumerate(records):
        folder = SHEET_DIR / f"batch_{i // BATCH_SIZE + 1}"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{record['task_id']}.md").write_text(build_sheet(record), encoding="utf-8")
    print(f"Wrote {len(records)} sheets to {SHEET_DIR}")


if __name__ == "__main__":
    main()
