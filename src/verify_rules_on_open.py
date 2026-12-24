"""Run Check one on the correct answers of the 77 open requests.

A rule that disagrees with a correct answer would stop a correct payment, so
this is the first test every rule has to pass. Sealed requests are refused.
Writes results/rule_check_open.json
"""

import json
from collections import Counter
from pathlib import Path

from bank_state import load_open_tasks, starting_tables, tool_call
from checks.recalculate import COVERED, check_amount

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    lines, counts = [], Counter()
    for task in load_open_tasks():
        tables = starting_tables(task)
        for action in task["evaluation_criteria"].get("actions") or []:
            tool, args = tool_call(action["name"], action.get("arguments"))
            if tool not in COVERED or not args:
                continue
            verdict = check_amount(tool, args, tables)
            counts[(verdict.rule, verdict.status)] += 1
            lines.append({"task": task["id"], "tool": tool, "rule": verdict.rule,
                          "status": verdict.status, "reason": verdict.reason})
    summary = [{"rule": r, "status": s, "calls": n} for (r, s), n in sorted(counts.items())]
    out = ROOT / "results" / "rule_check_open.json"
    out.write_text(json.dumps({"summary": summary, "calls": lines}, indent=2) + "\n", encoding="utf-8")
    for row in summary:
        print(row)
    for line in lines:
        if line["status"] != "allow":
            print("  ", line["task"], line["rule"], line["status"], line["reason"])


if __name__ == "__main__":
    main()
