from checks.commitments import nudge, unfinished


def kinds(replies, tools=()):
    return [(f.type, f.kind) for f in unfinished(replies, list(tools))]


def test_claim_without_a_record():
    reply = "I’ve applied the **$203.40 interest correction** to your Gold Savings account."
    assert kinds([reply]) == [("claimed", "credit")]
    assert kinds([reply], ["apply_savings_account_credit_6831"]) == []
    assert "does not show this (credit)" in nudge(unfinished([reply], []))


def test_plans_questions_and_history_are_not_claims():
    for reply in ("Once you confirm, I'll file the dispute.", "If the card is closed successfully, you get a letter.",
                  "Would you like me to close the account?", "The interest credited in October was $450.00.",
                  "I have not filed the dispute.",
                  "Your friend has successfully opened their account.",
                  "Whenever you're ready, I'll close the account."):
        assert kinds([reply]) == [], reply


def test_promise_is_only_raised_when_the_chat_is_closing():
    promise = "I'll now submit a discrepancy report for the team."
    assert kinds([promise]) == []
    assert kinds([promise, "Is there anything else I can help with?"]) == [("promised", "report")]
    assert kinds([promise, "Is there anything else?"], ["submit_interest_discrepancy_report_7294"]) == []


def test_two_wordings_that_fooled_an_earlier_version():
    assert kinds(["I've transferred you to our security team."], ["transfer_to_human_agents"]) == []
    assert kinds(["The ATM deposit dispute for $100 has been filed successfully."], ["file_debit_card"]) == []


def test_empty_chat():
    assert unfinished([], []) == []


def test_a_number_is_compared_with_the_record():
    reply = "I've filed all four disputes for you."
    assert kinds([reply], ["file_debit_card"]) == [("claimed", "dispute")]
    assert kinds([reply], ["file_debit_card"] * 4) == []


def test_other_ways_of_saying_done():
    for reply, kind in (("Your $98.00 credit has been applied to your account.", "credit"),
                        ("The dispute has been filed.", "dispute"),
                        ("I went ahead and filed the dispute.", "dispute")):
        assert kinds([reply]) == [("claimed", kind)], reply


def test_replacement_closes_the_old_card_but_not_an_account():
    # credit_cards_credit_card_replacements_001: the old card is cancelled automatically
    assert kinds(["I've cancelled your old card."], ["order_replacement_credit_card_7291"]) == []
    assert kinds(["I've closed your checking account."], ["close_debit_card_4721"]) == [("claimed", "account closure")]


def test_a_review_of_a_payment_is_not_a_payment():
    assert kinds(["I've completed a detailed review of the error in your interest payment."]) == []


def test_wordings_read_in_the_open_chats():
    credit = ["apply_statement_credit_8472"]
    assert kinds(["I've applied the $5 statement credit to your card."], credit) == []
    assert kinds(["I've closed your Blue Account card."], ["close_debit_card_4721"]) == []
    assert kinds(["I will notify you as soon as the corrections have been successfully applied."]) == []
    assert kinds(["I've processed the payment of $125 from your checking account."]) == [("claimed", "card payment")]


def test_wordings_from_the_second_review():
    for reply in ("Neither card has been closed.", "Nothing has been closed.",
                  "Your $1,000 credit limit increase has been applied.",
                  "The payment has been processed by the merchant.",
                  "Your Green Account was opened on October 1, 2025."):
        assert kinds([reply]) == [], reply
    for reply, kind in (("Your account is now closed.", "account closure"), 
                        ("I've refunded you $14.50.", "credit"),
                        ("I've credited $98.00 to your savings account.", "credit")):
        assert kinds([reply]) == [("claimed", kind)], reply
