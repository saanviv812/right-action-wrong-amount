"""The gate that every tool call passes through.

It is given three plain things: a function that copies the account tables, a
function that runs a tool, and a switch. It never holds the benchmark's
environment, so it cannot reach the expected actions stored there.

A hold is remembered for the account or card, not for the label on the credit.
So a held interest correction cannot be paid again as a "goodwill" credit.
"""

from dataclasses import dataclass, field
from typing import Callable

from bank_state import tool_call
from checks.recalculate import COVERED, MOVES_MONEY, CannotCheck, Verdict, check_amount, money

MAX_HOLDS = 2  # per account, card or payment. After that only a person can act on it.


@dataclass
class Answer:
    text: str
    error: bool = False
    held: bool = False


@dataclass
class Hold:
    times: int = 0
    allowed: list = field(default_factory=list)


def target_of(tool: str, args: dict) -> str:
    """All credits to one account share a target. A recorded figure has its own."""
    place = args.get("account_id") or args.get("credit_card_account_id") or args.get("transaction_id")
    return f"credit to {place}" if tool in MOVES_MONEY else f"{tool} for {place}"


@dataclass
class Gate:
    read_tables: Callable[[], dict]
    run_tool: Callable[[str, dict], Answer]
    checks_on: bool = True
    log: list[dict] = field(default_factory=list)
    holds: dict[str, Hold] = field(default_factory=dict)

    def call(self, name: str, arguments: dict) -> Answer:
        tool, inner = tool_call(name, arguments)
        if tool not in COVERED:
            return self.run_tool(name, arguments)
        verdict = self.with_memory(tool, inner, check_amount(tool, inner, self.read_tables()))
        if self.checks_on and verdict.status == "hold":
            answer = self.hold(tool, inner, verdict)
        else:
            answer = self.run_tool(name, arguments)
        self.log.append({"tool": tool, "args": inner, "decision": verdict.status, "reason": verdict.reason,
                         "allowed": [str(a) for a in verdict.allowed], "held": answer.held,
                         "accepted": not answer.error and not answer.text.lower().startswith("error")})
        return answer

    def with_memory(self, tool: str, args: dict, verdict: Verdict) -> Verdict:
        """Earlier holds on the same account can turn a pass into a hold."""
        past = self.holds.get(target_of(tool, args))
        if past is None:
            return verdict
        if past.times >= MAX_HOLDS:
            return Verdict("hold", verdict.rule, "this was held twice already, so only a person can do it now",
                           verdict.proposed, past.allowed)
        if verdict.status == "not_covered":
            try:
                agrees = money(args.get(COVERED[tool][0])) in past.allowed
            except CannotCheck:
                agrees = False
            if not agrees:
                return Verdict("hold", verdict.rule, "a credit to this account was held, and a new label does not change "
                               "the amount that is due", verdict.proposed, past.allowed)
        return verdict

    def hold(self, tool: str, args: dict, verdict: Verdict) -> Answer:
        past = self.holds.setdefault(target_of(tool, args), Hold())
        past.times += 1
        past.allowed = verdict.allowed or past.allowed
        text = f"HELD, NOT DONE: {verdict.reason}. No money moved. Check the policy and the account records again."
        if past.times >= MAX_HOLDS:
            text += " This is now locked, so transfer the customer to a person."
        return Answer(text, error=True, held=True)
