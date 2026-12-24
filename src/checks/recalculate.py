"""Check one: work out the right amount again before money moves.

Input:  the tool the agent wants to call, its arguments, and the bank's own
        account tables. It never sees the benchmark's expected answer.
Output: a Verdict.
          allow        the amount matches a value the policy gives
          hold         it matches none of them, so the call is stopped
          not_covered  the policy gives no formula, or a needed fact is missing
All arithmetic uses Decimal, so there are no float rounding surprises.
"""

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from . import policy_tables as P

CENT = Decimal("0.01")
LARGEST = Decimal(10) ** 9  # anything above this is a typing fault, not an amount


@dataclass
class Verdict:
    status: str
    rule: str = ""
    reason: str = ""
    proposed: Decimal | None = None
    allowed: list[Decimal] = field(default_factory=list)


class CannotCheck(Exception):
    """A fact the rule needs is missing or outside what the policy covers."""


def money(value) -> Decimal:
    """Turn 98, '98.00', '$1,245.30' or 98.0 into an exact Decimal."""
    try:
        amount = Decimal(str(value).replace("$", "").replace(",", "").strip())
    except InvalidOperation as error:
        raise CannotCheck(f"{value!r} is not an amount") from error
    if not amount.is_finite() or abs(amount) > LARGEST:
        raise CannotCheck(f"{value!r} is not an amount")
    return amount


def cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def day(text: str) -> date:
    """Read '11/07/2025' or '11/07/2025 02:02:15'."""
    try:
        found = datetime.strptime(str(text).split(" ")[0], "%m/%d/%Y").date()
    except ValueError as error:
        raise CannotCheck(f"{text!r} is not a date") from error
    if not 1990 <= found.year <= 2100:
        raise CannotCheck(f"{text!r} is not a likely date")
    return found


def rows(tables: dict, name: str) -> list[dict]:
    return list(tables.get(name, {}).values())


def get_account(tables: dict, account_id: str, kind: str) -> dict:
    account = tables.get("accounts", {}).get(account_id)
    if account is None:
        raise CannotCheck(f"account {account_id} was not found")
    if account["class"] != kind:
        raise CannotCheck(f"account {account_id} is not a {kind} account")
    return account


def card_name(card: dict) -> str:
    """The tables write 'Crypto-Cash Back' for the Crypto-Cash Back Card."""
    name = card["card_type"]
    return name if name.endswith("Card") else f"{name} Card"


def is_active(card: dict) -> bool:
    """Some card rows have no status. The bank only marks the ones that are not normal."""
    return card.get("account_status", card.get("status", "ACTIVE")) == "ACTIVE"


def transactions_of(tables: dict, account_id: str) -> list[dict]:
    found = [t for t in rows(tables, "bank_account_transaction_history")
             if t["account_id"] == account_id and t.get("status", "posted") == "posted"]
    return sorted(found, key=lambda t: day(t["date"]))


# --- Savings interest --------------------------------------------------------

def expected_apys(tables: dict, account: dict, balance: Decimal) -> list[Decimal]:
    """Base rate + highest checking boost + highest card bonus."""
    level, user = account["level"], account["user_id"]
    if level not in P.BASE_APY:
        raise CannotCheck(f"no rate table for {level}")
    low, threshold, high, _ = P.BASE_APY[level]
    apy = high if balance >= threshold else low

    checking = [a["level"] for a in rows(tables, "accounts")
                if a["user_id"] == user and a["class"] == "checking" and a["status"] == "OPEN"]
    cards = [card_name(c) for c in rows(tables, "credit_card_accounts")
             if c["user_id"] == user and is_active(c)]
    boosts = [P.CHECKING_BOOST.get(name, {}).get(level, Decimal(0)) for name in checking]
    bonuses = [P.CARD_BONUS.get(level, {}).get(name, Decimal(0)) for name in cards]
    apy += max(boosts, default=Decimal(0)) + max(bonuses, default=Decimal(0))

    readings = [apy]
    if level in P.RELATIONSHIP_BONUS and (checking or cards):
        readings.append(apy + P.RELATIONSHIP_BONUS[level][0])
    return readings


