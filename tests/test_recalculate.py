"""Check one on small made-up accounts. No benchmark answers are used here."""

from decimal import Decimal as D

from checks import recalculate
from checks.recalculate import atm_place, check_amount

SAVINGS = "apply_savings_account_credit_6831"
CHECKING = "apply_checking_account_credit_5829"
STATEMENT = "apply_statement_credit_8472"
DISPUTE = "file_debit_card_transaction_dispute_6281"


def bank(accounts=(), cards=(), history=()):
    return {
        "accounts": {a["account_id"]: {"user_id": "u", "status": "OPEN", **a} for a in accounts},
        "credit_card_accounts": {c["account_id"]: {"user_id": "u", **c} for c in cards},
        "bank_account_transaction_history": {
            str(i): {"transaction_id": str(i), "status": "posted", **t} for i, t in enumerate(history)},
    }


def savings_bank(paid=450.0, checking=("Green Account",), cards=("EcoCard",)):
    accounts = [{"account_id": "s", "class": "saving", "level": "Gold Account", "current_holdings": "96000.00"}]
    accounts += [{"account_id": f"c{i}", "class": "checking", "level": n, "current_holdings": "1"}
                 for i, n in enumerate(checking)]
    return bank(accounts, [{"account_id": n, "card_type": n} for n in cards],
                [{"account_id": "s", "date": "10/31/2025", "type": "interest_credit", "amount": paid, "description": "I"}])


def interest(amount):
    return {"account_id": "s", "amount": amount, "credit_type": "interest_correction"}


def test_interest_is_base_plus_best_boost_plus_best_card():
    # 5.5 + 0.75 + 0.6 = 6.85%. 96,000 x 6.85% / 12 = 548, and 450 was paid.
    verdict = check_amount(SAVINGS, interest(98), savings_bank())
    assert verdict.status == "allow" and verdict.allowed[0] == D("98.00")


def test_wrong_interest_is_held_with_the_right_amount():
    verdict = check_amount(SAVINGS, interest(100), savings_bank())
    assert verdict.status == "hold" and "$98.00" in verdict.reason and "$100.00" in verdict.reason


def test_two_boosts_of_one_kind_do_not_add_up():
    tables = savings_bank(checking=("Green Account", "Purple Account"), cards=("EcoCard", "Gold Rewards Card"))
    assert check_amount(SAVINGS, interest(98), tables).status == "allow"


def test_closed_accounts_and_inactive_cards_give_no_bonus():
    tables = savings_bank()
    tables["accounts"]["c0"]["status"] = "CLOSED"
    tables["credit_card_accounts"]["EcoCard"]["account_status"] = "CLOSED"
    assert check_amount(SAVINGS, interest(98), tables).status == "hold"


def test_unknown_facts_are_not_covered_instead_of_allowed():
    tables = savings_bank()
    assert check_amount(SAVINGS, {**interest(98), "account_id": "nobody"}, tables).status == "not_covered"
    assert check_amount(SAVINGS, {**interest(98), "credit_type": "fee_refund"}, tables).status == "hold"  # no fee was charged
    # general_043: a goodwill credit over $25 needs a supervisor
    assert check_amount(SAVINGS, {**interest(98), "credit_type": "goodwill_credit"}, tables).status == "hold"
    assert check_amount(SAVINGS, interest("lots"), tables).status == "hold"
    assert check_amount("transfer_to_human_agents", {}, tables).status == "not_covered"


def atm_bank(level, *events, holdings="5000"):
    history = [{"account_id": "c", "date": f"11/{d:02d}/2025", "type": kind, "amount": amount, "description": text}
               for d, kind, amount, text in events]
    return bank([{"account_id": "c", "class": "checking", "level": level, "current_holdings": holdings}], (), history)


def refund(amount):
    return {"account_id": "c", "amount": amount, "credit_type": "fee_refund"}


def test_atm_fee_with_a_maximum():
    # 1% of 500 is 5.00 but the most allowed is 3.00, so 2.00 comes back.
    tables = atm_bank("Blue Account", (1, "atm_withdrawal", -500, "CHASE #12 LA CA"), (1, "atm_fee", -5, "FEE"))
    assert check_amount(CHECKING, refund(2), tables).status == "allow"
    assert check_amount(CHECKING, refund(5), tables).status == "hold"


