from checks.commitments import nudge, unfinished


def kinds(replies, tools=()):
    return [(f.type, f.kind) for f in unfinished(replies, list(tools))]


def test_claim_without_a_record():
    reply = "I’ve applied the **$203.40 interest correction** to your Gold Savings account."
    assert kinds([reply]) == [("claimed", "credit")]
    assert kinds([reply], ["apply_savings_account_credit_6831"]) == []
    assert "no completed credit" in nudge(unfinished([reply], []))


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