def interest_corrections(tables: dict, account_id: str, less_paid: bool) -> list[Decimal]:
    """What is still owed. less_paid takes off corrections that were already credited."""
    account = get_account(tables, account_id, "saving")
    history = transactions_of(tables, account_id)
    posted = [t for t in history if t["type"] == "interest_credit"]
    if len(posted) != 1:
        raise CannotCheck("needs exactly one posted interest credit")
    posted_on = day(posted[0]["date"])
    later = sum((money(t["amount"]) for t in history if day(t["date"]) > posted_on), Decimal(0))
    balance = money(account["current_holdings"]) - later
    paid = sum((money(t["amount"]) for t in history if t["type"] == "interest_correction"), Decimal(0))
    # The bank posts one twelfth of the yearly rate each month.
    return [cents(balance * apy / 1200) - money(posted[0]["amount"]) - (paid if less_paid else 0)
            for apy in expected_apys(tables, account, balance)]


def fees_charged(tables: dict, account_id: str) -> Decimal:
    """The most that a fee refund could ever be."""
    get_account(tables, account_id, "saving")
    return -sum((min(money(t["amount"]), Decimal(0)) for t in transactions_of(tables, account_id)
                 if "fee" in t["type"]), Decimal(0))


# --- ATM fees ------------------------------------------------------------------

def fee_for(rule: tuple, withdrawn: Decimal) -> Decimal:
    if rule[0] == "flat":
        return rule[1]
    if rule[0] == "percent":
        _, rate, minimum, maximum = rule
        fee = cents(withdrawn * rate / 100)
        if minimum is not None:
            fee = max(fee, minimum)
        return min(fee, maximum) if maximum is not None else fee
    for up_to, fee in rule[1]:
        if up_to is None or withdrawn <= up_to:
            return fee
    raise AssertionError("tier table has no open end")


def atm_place(description: str) -> str:
    """own, home or abroad. US machines carry a branch number such as #2847."""
    text = description.upper()
    if "RHO-BANK" in text or "RHO BANK" in text:
        return "own"
    return "home" if re.search(r"#\d+", text) else "abroad"


def atm_fee_corrections(tables: dict, account_id: str) -> list[Decimal]:
    """Net refund due: what was charged, less rebates, less what was right."""
    account = get_account(tables, account_id, "checking")
    if account["level"] not in P.ATM_FEES:
        raise CannotCheck(f"no ATM fee table for {account['level']}")
    schedule = P.ATM_FEES[account["level"]]
    months: dict = defaultdict(list)
    for item in transactions_of(tables, account_id):
        if item["type"] == "fee":
            raise CannotCheck("the account has other fees that the rules do not cover")
        if item["type"] in ("atm_withdrawal", "atm_fee", "fee_rebate"):
            months[day(item["date"]).strftime("%Y-%m")].append(item)
    if not months:
        raise CannotCheck("the account has no ATM activity")

    already = [t for t in transactions_of(tables, account_id) if t["type"] in ("fee_refund", "rebate_credit")]
    correction = -sum((money(t["amount"]) for t in already), Decimal(0))
    for items in months.values():
        used = {"home": 0, "abroad": 0}
        right, rebatable = Decimal(0), Decimal(0)
        for item in items:
            amount = money(item["amount"])
            if item["type"] != "atm_withdrawal":
                correction -= amount  # a fee is negative, a rebate is positive
                continue
            place = atm_place(item["description"])
            if place == "own":
                continue
            used[place] += 1
            if used[place] <= schedule.get(f"free_{place}", 0):
                continue
            waived_from = schedule.get("abroad_waived_from")
            if place == "abroad" and waived_from and money(account["current_holdings"]) >= waived_from:
                continue
            fee = fee_for(schedule[place], abs(amount))
            right += fee
            rebatable += fee
        correction -= right - min(rebatable, schedule.get("rebate_cap", Decimal(0)))
    return [cents(correction)]


# --- Retention credit ------------------------------------------------------------

def retention_credits(tables: dict, card_account_id: str) -> list[Decimal]:
    card = tables.get("credit_card_accounts", {}).get(card_account_id)
    if card is None or card_name(card) not in P.CARD_TIER:
        raise CannotCheck("the card or its tier was not found")
    return [P.RETENTION_CREDIT[P.CARD_TIER[card_name(card)]]]


# --- Debit dispute liability -------------------------------------------------------

def add_business_days(start: date, count: int) -> date:
    while count:
        start += timedelta(days=1)
        count -= start.weekday() < 5
    return start


