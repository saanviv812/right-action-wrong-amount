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
from typing import Callable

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
            done[number] = "stopped" if text.startswith("STOPPED") else "waiting" if text.startswith("WAITING") else "paid"
    return done


def add_to_chat(money: Counter, chat: tuple, dollars: Decimal, version_1: str, version_2: str) -> None:
    money[("total", chat)] += dollars
    money[("stopped by version 1", chat)] += dollars * (version_1 == "hold")
    money[("held back by version 2", chat)] += dollars * (version_2 != "paid")


def shares_without(money: Counter, left_out: Callable[[tuple], bool]) -> dict:
    """The share each version holds back when some chats are left out."""
    total, first, second = (sum((v for k, v in money.items() if k[0] == name and not left_out(k[1])), Decimal(0))
                            for name in ("total", "stopped by version 1", "held back by version 2"))
    return {"wrong_money": str(total), "version_1": float(first / total), "version_2": float(second / total)}


def score_file(file: Path) -> tuple[Counter, Counter, Counter, Counter, set]:
    by_group, by_check, not_due, money, correct_stopped = Counter(), Counter(), Counter(), Counter(), set()
    for number, line in enumerate(json.loads(file.read_text(encoding="utf-8"))):
        chat = (line["task"], file.stem, number)
        tables, right = requests()[line["task"]]
        done = through_new_gate(line["calls"], tables)
        payments = [unit for unit in score_conversation(line["calls"], right, tables) if unit["moves_money"]]
        by_group["chats with a payment"] += bool(payments)
        for unit in payments:
            args = line["calls"][unit["call"]]["args"]
            before, after = check_amount(unit["tool"], args, tables), check_payment(unit["tool"], args, tables)
            by_check["same" if (before.status, before.allowed) == (after.status, after.allowed)
                     else f"{unit['group']}: {before.status} to {after.status}"] += 1
            by_group[(unit["group"], done[unit["call"]])] += 1
            # A later credit is also not due when the benchmark expects no credit at all to that account or card.
            if unit["group"] == "no matching action" or (
                    unit["group"] == "later credit" and (unit["tool"], unit["place"]) not in right):
                not_due[unit["decision"]] += 1
                money[("version 1", "not due", unit["decision"])] += Decimal(unit["proposed"])
                money[("version 2", "not due", done[unit["call"]])] += Decimal(unit["proposed"])
                add_to_chat(money, chat, Decimal(unit["proposed"]), unit["decision"], done[unit["call"]])
            if unit["group"] == "wrong":
                money[("version 2", "wrong", done[unit["call"]])] += abs(Decimal(unit["gap"]))
                money[("request", "wrong", line["task"])] += abs(Decimal(unit["gap"]))
                add_to_chat(money, chat, abs(Decimal(unit["gap"])), unit["decision"], done[unit["call"]])
            if unit["group"] == "correct" and done[unit["call"]] != "paid":
                correct_stopped.add((line["task"], unit["tool"], unit["place"]))
    return by_group, by_check, not_due, money, correct_stopped


