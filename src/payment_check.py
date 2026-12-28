"""Check the payments of any AI agent with your own rules. Uses only the Python standard library.

You write one function for each kind of payment. It reads your own records and
returns the correct amount, or None if there is no fixed amount.

    check = PaymentCheck(rules={"refund": refund_due}, send=send_money,
                         customer=owner_of_order, pays_to="order_id")
    answer = check.pay("refund", {"order_id": "A17", "amount": "900"})

answer.status is "paid", "stopped" or "waiting". Give answer.reason back to the
agent, so it can correct the amount. A full example is in examples/shop_refund.py.

What it remembers is kept in memory, so use one PaymentCheck for each chat, or
one for each server process.
"""

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from threading import Lock
from typing import Callable

MAX_STOPS = 2  # per customer. After that a person has to approve every payment to them.
UNKNOWN = "not in the records"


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
    try:
        amount = Decimal(str(value).replace(",", "").strip())
    except InvalidOperation:
        return None
    return amount if amount.is_finite() else None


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
        self.pays_to = pays_to    # the field that says what is paid, such as order_id. It gets one payment
        self.stops = Stops()
        self.waiting: list[dict] = []
        self.log: list[dict] = []
        self.lock = Lock()

    def pay(self, kind: str, details: dict) -> Answer:
        with self.lock:
            try:
                customer = self.customer(details)
            except LookupError:
                customer = UNKNOWN
            answer = self.decide(kind, details, customer)
            entry = {"kind": kind, "details": dict(details), "customer": customer, "status": answer.status,
                     "reason": answer.reason, "allowed": answer.allowed}
            self.log.append(entry)
            if answer.status == "stopped":
                self.stops.of(customer).append(str(details.get("amount")))
            elif answer.status == "waiting":
                if not any((w["kind"], w["details"]) == (kind, details) for w in self.waiting):
                    self.waiting.append(entry)
            else:
                self.send_once(kind, details)
            return answer

    def decide(self, kind: str, details: dict, customer: str) -> Answer:
        if self.stops.locked(customer):
            return Answer("waiting", "Two payments to this customer were stopped. A person has to approve this one.")
        amount = exact(details.get("amount"))
        if amount is None or amount <= 0:
            return Answer("stopped", f"{details.get('amount')!r} is not an amount that can be paid.")
        if customer == UNKNOWN:
            return Answer("stopped", f"{details.get(self.pays_to)!r} is not in the records.")
        if str(details.get(self.pays_to)) in self.stops.paid:
            return Answer("stopped", "A payment was already sent for this.")
        result = self.rules[kind](dict(details)) if kind in self.rules else None
        if result is None:
            return Answer("waiting", "There is no fixed amount for this payment. A person has to approve it.")
        allowed = as_list(result)
        if amount not in allowed:
            return Answer("stopped", f"The rule gives {' or '.join(map(str, allowed))}, not {amount}. No money was sent.", allowed)
        return Answer("paid", "The amount matches the rule.", allowed)

    def send_once(self, kind: str, details: dict) -> None:
        """Marked as paid first. If sending breaks in the middle, a second try cannot pay twice."""
        self.stops.paid.add(str(details.get(self.pays_to)))
        self.send(kind, {**details, "amount": exact(details["amount"])})

    def approve(self, number: int, person: str) -> None:
        """For your staff. Never give this to the agent as a tool."""
        with self.lock:
            payment = self.waiting[number]
            if exact(payment["details"].get("amount")) is None:
                raise ValueError(f"{payment['details'].get('amount')!r} is not an amount")
            self.send_once(payment["kind"], payment["details"])
            self.waiting.pop(number)
            self.log.append({**payment, "status": "paid", "reason": f"approved by {person}"})
