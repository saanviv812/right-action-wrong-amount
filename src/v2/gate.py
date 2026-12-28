"""Version 2 of the gate. The saved results come from version 1, in agent/gate.py.

Three things are different for payments that change a balance:
1. A payment that has no rule waits for a person. In version 1 it went through.
2. Stops are remembered for the customer. In version 1 they were remembered for
   one account, so a stopped amount could be paid to another account.
3. After two stops, every later payment to that customer waits for a person.
Figures that are only written in a record are handled as in version 1.
Every payment that is stopped or waits can be saved for review (see feedback.py).
"""

from dataclasses import dataclass, field
from typing import Callable

from agent.gate import Answer, Gate
from bank_state import tool_call
from checks.recalculate import MOVES_MONEY, Verdict
from payment_check import Stops, exact
from v2.amounts import ID_FIELD, check_payment


def customer_of(tool: str, args: dict, tables: dict) -> str:
    """The owner in the bank's records. The user_id sent by the agent is not trusted."""
    table = "credit_card_accounts" if ID_FIELD[tool] == "credit_card_account_id" else "accounts"
    row = tables.get(table, {}).get(str(args.get(ID_FIELD[tool])))
    return row["user_id"] if row else "not in the records"


def was_done(answer: Answer) -> bool:
    return not answer.error and not answer.text.lower().startswith("error")


@dataclass
class CustomerGate(Gate):
    save_for_review: Callable[..., None] = lambda *_: None
    stops: Stops = field(default_factory=Stops)        # stops for each customer, and accounts already paid
    waiting: list[dict] = field(default_factory=list)  # payments that need a person
    approved: set[str] = field(default_factory=set)    # accounts that got a payment a person approved

    def call(self, name: str, arguments: dict) -> Answer:
        tool, args = tool_call(name, arguments)
        if tool not in MOVES_MONEY:
            return super().call(name, arguments)
        tables = self.read_tables()
        customer = customer_of(tool, args, tables)
        verdict = check_payment(tool, args, tables)
        place = str(args.get(ID_FIELD[tool]))
        if verdict.status == "allow" and place in self.stops.paid:
            verdict = Verdict("hold", verdict.rule, "this account already received this credit in this chat",
                              verdict.proposed, verdict.allowed)
        locked = self.stops.locked(customer)
        if self.checks_on and (locked or verdict.status == "not_covered"):
            answer = self.wait(name, arguments, customer, verdict, locked)
        elif self.checks_on and verdict.status == "hold":
            answer = self.stop(args, customer, verdict)
        else:
            answer = self.run_tool(name, arguments)
            if verdict.status == "allow" and was_done(answer):
                self.stops.paid.add(place)
        if answer.held:
            self.save_for_review(tool, args, tables, verdict)
        self.log.append({"tool": tool, "args": args, "decision": verdict.status, "reason": verdict.reason,
                         "allowed": [str(a) for a in verdict.allowed], "held": answer.held, "accepted": was_done(answer)})
        return answer

    def stop(self, args: dict, customer: str, verdict: Verdict) -> Answer:
        """The reason goes back to the agent, so it can correct the amount."""
        self.stops.of(customer).append(str(args.get("amount")))
        text = f"STOPPED, NOT DONE: {verdict.reason}. No money moved. Check the policy and the account records again."
        if self.stops.locked(customer):
            text += " From now on a person has to approve every payment to this customer."
        return Answer(text, error=True, held=True)

    def wait(self, name: str, arguments: dict, customer: str, verdict: Verdict, locked: bool) -> Answer:
        reason = "two payments to this customer were stopped" if locked else verdict.reason
        payment = {"number": len(self.log) + 1, "name": name, "arguments": arguments, "customer": customer, "reason": reason,
                   "check": verdict.reason, "allowed": [str(a) for a in verdict.allowed],
                   "stopped_before": list(self.stops.of(customer))}
        if not any((p["name"], p["arguments"]) == (name, arguments) for p in self.waiting):
            self.waiting.append(payment)
        return Answer(f"WAITING, NOT DONE: {reason}. No money moved. A person has to approve this payment.",
                      error=True, held=True)

    def find(self, number: int) -> dict:
        return next(p for p in self.waiting if p["number"] == number)

    def reject(self, number: int, person: str) -> None:
        payment = self.find(number)
        self.waiting.remove(payment)
        self.log.append({**payment, "decision": "rejected", "person": person, "accepted": False})

    def approve(self, number: int, person: str, again: bool = False) -> Answer:
        """For the bank's staff. It is not one of the tools that the agent can call.

        The payment leaves the list only when the bank has accepted it. If the account already
        got a payment in this chat, or an earlier try broke in the middle, again=True is needed.
        """
        payment = self.find(number)
        tool, args = tool_call(payment["name"], payment["arguments"])
        place, amount = str(args.get(ID_FIELD[tool])), exact(args.get("amount"))
        if amount is None or amount <= 0:
            raise ValueError(f"{args.get('amount')!r} is not an amount that can be paid")
        if not again and place in self.stops.paid | self.approved:
            raise ValueError("this account may already have received a payment in this chat")
        try:
            answer = self.run_tool(payment["name"], payment["arguments"])
        except Exception as fault:
            self.approved.add(place)  # the money may have left
            self.log.append({**payment, "decision": "approved", "person": person, "accepted": False,
                             "fault": type(fault).__name__})
            raise
        self.log.append({**payment, "decision": "approved", "person": person, "accepted": was_done(answer)})
        if was_done(answer):
            self.waiting.remove(payment)
            self.approved.add(place)
        return answer