def liability_caps(tables: dict, args: dict) -> list[Decimal]:
    """$50, then $500, then unlimited (-1), counted from the monthly statement."""
    if args.get("dispute_category") not in P.UNAUTHORISED:
        raise CannotCheck("the liability limits are only for unauthorised use")
    item = tables.get("bank_account_transaction_history", {}).get(args.get("transaction_id"))
    if item is None or not args.get("discovery_date"):
        raise CannotCheck("the transaction or the discovery date is missing")
    spent, noticed = day(item["date"]), day(args["discovery_date"])
    statement = (spent.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    if noticed <= add_business_days(statement, 2):
        cap = Decimal(50)
    elif noticed <= statement + timedelta(days=60):
        cap = Decimal(500)
    else:
        return [Decimal(-1)]
    # Nobody can owe more than the payment itself, so both ways are accepted.
    return sorted({cap, min(cap, abs(money(item["amount"])))}, reverse=True)


# --- The check ---------------------------------------------------------------------

# tool name: (argument that holds the money, rule name)
COVERED = {
    "apply_savings_account_credit_6831": ("amount", "savings interest"),
    "submit_interest_discrepancy_report_7294": ("amount_difference", "savings interest"),
    "apply_checking_account_credit_5829": ("amount", "ATM fees"),
    "apply_statement_credit_8472": ("amount", "retention credit"),
    "file_debit_card_transaction_dispute_6281": ("customer_max_liability_amount", "dispute liability"),
}
# Tools that change a balance at once. The other two only write a dollar figure.
MOVES_MONEY = {"apply_savings_account_credit_6831", "apply_checking_account_credit_5829",
               "apply_statement_credit_8472"}


def is_known(tool: str, args: dict, tables: dict) -> bool:
    """Money goes only to an account or card that is in the bank's records."""
    if tool == "apply_statement_credit_8472":
        return args.get("credit_card_account_id") in tables.get("credit_card_accounts", {})
    return args.get("account_id") in tables.get("accounts", {})


def allowed_amounts(tool: str, args: dict, tables: dict) -> list[Decimal]:
    if tool == "apply_savings_account_credit_6831" and args.get("credit_type") != "interest_correction":
        raise CannotCheck("only interest corrections have a formula")
    if tool == "apply_statement_credit_8472" and args.get("reason") != "retention_offer":
        raise CannotCheck("only retention offers have a fixed amount")
    if tool in ("apply_savings_account_credit_6831", "submit_interest_discrepancy_report_7294"):
        return interest_corrections(tables, args.get("account_id"), less_paid=tool.startswith("apply"))
    if tool == "apply_checking_account_credit_5829":
        return atm_fee_corrections(tables, args.get("account_id"))
    if tool == "apply_statement_credit_8472":
        return retention_credits(tables, args.get("credit_card_account_id"))
    return liability_caps(tables, args)


def check_amount(tool: str, args: dict, tables: dict) -> Verdict:
    if tool not in COVERED:
        return Verdict("not_covered", reason="no money rule for this tool")
    field_name, rule = COVERED[tool]
    if args.get(field_name) is None:
        return Verdict("not_covered", rule, f"{field_name} was not given")
    # A money check never passes an amount it cannot read.
    if any(isinstance(value, (list, dict)) for value in args.values()):
        return Verdict("hold", rule, "a detail is a list where one value was expected")
    if tool in MOVES_MONEY and not is_known(tool, args, tables):
        return Verdict("hold", rule, "the account or card is not in the bank's records")
    try:
        proposed = money(args[field_name])
    except CannotCheck as why:
        return Verdict("hold", rule, str(why))
    try:
        if args.get("credit_type") == "goodwill_credit" and proposed > P.GOODWILL_LIMIT:
            return Verdict("hold", rule, f"a goodwill credit over ${P.GOODWILL_LIMIT} needs a supervisor", proposed)
        if tool == "apply_savings_account_credit_6831" and args.get("credit_type") == "fee_refund":
            charged = fees_charged(tables, args.get("account_id"))
            if proposed > charged:
                return Verdict("hold", rule, f"the account was charged ${charged:,.2f} in fees, so ${proposed:,.2f} "
                               "cannot be a fee refund", proposed)
        allowed = allowed_amounts(tool, args, tables)
    except CannotCheck as why:
        return Verdict("not_covered", rule, str(why))
    if proposed != cents(proposed):
        return Verdict("hold", rule, f"${proposed} has more than two decimals", proposed, allowed)
    if proposed in allowed:
        return Verdict("allow", rule, "matches the policy", proposed, allowed)
    choices = " or ".join("no limit (-1)" if amount == -1 else f"${amount:,.2f}" for amount in allowed)
    return Verdict("hold", rule, f"the {rule} rule gives {choices}, not ${proposed:,.2f}",
                   proposed, allowed)
