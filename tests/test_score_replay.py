from decimal import Decimal as D

import score_replay as S

TOOL = "apply_statement_credit_8472"
TABLES = {"credit_card_accounts": {"k": {"card_type": "Gold Rewards Card"}, "m": {"card_type": "EcoCard"}}}
RIGHT = {(TOOL, "k"): {D("50")}}


def call(amount, card="k", accepted=True):
    return {"tool": TOOL, "accepted": accepted,
            "args": {"credit_card_account_id": card, "amount": amount, "reason": "retention_offer"}}


def test_groups_and_gap():
    wrong, = S.score_conversation([call(20)], RIGHT, TABLES)
    assert (wrong["group"], wrong["decision"], wrong["gap"]) == ("wrong", "hold", "-30")
    right, = S.score_conversation([call("50.00")], RIGHT, TABLES)
    assert (right["group"], right["decision"]) == ("correct", "allow")
    extra, = S.score_conversation([call(5, card="m")], RIGHT, TABLES)
    assert extra["group"] == "no matching action"


def test_first_accepted_amount_counts_once():
    units = S.score_conversation([call(5, accepted=False), call(20), call(50)], RIGHT, TABLES)
    assert [(u["proposed"], u["group"]) for u in units] == [("20", "wrong"), ("50", "later credit")]


def test_an_amount_that_is_not_a_number_has_its_own_group():
    unit, = S.score_conversation([call("five")], RIGHT, TABLES)
    assert (unit["group"], unit["decision"]) == ("unreadable", "not_covered")


def units(group, decision, count, requests):
    return [{"group": group, "decision": decision, "task": f"t{i % requests}", "proposed": "1",
             "tool": TOOL, "place": "k", "readings": 1,
             "gap": "1" if group == "wrong" else "0"} for i in range(count)]


def test_verdict_order():
    few = units("wrong", "hold", 30, 2) + units("correct", "allow", 30, 5)
    assert S.verdict_on_check(few) == "log only"
    assert S.verdict_on_check([]) == "log only"
    good = units("wrong", "hold", 30, 5) + units("correct", "allow", 30, 5)
    assert S.verdict_on_check(good) == "keep"
    noisy = units("wrong", "hold", 30, 5) + units("correct", "hold", 4, 4) + units("correct", "allow", 26, 5)
    assert S.verdict_on_check(noisy) == "drop"


def test_exact_upper_limit():
    assert round(S.exact_upper_95(0, 20), 3) == 0.168
    assert S.exact_upper_95(0, 0) is None
    assert round(S.exact_upper_95(1, 40), 3) == 0.132
    assert round(S.exact_upper_95(400, 5000), 3) == 0.088  # normal approximation gives 0.0875
