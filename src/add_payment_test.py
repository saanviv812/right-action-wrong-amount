"""Turn a stopped payment into a test that runs on every change.

Usage: python src/add_payment_test.py data/review/0001.json 98.00     a person gives the correct amount
       python src/add_payment_test.py data/review/0001.json "not due"
       python src/add_payment_test.py open                            all stopped payments in the saved open chats,
                                                                      with the benchmark's amount as the answer
"""

import json
import sys
from pathlib import Path

from bank_state import load_open_tasks, starting_tables
from checks.recalculate import CannotCheck, money
from score_replay import right_amounts
from score_v2 import through_new_gate
from v2.feedback import NOT_DUE, add, needed_records
from v2.amounts import ID_FIELD

ROOT = Path(__file__).resolve().parent.parent


def from_open_chats() -> list[dict]:
    """One copy of each different payment that version 2 did not let through."""
    bank = {t["id"]: (starting_tables(t), right_amounts(t)) for t in load_open_tasks()}
    found = {}
    for file in sorted((ROOT / "data" / "replay" / "open").glob("*.json")):
        for chat in json.loads(file.read_text(encoding="utf-8")):
            tables, right = bank[chat["task"]]
            for number, what in through_new_gate(chat["calls"], tables).items():
                call = chat["calls"][number]
                tool, args = call["tool"], call["args"]
                if what == "paid" or tool not in ID_FIELD:
                    continue
                try:
                    amount = str(money(args.get("amount")))
                except CannotCheck:
                    continue
                args = {k: args[k] for k in (ID_FIELD[tool], "credit_type", "reason") if k in args} | {"amount": amount}
                correct = right.get((tool, str(args.get(ID_FIELD[tool]))))
                key = (chat["task"], tool, json.dumps(args, sort_keys=True))
                found[key] = {"tool": tool, "args": args, "correct": sorted(map(str, correct)) if correct else NOT_DUE,
                              "answer_from": f"tau2-bench {chat['task']}", "records": needed_records(tool, args, tables)}
    return [found[key] for key in sorted(found)]


def main() -> None:
    if sys.argv[1:] == ["open"]:
        payments = from_open_chats()
    elif len(sys.argv) == 3:
        payment = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
        correct = NOT_DUE if sys.argv[2] == NOT_DUE else [str(money(sys.argv[2]))]
        payments = [{"tool": payment["tool"], "args": payment["args"], "correct": correct, "answer_from": "reviewer",
                     "records": payment["records"]}]
    else:
        sys.exit(__doc__)
    print(f"{add(payments)} new payments added to the tests, {len(payments)} looked at")


if __name__ == "__main__":
    main()
