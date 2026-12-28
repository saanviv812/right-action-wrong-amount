"""The feedback loop after a chat: a payment that was stopped becomes a test.

1. The gate saves every payment that it stopped or sent to a person, with the
   records the check needs. This is Review below.
2. A person gives the correct amount.
3. The payment and the answer are added to tests/saved_payments.json, and the
   tests run all of them again on every change.
"""

import json
from decimal import Decimal
from pathlib import Path

from checks.recalculate import Verdict
from v2.amounts import check_payment, rows_of_customer

ROOT = Path(__file__).resolve().parents[2]
SAVED = ROOT / "tests" / "saved_payments.json"
NOT_DUE = "not due"


def needed_records(tool: str, args: dict, tables: dict) -> dict:
    """Only the rows the rules read for this customer. Names and contact details are left out."""
    rows = rows_of_customer(tool, args, tables)
    keep = {"accounts": ("account_id", "user_id", "class", "level", "status", "current_holdings"),
            "credit_card_accounts": ("account_id", "user_id", "card_type", "account_status", "status"),
            "bank_account_transaction_history": ("account_id", "type", "amount", "date", "description", "status")}
    return {name: {key: {f: r[f] for f in fields if f in r} for key, r in rows[name].items()}
            for name, fields in keep.items()}


class Review:
    """Writes one file for each payment that was stopped or waits for a person."""

    def __init__(self, folder: Path):
        self.folder = folder

    def __call__(self, tool: str, args: dict, tables: dict, verdict: Verdict) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        number = len(list(self.folder.glob("*.json"))) + 1
        payment = {"tool": tool, "args": args, "reason": verdict.reason, "records": needed_records(tool, args, tables)}
        (self.folder / f"{number:04}.json").write_text(json.dumps(payment, indent=1), encoding="utf-8")


def saved_payments() -> list[dict]:
    if not SAVED.exists():
        return []
    saved = json.loads(SAVED.read_text(encoding="utf-8"))
    return [{**p, "records": saved["records"][p["records"]]} for p in saved["payments"]]


def add(payments: list[dict]) -> int:
    """Adds the payments that are not saved yet, and returns how many were new."""
    saved = saved_payments()
    known = {(p["tool"], json.dumps(p["args"], sort_keys=True)) for p in saved}
    new = []
    for payment in payments:
        key = (payment["tool"], json.dumps(payment["args"], sort_keys=True))
        if key not in known:
            known.add(key)
            new.append(payment)
    # Many payments share the same bank records, so each set of records is written once.
    records: list[dict] = []
    lines = []
    for payment in saved + new:
        if payment["records"] not in records:
            records.append(payment["records"])
        lines.append(json.dumps({**payment, "records": records.index(payment["records"])}))
    SAVED.write_text('{"records": [\n' + ",\n".join(map(json.dumps, records)) + '\n],\n"payments": [\n'
                     + ",\n".join(lines) + "\n]}\n", encoding="utf-8")
    return len(new)


def would_be_paid(payment: dict) -> bool:
    return check_payment(payment["tool"], payment["args"], payment["records"]).status == "allow"


def should_be_paid(payment: dict) -> bool:
    correct = payment["correct"]
    return correct != NOT_DUE and Decimal(str(payment["args"]["amount"])) in [Decimal(c) for c in correct]
