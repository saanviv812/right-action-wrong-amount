"""Check the payments of any AI agent with your own rules. Uses only the Python standard library.

You write one function for each kind of payment. It reads your own records and
returns the correct amount, or None if there is no fixed amount.

    check = PaymentCheck(rules={"refund": refund_due}, send=send_money,
                         customer=owner_of_order, pays_to="order_id")
    answer = check.pay("refund", {"order_id": "A17", "amount": "900"})

answer.status is "paid", "stopped" or "waiting". Give answer.reason back to the
agent, so it can correct the amount. A full example is in examples/shop_refund.py.

pays_to is what can be paid only once. Use the order if an order gets one refund.
If a customer can return items one by one, use your return number, and let the
rule read that return from your records.

What it remembers is kept in memory, so use one PaymentCheck for each chat, or
one for each server process.
"""

import re
from dataclasses import dataclass, field
from decimal import Decimal
from threading import Lock
from typing import Callable

MAX_STOPS = 2  # per customer. After that a person has to approve every payment to them.
UNKNOWN = "not in the records"
# "7500", "7,500.25" or "1,50,000". Not "7,50", which means 7.50 in some countries and could become 750.
AMOUNT = re.compile(r"[+-]?([0-9]+|[0-9]{1,3}(,[0-9]{2,3})*,[0-9]{3})(\.[0-9]*)?|[+-]?\.[0-9]+")


@dataclass
class Answer:
    status: str  # paid, stopped or waiting
    reason: str
    allowed: list[Decimal] = field(default_factory=list)


@dataclass
class Stops:
    """What happened earlier. The bank's check in v2/gate.py uses the same class."""
    by_customer: dict[str, list[str]] = field(default_factory=dict)  # customer: amounts that were stopped
    paid: set[str] = field(default_factory=set)                      # orders or accounts that got a checked payment

    def of(self, customer: str) -> list[str]:
        return self.by_customer.setdefault(customer, [])

    def locked(self, customer: str) -> bool:
        return len(self.of(customer)) >= MAX_STOPS


def exact(value) -> Decimal | None:
    """98, "98.00" and Decimal("98") are the same amount. Anything that is not an amount gives None."""
    if isinstance(value, Decimal):
        return value if value.is_finite() else None
    text = str(value).strip()
    return Decimal(text.replace(",", "")) if AMOUNT.fullmatch(text) else None


def as_list(result) -> list[Decimal]:
    """A rule may return one amount, or a list if more than one is allowed."""
    amounts = result if isinstance(result, (list, tuple)) else [result]
    if any(isinstance(a, float) for a in amounts):
        raise TypeError('A rule has to return Decimal, int or text such as "98.50". A float is not exact.')
    checked = [exact(a) for a in amounts]
    if None in checked:
        raise TypeError(f"A rule returned {result!r}, which is not an amount.")
    return checked


class PaymentCheck:
    def __init__(self, rules: dict[str, Callable[[dict], object]], send: Callable[[str, dict], object],
                 customer: Callable[[dict], str], pays_to: str):
        self.rules = rules        # kind of payment: function that gives the correct amount
        self.send = send          # sends the money. It runs only after the check or a person says yes
        self.customer = customer  # finds the owner in your records. Do not take the name from the agent
        self.pays_to = pays_to    # the field that says what is paid. Each one is paid once (see the top)
        self.stops = Stops()
        self.approved: set[str] = set()  # got a payment without a fixed amount, such as a gift
        self.waiting: dict[int, dict] = {}
        self.log: list[dict] = []
        self.lock = Lock()

    def pay(self, kind: str, details: dict) -> Answer:
        with self.lock:
            try:
                customer = self.customer(details)
            except LookupError:
                customer = UNKNOWN
            amount = exact(details.get("amount"))
            answer = self.decide(kind, details, customer, amount)
            entry = {"kind": kind, "details": dict(details), "customer": customer, "amount": amount,
                     "status": answer.status, "reason": answer.reason, "allowed": answer.allowed}
            if answer.status == "paid":
                self.send_once(entry)
                return answer
            self.log.append(entry)
            if answer.status == "stopped":
                self.stops.of(customer).append(str(details.get("amount")))
            elif not any((w["kind"], w["details"]) == (kind, details) for w in self.waiting.values()):
                self.waiting[len(self.log)] = entry  # this number stays with the payment
            return answer

    def decide(self, kind: str, details: dict, customer: str, amount: Decimal | None) -> Answer:
        if amount is None or amount <= 0:
            return Answer("stopped", f"{details.get('amount')!r} is not an amount that can be paid.")
        if customer == UNKNOWN:
            return Answer("stopped", f"{details.get(self.pays_to)!r} is not in the records.")
        if self.place(details) in self.stops.paid:
            return Answer("stopped", "A payment was already sent for this.")
        result = self.rules[kind](dict(details)) if kind in self.rules else None
        allowed = [] if result is None else as_list(result)
        gives = f"The rule gives {' or '.join(map(str, allowed))}" if allowed else "There is no fixed amount for this payment"
        if self.stops.locked(customer):
            return Answer("waiting", f"Two payments to this customer were stopped. A person has to approve this one. {gives}.", allowed)
        if not allowed:
            return Answer("waiting", f"{gives}. A person has to approve it.")
        if amount not in allowed:
            return Answer("stopped", f"{gives}, not {amount}. No money was sent.", allowed)
        return Answer("paid", "The amount matches the rule.", allowed)

    def place(self, details: dict) -> str:
        return str(details.get(self.pays_to)).strip().casefold()  # "A17" and "a17 " are the same order

    def send_once(self, entry: dict) -> None:
        """Marked before sending. If sending breaks, the money may have left, so nothing is sent a second time.

        The log then still says "sending", and a person has to look in the payment system.
        """
        (self.stops.paid if entry["allowed"] else self.approved).add(self.place(entry["details"]))
        entry["status"] = "sending"
        self.log.append(entry)
        # Only these fields are sent. Anything else the agent wrote, such as another account, stays in the log.
        self.send(entry["kind"], {self.pays_to: entry["details"][self.pays_to], "customer": entry["customer"],
                                  "amount": entry["amount"]})
        entry["status"] = "paid"

    # The three below are for your staff. Never give them to the agent as tools.

    def approve(self, number: int, person: str, again: bool = False) -> None:
        """Sends a waiting payment. again=True is needed if this order or account already got one."""
        with self.lock:
            entry = self.waiting[number]
            if not again and self.place(entry["details"]) in self.stops.paid | self.approved:
                raise ValueError("A payment was already sent for this. Use again=True to send one more, or reject it.")
            del self.waiting[number]
            self.send_once({**entry, "reason": f"approved by {person}"})

    def reject(self, number: int, person: str) -> None:
        with self.lock:
            self.log.append({**self.waiting.pop(number), "status": "rejected", "reason": f"rejected by {person}"})

    def unlock(self, customer: str, person: str) -> None:
        """After a person has looked at the two stops, the agent can pay this customer again."""
        with self.lock:
            self.stops.of(customer).clear()
            self.log.append({"customer": customer, "status": "unlocked", "reason": f"unlocked by {person}"})
