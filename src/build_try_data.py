"""Files for "Try it yourself" on the page, where the check runs in the visitor's browser.

Usage: python src/build_try_data.py
Writes site/src/rules.json (the bank's rates, copied from checks/policy_tables.py) and
site/tests/answers.json (payments answered by the Python check). The browser version has to give the same answers.
"""

import json
import random
from decimal import Decimal
from pathlib import Path

from agent.gate import Answer
from checks import policy_tables as P
from v2.gate import CustomerGate

SITE = Path(__file__).resolve().parent.parent / "site"
SAVINGS, CARD = "apply_savings_account_credit_6831", "apply_statement_credit_8472"
CARDS = sorted({name for bonuses in P.CARD_BONUS.values() for name in bonuses})


def rules() -> dict:
    return {
        "base": {name: [str(low), str(threshold), str(high)] for name, (low, threshold, high, _) in P.BASE_APY.items()},
        "checking": {name: {level: str(b) for level, b in boosts.items()} for name, boosts in P.CHECKING_BOOST.items()},
        "card": {name: {level: str(b) for level, b in bonuses.items()} for name, bonuses in P.CARD_BONUS.items()},
        "unclear": {name: str(bonus) for name, (bonus, _) in P.RELATIONSHIP_BONUS.items()},
        "cards": CARDS,
        "keepCard": {name: str(P.RETENTION_CREDIT[P.CARD_TIER[name]]) for name in CARDS},
        "goodwillLimit": str(P.GOODWILL_LIMIT),
    }


def bank(customer: dict) -> dict:
    """The visitor's customer, written as the bank's tables."""
    accounts = {"s": {"user_id": "u", "account_id": "s", "class": "saving", "status": "OPEN",
                      "level": customer["savings"], "current_holdings": customer["balance"]}}
    if customer["checking"]:
        accounts["c"] = {"user_id": "u", "account_id": "c", "class": "checking", "status": "OPEN",
                         "level": customer["checking"], "current_holdings": "1"}
    cards = {"k": {"user_id": "u", "account_id": "k", "card_type": customer["card"]}} if customer["card"] else {}
    posted = {"t": {"transaction_id": "t", "account_id": "s", "status": "posted", "date": "10/31/2025",
                    "type": "interest_credit", "amount": customer["paid"], "description": "interest"}}
    return {"accounts": accounts, "credit_card_accounts": cards, "bank_account_transaction_history": posted}


def as_call(kind: str, amount: str) -> tuple[str, dict]:
    if kind == "card":
        return CARD, {"credit_card_account_id": "k", "amount": amount, "reason": "retention_offer"}
    return SAVINGS, {"account_id": "s", "amount": amount,
                     "credit_type": "interest_correction" if kind == "interest" else "goodwill_credit"}


def answers(customer: dict, payments: list[tuple[str, str]]) -> list[dict]:
    """What version 2 does with each payment, one after the other in one chat."""
    gate = CustomerGate(lambda: bank(customer), lambda name, arguments: Answer("done"))
    found = []
    for kind, amount in payments:
        answer = gate.call(*as_call(kind, amount))
        result = "paid" if not answer.held else "waiting" if answer.text.startswith("WAITING") else "stopped"
        found.append({"kind": kind, "amount": amount, "result": result, "allowed": [f"{Decimal(a):.2f}" for a in gate.log[-1]["allowed"]]})
    return found


def examples(count: int = 400) -> list[dict]:
    pick = random.Random(7)
    made = []
    for _ in range(count):
        customer = {
            "savings": pick.choice(list(P.BASE_APY)),
            "balance": pick.choice(["96000", "9999.99", "10000", "15000", "0", f"{pick.randrange(10**8) / 100:.2f}"]),
            "checking": pick.choice([None, *P.CHECKING_BOOST]),
            "card": pick.choice([None, *CARDS]),
            "paid": f"{pick.randrange(60000) / 100:.2f}",
        }
        # The first answer shows the correct amount, so some payments can use it.
        due = answers(customer, [("interest", "1")])[0]["allowed"]
        payments = []
        for _ in range(4):
            kind = pick.choice(["interest", "interest", "card", "goodwill"]) if customer["card"] else \
                pick.choice(["interest", "interest", "goodwill"])
            choices = ["5", "20.00", "50", "25", "25.01", "0", "-5", "12.345", "$1,200.50", "abc",
                       f"{pick.randrange(1, 90000) / 100:.2f}"]
            payments.append((kind, pick.choice(due if kind == "interest" and pick.random() < 0.5 else choices)))
        made.append({"customer": customer, "payments": answers(customer, payments)})
    return made


def main() -> None:
    (SITE / "src" / "rules.json").write_text(json.dumps(rules(), indent=1) + "\n", encoding="utf-8")
    (SITE / "tests").mkdir(exist_ok=True)
    made = examples()
    (SITE / "tests" / "answers.json").write_text(json.dumps(made, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(made), "customers,", sum(len(e["payments"]) for e in made), "payments")


if __name__ == "__main__":
    main()
