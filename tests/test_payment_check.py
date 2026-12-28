"""The reusable check, with a small shop as the example."""

import runpy
from decimal import Decimal
from pathlib import Path

import pytest

from payment_check import PaymentCheck

ORDERS = {"A": ("asha", "750"), "B": ("asha", "20"), "C": ("ravi", "98.50"), "D": ("ravi", None), "E": ("ravi", ["5", "6"])}


def shop(send=None, rule=lambda p: ORDERS[p["order_id"]][1]):
    sent = []
    check = PaymentCheck({"refund": rule}, send or (lambda kind, p: sent.append((p["order_id"], p["amount"]))),
                         lambda p: ORDERS[p["order_id"]][0], "order_id")
    return check, sent, lambda order, amount, kind="refund": check.pay(kind, {"order_id": order, "amount": amount})


def test_correct_amount_is_sent_exactly():
    _, sent, pay = shop()
    assert pay("C", "98.5").status == "paid" and sent == [("C", Decimal("98.5"))]


def test_wrong_amount_is_stopped_with_the_reason_and_can_be_corrected():
    _, sent, pay = shop()
    answer = pay("A", 900)
    assert answer.status == "stopped" and "750, not 900" in answer.reason and sent == []
    assert pay("A", 750).status == "paid" and len(sent) == 1


def test_after_two_stops_every_payment_to_that_customer_waits():
    check, sent, pay = shop()
    pay("A", 900), pay("A", 800)
    assert pay("B", 20).status == "waiting" and sent == []  # another order of the same customer
    assert pay("C", "98.50").status == "paid"               # another customer
    number, = check.waiting
    assert check.waiting[number]["allowed"] == [Decimal(20)]  # the person sees what the rule gives
    check.approve(number, "manager")
    assert sent[-1] == ("B", Decimal(20)) and check.waiting == {} and check.log[-1]["reason"] == "approved by manager"


@pytest.mark.parametrize("order, kind", [("D", "refund"), ("C", "gift")])
def test_no_fixed_amount_waits_and_is_listed_once(order, kind):
    check, sent, pay = shop()
    assert [pay(order, 10, kind).status for _ in range(2)] == ["waiting", "waiting"]
    assert len(check.waiting) == 1 and sent == []


def test_the_same_order_is_not_paid_twice_under_another_name():
    _, sent, pay = shop()
    pay("A", 750)
    assert pay("A", 750).status == "stopped" and pay("A", 10, "gift").status == "stopped" and len(sent) == 1


@pytest.mark.parametrize("amount", ["abc", None, "", 0, -5, "NaN", "Infinity", True, "7,50", "7_50", "75,0"])
def test_strange_amounts_are_stopped(amount):
    _, sent, pay = shop()
    assert pay("A", amount).status == "stopped" and sent == []


def test_unknown_order_is_stopped():
    _, sent, pay = shop()
    assert pay("Z", 10).status == "stopped" and sent == []


def test_two_allowed_amounts():
    assert shop()[2]("E", 6).status == "paid"


@pytest.mark.parametrize("bad", [98.5, "about 98", [None]])
def test_a_rule_that_does_not_give_an_exact_amount_is_an_error_and_nothing_is_sent(bad):
    _, sent, pay = shop(rule=lambda p: bad)
    with pytest.raises(TypeError):
        pay("A", 98.5)
    assert sent == []


def test_when_sending_breaks_a_second_try_cannot_pay_twice():
    tried = []

    def broken(kind, payment):
        tried.append(payment)
        raise ConnectionError("no reply from the bank")

    _, _, pay = shop(send=broken)
    with pytest.raises(ConnectionError):
        pay("A", 750)
    assert pay("A", 750).status == "stopped" and len(tried) == 1


def test_a_rule_cannot_change_what_is_sent():
    _, sent, pay = shop(rule=lambda p: p.update(amount=1) or 750)
    pay("A", 750)
    assert sent == [("A", Decimal(750))]


def test_commas_between_thousands_are_read():
    from payment_check import exact
    assert [exact(t) for t in ("7,500", "1,50,000.50", "7,50", "1,2345")] == [Decimal(7500), Decimal("150000.50"), None, None]


def test_each_waiting_payment_keeps_its_number():
    check, sent, pay = shop()
    for order in "ABC":
        pay(order, 10, "gift")
    first, second, third = check.waiting
    check.approve(first, "manager")
    check.approve(second, "manager")
    check.reject(third, "manager")
    assert [order for order, _ in sent] == ["A", "B"] and check.waiting == {} and check.log[-1]["status"] == "rejected"


def test_a_person_is_told_when_the_order_already_got_a_payment():
    check, sent, pay = shop()
    pay("A", 100, "gift"), pay("A", 120, "gift"), pay("A", 750)
    assert sent == [("A", Decimal(750))]
    first, second = check.waiting
    with pytest.raises(ValueError, match="already"):
        check.approve(first, "manager")
    check.approve(first, "manager", again=True)
    with pytest.raises(ValueError, match="already"):
        check.approve(second, "manager")
    assert len(sent) == 2


def test_a_gift_does_not_block_the_refund():
    check, sent, pay = shop()
    pay("A", 100, "gift")
    check.approve(*check.waiting, "manager")
    assert pay("A", 750).status == "paid" and len(sent) == 2


def test_after_two_stops_a_negative_or_second_payment_is_still_stopped():
    check, _, pay = shop()
    pay("A", 750), pay("B", 1), pay("B", 2)
    assert pay("B", -20).status == "stopped" and pay("A", 750).status == "stopped" and check.waiting == {}


def test_an_approval_that_breaks_is_not_sent_again():
    tried = []

    def broken(kind, payment):
        tried.append(payment)
        raise TimeoutError("no reply")

    check, _, pay = shop(send=broken)
    pay("A", 100, "gift")
    with pytest.raises(TimeoutError):
        check.approve(*check.waiting, "manager")
    assert check.waiting == {} and check.log[-1]["status"] == "sending" and len(tried) == 1


def test_the_same_order_in_small_letters_is_the_same_order():
    orders = {"a17": 750}
    sent = []
    check = PaymentCheck({"refund": lambda p: orders[p["order_id"].lower()]}, lambda *call: sent.append(call),
                         lambda p: "asha", "order_id")
    assert [check.pay("refund", {"order_id": o, "amount": 750}).status for o in ("A17", "a17 ")] == ["paid", "stopped"]


def test_a_field_added_by_the_agent_is_not_sent():
    sent = []
    check = PaymentCheck({"refund": lambda p: 750}, lambda kind, payment: sent.append(payment), lambda p: "asha", "order_id")
    check.pay("refund", {"order_id": "A", "amount": 750, "to_account": "someone else"})
    assert sent == [{"order_id": "A", "customer": "asha", "amount": Decimal(750)}]


def test_a_person_can_unlock_a_customer():
    check, _, pay = shop()
    pay("A", 1), pay("A", 2)
    assert pay("B", 20).status == "waiting"
    check.unlock("asha", "manager")
    assert pay("A", 750).status == "paid"


def test_the_example_runs(capsys):
    runpy.run_path(str(Path(__file__).parent.parent / "examples" / "shop_refund.py"))
    shown = capsys.readouterr().out
    assert "refund of 900: stopped" in shown and "money sent: 750" in shown and "money sent: 100" in shown
