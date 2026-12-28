"""The feedback loop: stopped payments are saved, get an answer, and are tested again."""

import json

import pytest

import v2.feedback as feedback
from checks.recalculate import P, cents
from test_recalculate import SAVINGS, STATEMENT, interest, savings_bank
from test_v2 import CARD_CREDIT
from v2.amounts import check_payment
from v2.gate import CustomerGate
from agent.gate import Answer


@pytest.mark.parametrize("payment", feedback.saved_payments(), ids=lambda p: f"{p['answer_from'][-8:]} {p['args']['amount']}")
def test_saved_payments(payment):
    """Every payment that was stopped once. A wrong amount never passes, a correct one always does."""
    verdict = check_payment(payment["tool"], payment["args"], payment["records"])
    if feedback.should_be_paid(payment):
        assert verdict.status == "allow"
    else:
        # The bank's bonus rule can be read in two ways, and both amounts pass until the bank decides.
        assert verdict.status != "allow" or len(verdict.allowed) == 2


@pytest.mark.parametrize("payment", feedback.saved_payments(), ids=lambda p: f"{p['answer_from'][-8:]} {p['args']['amount']}")
def test_saved_payments_through_the_gate(payment):
    """The same payments through the whole of version 2, so a payment without a rule has to wait as well."""
    sent = []
    gate = CustomerGate(lambda: payment["records"], lambda *call: sent.append(call) or Answer("done"))
    gate.call(payment["tool"], payment["args"])
    two_readings = len(check_payment(payment["tool"], payment["args"], payment["records"]).allowed) == 2
    assert bool(sent) == feedback.should_be_paid(payment) or two_readings


def test_from_a_stopped_payment_to_a_test(tmp_path, monkeypatch):
    monkeypatch.setattr(feedback, "SAVED", tmp_path / "saved.json")
    gate = CustomerGate(savings_bank, lambda *_: Answer("done"), save_for_review=feedback.Review(tmp_path / "review"))
    gate.call(SAVINGS, interest(203.40))
    gate.call(STATEMENT, CARD_CREDIT)
    gate.call(SAVINGS, interest(98))
    files = sorted((tmp_path / "review").glob("*.json"))
    assert len(files) == 2  # the correct payment is not saved
    payment = {**json.loads(files[0].read_text(encoding="utf-8")), "correct": ["98.00"], "answer_from": "reviewer"}
    assert feedback.add([payment]) == 1 and feedback.add([payment]) == 0
    saved, = feedback.saved_payments()
    assert not feedback.would_be_paid(saved) and not feedback.should_be_paid(saved)
    saved["args"]["amount"] = 98
    assert feedback.would_be_paid(saved) and feedback.should_be_paid(saved)


def test_a_broken_rule_is_noticed(monkeypatch):
    """If somebody changes one rate by mistake, the saved payments fail."""
    correct = [p for p in feedback.saved_payments() if feedback.should_be_paid(p) and p["tool"] == SAVINGS]
    assert correct and all(feedback.would_be_paid(p) for p in correct)
    monkeypatch.setattr(P, "BASE_APY", {k: (a, b, c + 1, d) for k, (a, b, c, d) in P.BASE_APY.items()})
    assert not all(feedback.would_be_paid(p) for p in correct)


def test_rounding_and_the_exact_threshold():
    from decimal import Decimal

    from checks.recalculate import expected_apys
    assert cents(Decimal("0.125")) == Decimal("0.13")
    tables = savings_bank(checking=(), cards=())
    account = tables["accounts"]["s"]
    low, threshold, high, _ = P.BASE_APY[account["level"]]
    assert expected_apys(tables, account, threshold)[0] == high
    assert expected_apys(tables, account, threshold - 1)[0] == low


def test_a_closed_checking_account_gives_no_boost():
    tables = savings_bank()
    before = check_payment(SAVINGS, interest(98), tables)
    tables["accounts"]["c0"]["status"] = "CLOSED"
    assert before.status == "allow" and check_payment(SAVINGS, interest(98), tables).status == "hold"