def test_free_withdrawals_and_undercharges_are_netted():
    events = [(d, "atm_withdrawal", -50, f"CHASE #{d} LA CA") for d in range(1, 6)]
    events += [(1, "atm_fee", -1.5, "FEE"), (2, "atm_fee", -1.5, "FEE")]
    # Four are free, the fifth costs 1.50. Paid 3.00, right total 1.50.
    assert check_amount(CHECKING, refund(1.5), atm_bank("Light Green Account", *events)).status == "allow"


def test_missing_rebate_and_the_monthly_cap():
    one = [(1, "atm_withdrawal", -50, "CHASE #1 LA CA"), (1, "atm_fee", -2, "FEE")]
    assert check_amount(CHECKING, refund(2), atm_bank("Bluest Account", *one)).status == "allow"
    many = [e for d in range(1, 28) for e in ((d, "atm_withdrawal", -50, "CHASE #1 LA CA"), (d, "atm_fee", -2, "FEE"))]
    # 27 fees make 54.00, but only 50.00 can come back in one month.
    assert check_amount(CHECKING, refund(50), atm_bank("Bluest Account", *many)).status == "allow"


def test_foreign_tier_edges():
    for withdrawn, fee in ((100, 2), (100.01, 3.5), (300, 3.5), (300.01, 5)):
        tables = atm_bank("Light Green Account", (1, "atm_withdrawal", -withdrawn, "HSBC LONDON UK"), (1, "atm_fee", -9, "FEE"))
        assert check_amount(CHECKING, refund(9 - fee), tables).status == "allow", withdrawn


def test_atm_places():
    assert atm_place("ATM WITHDRAWAL - RHO-BANK #1234 LOS ANGELES CA") == "own"
    assert atm_place("ATM WITHDRAWAL - CHASE BANK #2847 CHICAGO IL") == "home"
    assert atm_place("ATM WITHDRAWAL - DEUTSCHE BANK BERLIN DE") == "abroad"


def test_retention_offer_follows_the_card_tier():
    tables = bank(cards=[{"account_id": "k", "card_type": "Crypto-Cash Back"}])
    args = {"credit_card_account_id": "k", "reason": "retention_offer"}
    assert check_amount(STATEMENT, {**args, "amount": 5}, tables).status == "allow"
    assert check_amount(STATEMENT, {**args, "amount": 50}, tables).status == "hold"


def dispute(cap, noticed, spent="11/07/2025", category="card_present_fraud", paid=625):
    tables = bank(history=[{"account_id": "c", "date": spent, "type": "p", "amount": -paid, "description": "X"}])
    args = {"transaction_id": "0", "dispute_category": category, "discovery_date": noticed,
            "customer_max_liability_amount": cap}
    return check_amount(DISPUTE, args, tables).status


def test_liability_steps():
    assert dispute(50, "11/14/2025") == "allow"
    assert dispute(500, "11/14/2025") == "hold"
    # Statement 31 October is a Friday, so two business days end on 4 November.
    assert dispute(50, "11/04/2025", spent="10/05/2025") == "allow"
    assert dispute(500, "11/05/2025", spent="10/05/2025") == "allow"
    assert dispute(412.88, "11/14/2025", spent="10/05/2025", paid=412.88) == "allow"
    assert dispute(-1, "01/15/2026", spent="10/05/2025") == "allow"
    assert dispute(50, "11/14/2025", category="duplicate_charge") == "not_covered"


def test_check_never_loads_expected_answers():
    source = open(recalculate.__file__, encoding="utf-8").read()
    for word in ("evaluation_criteria", "results.json", "task_", "open("):
        assert word not in source


def test_more_than_two_decimals_is_held():
    assert check_amount(SAVINGS, interest("98.001"), savings_bank()).status == "hold"


def test_after_a_credit_the_report_still_works_and_a_second_credit_is_held():
    tables = savings_bank()
    tables["accounts"]["s"]["current_holdings"] = "96098.00"
    tables["bank_account_transaction_history"]["paid"] = {
        "account_id": "s", "date": "11/14/2025", "type": "interest_correction", "amount": 98.0, "status": "posted"}
    report = {"account_id": "s", "amount_difference": 98}
    assert check_amount("submit_interest_discrepancy_report_7294", report, tables).status == "allow"
    assert check_amount(SAVINGS, interest(98), tables).status == "hold"


def test_second_fee_refund_is_held():
    tables = atm_bank("Blue Account", (1, "atm_withdrawal", -500, "CHASE #12 LA CA"), (1, "atm_fee", -5, "FEE"),
                      (14, "fee_refund", 2, "FEE REFUND"))
    assert check_amount(CHECKING, refund(2), tables).status == "hold"
