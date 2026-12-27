"""Version 2 of the gate. The saved results come from version 1, in agent/gate.py.

Two things are different for payments that change a balance:
1. A payment that has no rule waits for a person. In version 1 it went through.
2. Stops are remembered for the customer. In version 1 they were remembered for
   one account, so a stopped amount could be paid to another account.
Figures that are only written in a record are handled as in version 1.
"""

from dataclasses import dataclass, field

from agent.gate import Answer, Gate, Memory, target_of
from bank_state import tool_call
from checks.recalculate import MOVES_MONEY, Verdict
from v2.amounts import check_payment

MAX_STOPS = 2  # per customer. After that only a person can pay this customer.


def customer_of(args: dict, tables: dict) -> str:
    """The owner in the bank's records. The user_id sent by the agent is not trusted."""
    for table, name in (("accounts", "account_id"), ("credit_card_accounts", "credit_card_account_id")):
        row = tables.get(table, {}).get(str(args.get(name)))
        if row:
            return row["user_id"]
    return "not in the records"


@dataclass
class CustomerGate(Gate):
    stopped: dict[str, list[str]] = field(default_factory=dict)  # customer: amounts that were stopped
    waiting: list[dict] = field(default_factory=list)            # payments that need a person

    def call(self, name: str, arguments: dict) -> Answer:
        tool, args = tool_call(name, arguments)
        if tool not in MOVES_MONEY:
            return super().call(name, arguments)
        tables = self.read_tables()
        customer = customer_of(args, tables)
        verdict = self.with_history(tool, args, customer, check_payment(tool, args, tables))
        if self.checks_on and verdict.status == "hold":
            answer = self.stop(args, customer, verdict)
        elif self.checks_on and verdict.status == "not_covered":
            answer = self.wait(name, arguments, customer, verdict)
        else:
            answer = self.pay(name, arguments, checked=verdict.status == "allow")
        accepted = not answer.error and not answer.text.lower().startswith("error")
        self.log.append({"tool": tool, "args": args, "decision": verdict.status, "reason": verdict.reason,
                         "allowed": [str(a) for a in verdict.allowed], "held": answer.held, "accepted": accepted})
        return answer

    def with_history(self, tool: str, args: dict, customer: str, verdict: Verdict) -> Verdict:
        if len(self.stopped.get(customer, [])) >= MAX_STOPS:
            return Verdict("hold", verdict.rule, "two payments to this customer were stopped, so only a person can pay now",
                           verdict.proposed, verdict.allowed)
        if verdict.status == "allow" and self.memory.get(target_of(tool, args), Memory()).paid_checked:
            return Verdict("hold", verdict.rule, "this account already received this credit in this chat",
                           verdict.proposed, verdict.allowed)
        return verdict

    def stop(self, args: dict, customer: str, verdict: Verdict) -> Answer:
        stops = self.stopped.setdefault(customer, [])
        stops.append(str(args.get("amount")))
        text = f"HELD, NOT DONE: {verdict.reason}. No money moved. Check the policy and the account records again."
        if len(stops) >= MAX_STOPS:
            text += " This customer is now locked, so transfer them to a person."
        return Answer(text, error=True, held=True)

    def wait(self, name: str, arguments: dict, customer: str, verdict: Verdict) -> Answer:
        payment = {"name": name, "arguments": arguments, "customer": customer, "reason": verdict.reason,
                   "stopped_before": list(self.stopped.get(customer, []))}
        if not any((p["name"], p["arguments"]) == (name, arguments) for p in self.waiting):
            self.waiting.append(payment)
        return Answer(f"WAITING, NOT DONE: {verdict.reason}. No money moved. A person has to approve this payment.",
                      error=True, held=True)

    def pay(self, name: str, arguments: dict, checked: bool) -> Answer:
        answer = self.run_tool(name, arguments)
        if checked and not answer.error and not answer.text.lower().startswith("error"):
            self.memory.setdefault(target_of(*tool_call(name, arguments)), Memory()).paid_checked = True
        return answer

    def approve(self, number: int, person: str) -> Answer:
        """For the bank's staff. It is not one of the tools that the agent can call."""
        payment = self.waiting.pop(number)
        answer = self.pay(payment["name"], payment["arguments"], checked=False)
        self.log.append({**payment, "decision": "approved", "person": person, "accepted": not answer.error})
        return answer
