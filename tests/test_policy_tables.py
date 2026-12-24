"""Every number in the policy tables must be written in the document it names."""

import json
import re
from pathlib import Path

import pytest

from checks import policy_tables as P

DOCS = (Path(__file__).resolve().parent.parent / "data" / "tau2-bench" / "data" / "tau2"
        / "domains" / "banking_knowledge" / "documents")
pytestmark = pytest.mark.skipif(not DOCS.exists(), reason="policy documents are not downloaded")


def text_of(name):
    return json.loads((DOCS / f"doc_{name}.json").read_text(encoding="utf-8"))["content"]


def numbers(text):
    return {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def test_base_rates_are_in_their_documents():
    for level, (low, _, high, doc) in P.BASE_APY.items():
        assert {float(low), float(high)} <= numbers(text_of(doc)), level


def test_tier_thresholds():
    assert "| Balance threshold for higher APY tier | $10,000 |" in text_of("savings_accounts_silver_account_001")
    assert "| Tier 2 balance threshold | $15,000 |" in text_of("savings_accounts_silver_plus_account_001")


def test_card_bonuses_sit_on_the_same_line_as_the_card():
    for level, bonuses in P.CARD_BONUS.items():
        lines = "\n".join(text_of(d) for d in P.CARD_BONUS_DOCS[level]).split("\n")
        for card, bonus in bonuses.items():
            short = card.removesuffix(" Card")
            assert any(short in line and float(bonus) in numbers(line) for line in lines), (level, card)


def test_checking_boosts_are_in_that_accounts_documents():
    for checking, boosts in P.CHECKING_BOOST.items():
        key = checking.lower().replace(" ", "_")
        if checking == "Green Account":
            key = "green_account_(checking)"
        lines = [line for f in DOCS.glob(f"doc_checking_accounts_{key}_0*.json")
                 for line in json.loads(f.read_text(encoding="utf-8"))["content"].split("\n")]
        for savings, boost in boosts.items():
            word = savings.removesuffix(" Account")
            assert any(word in line and float(boost) in numbers(line) for line in lines), (checking, savings)


def test_atm_fees_are_in_their_documents():
    for level, row in P.ATM_FEES.items():
        found = set().union(*(numbers(text_of(d)) for d in row["docs"]))
        needed = {row.get("free_home"), row.get("free_abroad"), row.get("rebate_cap"), row.get("abroad_waived_from")}
        for side in (row["home"], row["abroad"]):
            if side[0] == "tiers":
                needed |= {part for tier in side[1] for part in tier}
            else:
                needed |= set(side[1:])
        assert {float(n) for n in needed if n is not None} <= found, level


def test_retention_offers_and_card_tiers():
    offers = text_of("credit_cards_credit_card_account_logistics_003")
    for amount, tier in (("$5 ", "Entry-tier"), ("$20 ", "Mid-tier"), ("$50 ", "Premium and above")):
        assert any(tier in line and amount in line for line in offers.split("\n"))
    tiers = text_of("credit_cards_credit_cards_(general)_015").split("\n")
    names = {"entry": ("Entry Tier",), "mid": ("Mid Tier",), "premium": ("Premium Tier", "Elite Tier", "Invitation Tier")}
    for card, tier in P.CARD_TIER.items():
        assert any(card in line and any(n in line for n in names[tier]) for line in tiers), card


def test_relationship_bonus_documents():
    for bonus, doc in P.RELATIONSHIP_BONUS.values():
        assert float(bonus) in numbers(text_of(doc)) and "relationship" in text_of(doc)
