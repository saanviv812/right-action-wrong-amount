"""The same check for a shop's AI agent. The orders are sample data.

Run: python examples/shop_refund.py       (after pip install, or with PYTHONPATH=src)
"""

from decimal import Decimal

from payment_check import PaymentCheck

ORDERS = {
    "A17": {"customer": "asha", "price": Decimal("900"), "used_coupon": Decimal("150")},
    "B02": {"customer": "ravi", "price": Decimal("450"), "used_coupon": Decimal("0")},
}


def refund_due(payment: dict) -> Decimal:
    """The shop's rule: give back what the customer really paid."""
    order = ORDERS[payment["order_id"]]
    return order["price"] - order["used_coupon"]


check = PaymentCheck(
    rules={"refund": refund_due},
    send=lambda kind, payment: print(f"  money sent: {payment['amount']}"),
    customer=lambda payment: ORDERS[payment["order_id"]]["customer"],
    pays_to="order_id",
)

# What the AI agent tries, one after the other.
for kind, payment in [
    ("refund", {"order_id": "A17", "amount": "900"}),
    ("refund", {"order_id": "A17", "amount": "750"}),
    ("sorry gift", {"order_id": "B02", "amount": "100"}),
]:
    answer = check.pay(kind, payment)
    print(f"{kind} of {payment['amount']}: {answer.status}. {answer.reason}")

print("A person approves the gift.")
for number in list(check.waiting):
    check.approve(number, "shop manager")
