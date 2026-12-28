"""Version 2 of the amount check. The rules are the frozen ones in checks/recalculate.py.

One thing is different: where an ATM is. Version 1 called every machine without
a number such as #2847 "abroad", so CHASE BANK DENVER CO counted as foreign.
Here the state or country at the end of the text decides. If that is not clear,
the refund is not checked.
"""

import re

from checks.recalculate import CannotCheck, Verdict, check_amount, money, transactions_of

ATM_REFUND = "apply_checking_account_credit_5829"
# Where each payment goes. A payment that names any other place is stopped.
ID_FIELD = {"apply_savings_account_credit_6831": "account_id", ATM_REFUND: "account_id",
            "apply_statement_credit_8472": "credit_card_account_id"}
US_STATES = set("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM "
                "NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split())
# ISO 3166 two-letter country codes, plus UK. The United States is left out.
COUNTRIES = set("AD AE AF AG AI AL AM AO AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BM BN BO BR BS BT BW BY BZ "
                "CA CD CF CG CH CI CK CL CM CN CO CR CU CV CW CY CZ DE DJ DK DM DO DZ EC EE EG ER ES ET FI FJ FK FM "
                "FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GT GW GY HK HN HR HT HU ID IE IL IM IN IQ IR IS IT "
                "JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MG MH MK "
                "ML MM MN MO MQ MR MS MT MU MV MW MX MY MZ NA NC NE NG NI NL NO NP NR NZ OM PA PE PF PG PH PK PL PS "
                "PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SI SK SL SM SN SO SR SS ST SV SY SZ TC TD TG TH TJ TL "
                "TM TN TO TR TT TV TW TZ UA UG UK UY UZ VA VC VE VG VN VU WS YE ZA ZM ZW".split())
# For codes that are both a state and a country, when the machine has no number.
CITIES = {"DENVER CO": "home", "AURORA CO": "home", "LAKEWOOD CO": "home", "BOULDER CO": "home",
          "BERLIN DE": "abroad", "FRANKFURT DE": "abroad", "MUNICH DE": "abroad", "HAMBURG DE": "abroad"}


def atm_place(description: str) -> str:
    """own, home, abroad or unclear."""
    text = description.upper().strip()
    if "RHO-BANK" in text or "RHO BANK" in text:
        return "own"
    for city, place in CITIES.items():
        if text.endswith(f" {city}"):
            return place
    code = text.split(" ")[-1]
    if code in US_STATES and (code not in COUNTRIES or re.search(r"#\d+", text)):
        return "home"
    if code in COUNTRIES and code not in US_STATES:
        return "abroad"
    return "unclear"


# The frozen rules read the place from the text, so each text is replaced by one they read correctly.
PLAIN_TEXT = {"own": "RHO-BANK", "home": "OTHER BANK #1", "abroad": "OTHER BANK"}


def rows_of_customer(tool: str, args: dict, tables: dict) -> dict:
    """This customer's accounts and cards, and this account's history.

    The rules go through their tables several times, so they get a few rows instead of the whole bank.
    """
    accounts, cards = tables.get("accounts", {}), tables.get("credit_card_accounts", {})
    place = args.get(ID_FIELD[tool])
    row = (cards if ID_FIELD[tool] == "credit_card_account_id" else accounts).get(place) if isinstance(place, str) else None
    owner = row["user_id"] if row else None
    return {"accounts": {k: r for k, r in accounts.items() if r.get("user_id") == owner},
            "credit_card_accounts": {k: r for k, r in cards.items() if r.get("user_id") == owner},
            "bank_account_transaction_history": {
                k: t for k, t in tables.get("bank_account_transaction_history", {}).items()
                if row and t.get("account_id") == place}}


def check_payment(tool: str, args: dict, tables: dict) -> Verdict:
    """The same answer as version 1, except for the two stops here and refunds that depend on where an ATM is."""
    if tool in ID_FIELD:
        if any(name in args for name in set(ID_FIELD.values()) - {ID_FIELD[tool]}):
            return Verdict("hold", reason="the payment names both an account and a card")
        try:
            if money(args.get("amount")) <= 0:
                return Verdict("hold", reason="a credit has to be more than zero")
        except CannotCheck:
            pass  # version 1 stops an amount it cannot read
        tables = rows_of_customer(tool, args, tables)
    if tool != ATM_REFUND:
        return check_amount(tool, args, tables)
    history, unclear = {}, []
    for key, item in tables["bank_account_transaction_history"].items():
        if item.get("type") == "atm_withdrawal":
            place = atm_place(item["description"])
            if place == "unclear":
                unclear.append(item)
            else:
                item = {**item, "description": PLAIN_TEXT[place]}
        history[key] = item
    verdict = check_amount(tool, args, {**tables, "bank_account_transaction_history": history})
    # An allowed amount means the ATM rule was used. A hold for another reason, such as an unknown account, stays.
    if verdict.allowed and any(item in unclear for item in transactions_of(tables, args["account_id"])):
        return Verdict("not_covered", verdict.rule, "the records do not show where an ATM is", verdict.proposed)
    return verdict
