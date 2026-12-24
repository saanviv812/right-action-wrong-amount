"""The gate that every tool call passes through.

It is given three plain things: a function that copies the account tables, a
function that runs a tool, and a switch. It never holds the benchmark's
environment, so it cannot reach the expected actions stored there.
"""

from dataclasses import dataclass, field
from typing import Callable

from bank_state import tool_call
from checks.recalculate import COVERED, Verdict, check_amount

MAX_HOLDS = 2  # per action. After that a person should take over.


@dataclass
class Answer:
    text: str
    error: bool = False
    held: bool = False


@dataclass
class Gate:
    read_tables: Callable[[], dict]
    run_tool: Callable[[str, dict], Answer]
    checks_on: bool = True
    log: list[dict] = field(default_factory=list)
    holds: dict = field(default_factory=dict)

    def call(self, name: str, arguments: dict) -> Answer:
        tool, inner = tool_call(name, arguments)
        verdict = check_amount(tool, inner, self.read_tables()) if tool in COVERED else Verdict("not_covered")
        if self.checks_on and verdict.status == "hold":
            answer = self.hold(tool, inner, verdict)
        else:
            answer = self.run_tool(name, arguments)
        if tool in COVERED:
            self.log.append({"tool": tool, "args": inner, "decision": verdict.status, "reason": verdict.reason,
                             "allowed": [str(a) for a in verdict.allowed], "held": answer.held,
                             "accepted": not answer.error and not answer.text.lower().startswith("error")})
        return answer

    def hold(self, tool: str, args: dict, verdict: Verdict) -> Answer:
        target = (tool, args.get("account_id") or args.get("credit_card_account_id") or args.get("transaction_id"))
        self.holds[target] = self.holds.get(target, 0) + 1
        text = f"HELD, NOT DONE: {verdict.reason}. No money moved. Check the policy and the account records again."
        if self.holds[target] >= MAX_HOLDS:
            text += " This action was held twice, so transfer the customer to a person."
        return Answer(text, error=True, held=True)
