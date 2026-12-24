import asyncio

from agent.bank_server import build_server, call_many
from agent.gate import Answer, Gate, target_of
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


def test_a_new_label_does_not_get_a_held_amount_paid():
    gate, ran = make()
    assert gate.call(SAVINGS, interest(203.40)).held
    again = gate.call(SAVINGS, {"account_id": "s", "amount": 203.40, "credit_type": "fee_refund"})
    assert again.held and ran == []


def test_large_goodwill_credit_is_held_without_an_earlier_hold():
    gate, ran = make()
    assert gate.call(SAVINGS, {"account_id": "s", "amount": 203.40, "credit_type": "goodwill_credit"}).held
    small, _ = make()
    assert not small.call(SAVINGS, {"account_id": "s", "amount": 20, "credit_type": "goodwill_credit"}).held


def test_a_small_goodwill_credit_does_not_block_the_interest_that_is_due():
    gate, ran = make()
    goodwill = {"account_id": "s", "amount": 20, "credit_type": "goodwill_credit"}
    assert not gate.call(SAVINGS, goodwill).held
    assert gate.call(SAVINGS, goodwill).held and gate.call(SAVINGS, interest(203.40)).held
    good, ran = make()
    good.call(SAVINGS, goodwill)
    assert not good.call(SAVINGS, interest(98)).held
    assert good.call(SAVINGS, interest(98)).held and len(ran) == 2


def test_money_never_goes_to_an_id_that_is_not_in_the_records():
    gate, ran = make()
    made_up = 'card", "user_id": "u'
    assert gate.call(SAVINGS, {**interest(98), "account_id": 's", "user_id": "u'}).held
    assert gate.call("apply_statement_credit_8472", {"credit_card_account_id": made_up, "amount": 500, "reason": "other"}).held
    assert ran == []


def test_right_amount_passes_after_one_hold_and_not_after_two():
    gate, ran = make()
    gate.call(SAVINGS, interest(203.40))
    assert not gate.call(SAVINGS, interest(98)).held
    locked, ran_locked = make()
    locked.call(SAVINGS, interest(203.40))
    locked.call(SAVINGS, interest(200))
    assert locked.call(SAVINGS, interest(98)).held and ran_locked == []


def test_an_amount_that_cannot_be_read_is_held():
    for amount in ("1e30", "2000000000", "Infinity", "NaN", "five", [98]):
        gate, ran = make()
        assert gate.call(SAVINGS, interest(amount)).held and ran == [], amount
    gate, ran = make()
    assert gate.call(SAVINGS, {**interest(98), "account_id": ["s"]}).held and ran == []


def test_one_credit_per_account_in_a_chat():
    gate, ran = make()
    assert gate.call(SAVINGS, interest(203.40)).held
    assert not gate.call(SAVINGS, interest(98)).held
    for label, amount in (("fee_refund", 98), ("goodwill_credit", 20), ("interest_correction", 98)):
        assert gate.call(SAVINGS, {"account_id": "s", "amount": amount, "credit_type": label}).held, label
    assert len(ran) == 1


def test_a_fee_refund_cannot_be_more_than_the_fees_charged():
    gate, ran = make()
    answer = gate.call(SAVINGS, {"account_id": "s", "amount": 203.40, "credit_type": "fee_refund"})
    assert answer.held and "$0.00 in fees" in answer.text and ran == []


def test_each_disputed_payment_has_its_own_memory():
    first, second = ({"account_id": "a", "transaction_id": t} for t in ("t1", "t2"))
    assert target_of("file_debit_card_transaction_dispute_6281", first) != \
        target_of("file_debit_card_transaction_dispute_6281", second)