def main() -> None:
    files = sorted((ROOT / "data" / "replay" / "open").glob("*.json"))
    by_group, by_check, not_due, money, correct_stopped = Counter(), Counter(), Counter(), Counter(), set()
    with ProcessPoolExecutor(4) as pool:
        for groups, checks, extra, dollars, places in pool.map(score_file, files):
            by_group += groups
            by_check += checks
            not_due += extra
            money += dollars
            correct_stopped |= places
    size = json.loads((ROOT / "results" / "replay_open.json").read_text(encoding="utf-8"))["money_moving"]["size_of_errors"]
    wrong = Decimal(size["dollars_too_much"]) + Decimal(size["dollars_too_little"])
    stopped = Decimal(size["dollars_wrong_and_held"])
    all_not_due = sum((v for k, v in money.items() if k[:2] == ("version 1", "not due")), Decimal(0))
    not_due_stopped = money[("version 1", "not due", "hold")]
    held_2 = sum((v for k, v in money.items() if k[0] == "version 2" and k[2] != "paid"), Decimal(0))
    largest = max((k for k in money if k[0] == "request"), key=money.get)
    _, chat = max((k for k in money if k[0] == "total"), key=money.get)
    stopped_2 = sum((v for k, v in money.items() if k[0] == "version 2" and k[2] == "stopped"), Decimal(0))
    report = {
        "group": "open", "runs": len(files), "chats_with_a_payment": by_group["chats with a payment"],
        "version_1_share_of_wrong_money": {
            "wrong_amounts": str(wrong), "wrong_amounts_stopped": str(stopped),
            "not_due_payments": sum(not_due.values()), "not_due_payments_stopped": not_due["hold"],
            "not_due": str(all_not_due), "not_due_stopped": str(not_due_stopped),
            "share_of_wrong_amounts": float(stopped / wrong),
            "share_with_payments_not_due": float((stopped + not_due_stopped) / (wrong + all_not_due)),
        },
        "version_2_share_of_wrong_money": {"held_back": str(held_2), "stopped": str(stopped_2),
                                           "waiting": str(held_2 - stopped_2), "share": float(held_2 / (wrong + all_not_due)),
                                           "by_kind": {f"{k[1]}, {k[2]}": str(v) for k, v in money.items() if k[0] == "version 2"}},
        "amount_check_compared_with_version_1": dict(by_check),
        "version_2_gate": {group: {what: by_group[(group, what)] for what in ("stopped", "waiting", "paid")}
                           for group in ("wrong", "correct", "no matching action", "later credit")},
        "different_correct_payments_held_back": len(correct_stopped),
        "largest_request": {"id": largest[2], "wrong_amounts": str(money[largest]),
                            "share_of_wrong_amounts": float(money[largest] / wrong)},
        "without_the_largest_request": shares_without(money, lambda c: c[0] == largest[2]),
        "largest_chat": {"request": chat[0], "run": chat[1], "wrong_money": str(money[("total", chat)])},
        "without_the_largest_chat": shares_without(money, lambda c: c == chat),
        "without_both": shares_without(money, lambda c: c == chat or c[0] == largest[2]),
    }
    (ROOT / "results" / "version_2_open.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    first, second = report["version_1_share_of_wrong_money"], report["version_2_share_of_wrong_money"]
    everything = wrong + all_not_due
    site = {"wrong_money": str(everything), "sent_version_1": str(everything - stopped - not_due_stopped),
            "sent_version_2": str(everything - held_2), "share_version_1": first["share_with_payments_not_due"],
            "share_version_2": second["share"], "not_due_payments": first["not_due_payments"],
            "not_due_payments_stopped": first["not_due_payments_stopped"], "not_due_dollars": first["not_due"],
            "chats_with_a_payment": report["chats_with_a_payment"],
            "dollars_stopped": str(stopped_2), "dollars_waiting": str(held_2 - stopped_2),
            "stopped": sum(n for k, n in by_group.items() if k[1] == "stopped"),
            "waiting": sum(n for k, n in by_group.items() if k[1] == "waiting"),
            "payment_tests": len(json.loads((ROOT / "tests" / "saved_payments.json").read_text(encoding="utf-8"))["payments"]),
            "correct_waiting": by_group[("correct", "waiting")], "correct_stopped": by_group[("correct", "stopped")],
            "largest_request": report["largest_request"]["share_of_wrong_amounts"],
            "others_version_1": report["without_the_largest_request"]["version_1"],
            "others_version_2": report["without_the_largest_request"]["version_2"],
            "largest_chat": report["largest_chat"]["wrong_money"],
            "without_chat_version_1": report["without_the_largest_chat"]["version_1"],
            "without_chat_version_2": report["without_the_largest_chat"]["version_2"],
            "without_both_version_1": report["without_both"]["version_1"],
            "without_both_version_2": report["without_both"]["version_2"]}
    (ROOT / "site" / "src" / "share.json").write_text(json.dumps(site) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
