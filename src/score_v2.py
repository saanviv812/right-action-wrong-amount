"""Run version 2 on the saved open chats and compare it with version 1.

Usage: python src/score_v2.py
Writes results/version_2_open.json, and site/src/share.json for the page. The files of version 1 are only read.
The 20 locked requests are not used, because that test is run once.
"""

import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from agent.gate import Answer
from bank_state import load_open_tasks, starting_tables
from checks.recalculate import COVERED, MOVES_MONEY, check_amount
from score_replay import right_amounts, score_conversation
from v2.amounts import check_payment
from v2.gate import CustomerGate

ROOT = Path(__file__).resolve().parent.parent


@lru_cache
def requests() -> dict:
    return {t["id"]: (starting_tables(t), right_amounts(t)) for t in load_open_tasks()}


def through_new_gate(calls: list[dict], tables: dict) -> dict[int, str]:
    """What version 2 does with each call of one saved chat: paid, stopped or waiting."""
    done, answer = {}, {}
    gate = CustomerGate(lambda: tables, lambda *_: answer["now"])
    for number, call in enumerate(calls):
        if call["tool"] in COVERED:
            answer["now"] = Answer("done") if call["accepted"] else Answer("Error", error=True)
            text = gate.call(call["tool"], call["args"]).text
            done[number] = "stopped" if text.startswith("HELD") else "waiting" if text.startswith("WAITING") else "paid"
    return done


def score_file(file: Path) -> tuple[Counter, Counter, dict, set]:
    by_group, by_check, dollars, correct_stopped = Counter(), Counter(), Counter(), set()
    for line in json.loads(file.read_text(encoding="utf-8")):
        tables, right = requests()[line["task"]]
        done = through_new_gate(line["calls"], tables)
        for unit in score_conversation(line["calls"], right, tables):
            if not unit["moves_money"]:
                continue
            args = line["calls"][unit["call"]]["args"]
            before, after = check_amount(unit["tool"], args, tables), check_payment(unit["tool"], args, tables)
            by_check["same" if (before.status, before.allowed) == (after.status, after.allowed)
                     else f"{unit['group']}: {before.status} to {after.status}"] += 1
            by_group[(unit["group"], done[unit["call"]])] += 1
            if (unit["group"], done[unit["call"]]) == ("correct", "stopped"):
                correct_stopped.add((line["task"], unit["tool"], unit["place"]))
            if unit["group"] == "no matching action":
                dollars[unit["decision"]] += Decimal(unit["proposed"])
    return by_group, by_check, dollars, correct_stopped


def main() -> None:
    files = sorted((ROOT / "data" / "replay" / "open").glob("*.json"))
    by_group, by_check, not_due, correct_stopped = Counter(), Counter(), Counter(), set()
    with ProcessPoolExecutor(4) as pool:
        for groups, checks, dollars, places in pool.map(score_file, files):
            by_group += groups
            by_check += checks
            not_due += dollars
            correct_stopped |= places
    size = json.loads((ROOT / "results" / "replay_open.json").read_text(encoding="utf-8"))["money_moving"]["size_of_errors"]
    wrong = Decimal(size["dollars_too_much"]) + Decimal(size["dollars_too_little"])
    stopped = Decimal(size["dollars_wrong_and_held"])
    all_not_due = sum(not_due.values(), Decimal(0))
    report = {
        "group": "open", "runs": len(files),
        "version_1_share_of_wrong_money": {
            "wrong_amounts": str(wrong), "wrong_amounts_stopped": str(stopped),
            "not_due": str(all_not_due), "not_due_stopped": str(not_due["hold"]),
            "share_of_wrong_amounts": float(stopped / wrong),
            "share_with_payments_not_due": float((stopped + not_due["hold"]) / (wrong + all_not_due)),
        },
        "amount_check_compared_with_version_1": dict(by_check),
        "version_2_gate": {group: {what: by_group[(group, what)] for what in ("stopped", "waiting", "paid")}
                           for group in ("wrong", "correct", "no matching action", "later credit")},
        "different_correct_payments_stopped": len(correct_stopped),
    }
    (ROOT / "results" / "version_2_open.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    share = report["version_1_share_of_wrong_money"]["share_with_payments_not_due"]
    (ROOT / "site" / "src" / "share.json").write_text(json.dumps({"with_payments_not_due": share}) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
