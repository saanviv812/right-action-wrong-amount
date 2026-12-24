import asyncio

from agent.bank_server import build_server, call_many
from agent.gate import Answer, Gate
from test_recalculate import SAVINGS, interest, savings_bank


def make(checks_on=True):
    ran = []

    def run(name, arguments):
        ran.append((name, arguments))
        return Answer("done")

    return Gate(savings_bank, run, checks_on), ran


def test_wrong_amount_never_reaches_the_tool():
    gate, ran = make()
    first, second = gate.call(SAVINGS, interest(203.40)), gate.call(SAVINGS, interest(200))
    assert first.held and first.error and "$98.00" in first.text and "person" not in first.text
    assert "transfer the customer to a person" in second.text
    assert ran == []


def test_right_amount_and_other_tools_pass():
    gate, ran = make()
    assert not gate.call(SAVINGS, interest(98)).held
    gate.call("get_user", {"id": "u"})
    assert len(ran) == 2 and len(gate.log) == 1


def test_with_checks_off_the_wrong_amount_runs_but_is_logged():
    gate, ran = make(checks_on=False)
    assert not gate.call(SAVINGS, interest(203.40)).held
    assert len(ran) == 1 and gate.log[0]["decision"] == "hold"


def test_wrapped_call_is_checked_through_mcp():
    gate, ran = make()
    wrapped = {"agent_tool_name": SAVINGS, "arguments": '{"account_id": "s", "amount": 100, "credit_type": "interest_correction"}'}
    results = asyncio.run(call_many(build_server(lambda: [], gate), [
        ("call_discoverable_agent_tool", wrapped), (SAVINGS, interest(98))]))
    assert [r["held"] for r in results] == [True, False] and len(ran) == 1
