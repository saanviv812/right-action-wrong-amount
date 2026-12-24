"""Compare Check one's decisions with the benchmark's correct actions.

Usage: python src/score_replay.py open
       python src/score_replay.py sealed   (once, after the freeze)
This script may read the correct answers. The checks and the agent never import it.
Writes results/replay_<group>.json
"""

import json
import math
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

from bank_state import load_open_tasks, load_sealed_tasks, starting_tables, tool_call
from checks.recalculate import COVERED, MOVES_MONEY, check_amount, money

ROOT = Path(__file__).resolve().parent.parent
TARGET = {
    "apply_savings_account_credit_6831": "account_id",
    "submit_interest_discrepancy_report_7294": "account_id",
    "apply_checking_account_credit_5829": "account_id",
    "apply_statement_credit_8472": "credit_card_account_id",
    "file_debit_card_transaction_dispute_6281": "transaction_id",
}


def exact_upper_95(hits: int, total: int) -> float | None:
    """Exact (Clopper-Pearson) upper end of the two-sided 95% range."""
    if total == 0:
        return None
    if hits == total:
        return 1.0
    low, high = hits / total, 1.0
    for _ in range(60):  # find the rate where so few hits has a 2.5% chance
        middle = (low + high) / 2
        if not 0 < middle < 1:
            break
        # Logarithms keep the very large counts inside what a float can hold.
        chance = sum(math.exp(math.lgamma(total + 1) - math.lgamma(k + 1) - math.lgamma(total - k + 1)
                              + k * math.log(middle) + (total - k) * math.log1p(-middle)) for k in range(hits + 1))
        low, high = (middle, high) if chance > 0.025 else (low, middle)
    return high


def right_amounts(task: dict) -> dict:
    """(tool, account or card or payment) -> the correct amounts."""
    found = defaultdict(set)
    for action in task["evaluation_criteria"].get("actions") or []:
        tool, args = tool_call(action["name"], action.get("arguments"))
        if tool in COVERED and args.get(COVERED[tool][0]) is not None:
            found[(tool, args.get(TARGET[tool]))].add(money(args[COVERED[tool][0]]))
    return found


def score_conversation(calls: list[dict], right: dict, tables: dict) -> list[dict]:
    """One unit for the first accepted amount on each account, card or payment."""
    units, seen = [], set()
    for call in calls:
        tool, args = call["tool"], call["args"]
        if tool not in COVERED or not call["accepted"] or args.get(COVERED[tool][0]) is None:
            continue
        key = (tool, args.get(TARGET[tool]))
        if key in seen:
            continue
        seen.add(key)
        proposed = money(args[COVERED[tool][0]])
        if key not in right:
            group, gap = "no matching action", None
        elif proposed in right[key]:
            group, gap = "correct", Decimal(0)
        else:
            group = "wrong"
            gap = min((proposed - r for r in right[key]), key=abs)
        verdict = check_amount(tool, args, tables)
        units.append({"tool": tool, "rule": COVERED[tool][1], "moves_money": tool in MOVES_MONEY,
                      "group": group, "decision": verdict.status, "proposed": str(proposed),
                      "gap": None if gap is None else str(gap)})
    return units


def summarise(units: list[dict]) -> dict:
    out = {}
    for group in ("wrong", "correct", "no matching action"):
        mine = [u for u in units if u["group"] == group]
        held = [u for u in mine if u["decision"] == "hold"]
        out[group] = {
            "amounts": len(mine), "requests": len({u["task"] for u in mine}), "held": len(held),
            "not_covered": sum(u["decision"] == "not_covered" for u in mine),
            "held_rate": len(held) / len(mine) if mine else None,
            "held_rate_upper_95": exact_upper_95(len(held), len(mine)),
            "dollars_proposed": str(sum((Decimal(u["proposed"]) for u in mine), Decimal(0))),
        }
    wrong = [u for u in units if u["group"] == "wrong"]
    gaps = [Decimal(u["gap"]) for u in wrong]
    out["size_of_errors"] = {
        "paid_too_much": sum(g > 0 for g in gaps), "paid_too_little": sum(g < 0 for g in gaps),
        "dollars_too_much": str(sum((g for g in gaps if g > 0), Decimal(0))),
        "dollars_too_little": str(-sum((g for g in gaps if g < 0), Decimal(0))),
        "dollars_wrong_and_held": str(sum((abs(Decimal(u["gap"])) for u in wrong if u["decision"] == "hold"), Decimal(0))),
        "median_gap": str(sorted(abs(g) for g in gaps)[len(gaps) // 2]) if gaps else None,
    }
    return out


def verdict_on_check(money_units: list[dict]) -> str:
    """The rule from TEST_PLAN.md, in the same order."""
    s = summarise(money_units)
    wrong, correct = s["wrong"], s["correct"]
    if min(wrong["amounts"], correct["amounts"]) < 20 or min(wrong["requests"], correct["requests"]) < 3:
        return "log only"
    if wrong["held_rate"] < 0.5 or correct["held_rate"] > 0.10:
        return "drop"
    return "keep"


def score_group(group: str, tasks: list[dict]) -> dict:
    tables = {t["id"]: starting_tables(t) for t in tasks}
    right = {t["id"]: right_amounts(t) for t in tasks}
    units, conversations, solved = [], Counter(), Counter()
    for file in sorted((ROOT / "data" / "replay" / group).glob("*.json")):
        for line in json.loads(file.read_text(encoding="utf-8")):
            conversations[file.stem] += 1
            solved[file.stem] += line["solved"]
            for unit in score_conversation(line["calls"], right[line["task"]], tables[line["task"]]):
                units.append({"run": file.stem, "task": line["task"], "try": line["try"],
                              "solved": line["solved"], **unit})
    moving = [u for u in units if u["moves_money"]]
    return {
        "group": group, "runs": len(conversations), "conversations": sum(conversations.values()),
        "verdict_money_moving": verdict_on_check(moving),
        "money_moving": summarise(moving),
        "recorded_figures": summarise([u for u in units if not u["moves_money"]]),
        "by_rule": {r: summarise([u for u in units if u["rule"] == r]) for r in sorted({u["rule"] for u in units})},
        "by_run": {r: {"conversations": n, "solved": solved[r], **{
            g: sum(u["group"] == g for u in moving if u["run"] == r) for g in ("wrong", "correct")}}
            for r, n in conversations.items()},
        "by_request": {t: {g: sum(u["group"] == g for u in moving if u["task"] == t) for g in ("wrong", "correct")}
                       for t in sorted({u["task"] for u in moving})},
        "exceptions": [u for u in units if (u["group"], u["decision"]) in
                       {("wrong", "allow"), ("correct", "hold")}],
    }


def main() -> None:
    group = sys.argv[1] if len(sys.argv) > 1 else ""
    if group not in ("open", "sealed"):
        sys.exit("say open or sealed")
    out = ROOT / "results" / f"replay_{group}.json"
    if group == "sealed" and out.exists():
        sys.exit("The sealed requests were already scored. That is done once.")
    report = score_group(group, load_sealed_tasks() if group == "sealed" else load_open_tasks())
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for part in ("money_moving", "recorded_figures"):
        print(part, json.dumps(report[part], indent=1))
    print("verdict:", report["verdict_money_moving"], "| exceptions:", len(report["exceptions"]))


if __name__ == "__main__":
    main()
