"""Rates, bonuses and fees copied from the bank's policy documents.

Every table names the document it came from. tests/test_policy_tables.py opens
those documents and confirms that each number is really written there.
Nothing here mentions a customer, a request or an expected answer.
"""

from decimal import Decimal as D

# --- Savings interest -------------------------------------------------------
# level: (rate below the threshold, threshold, rate at or above it, document)
BASE_APY = {
    "Bronze Account": (D("2.0"), D(0), D("2.0"), "savings_accounts_bronze_account_006"),
    "Silver Account": (D("2.5"), D(10000), D("4.0"), "savings_accounts_silver_account_006"),
    "Silver Plus Account": (D("3.0"), D(15000), D("4.5"), "savings_accounts_silver_plus_account_002"),
    "Gold Account": (D("5.5"), D(0), D("5.5"), "savings_accounts_gold_account_013"),
    "Gold Plus Account": (D("6.0"), D(0), D("6.0"), "savings_accounts_gold_plus_account_002"),
    "Green Account": (D("4.0"), D(0), D("4.0"), "savings_accounts_green_account_(savings)_003"),
    "Platinum Account": (D("6.5"), D(0), D("6.5"), "savings_accounts_platinum_account_001"),
    "Platinum Plus Account": (D("7.0"), D(0), D("7.0"), "savings_accounts_platinum_plus_account_002"),
    "Diamond Elite Account": (D("7.5"), D(0), D("7.5"), "savings_accounts_diamond_elite_account_001"),
}

# checking level: {savings level: boost}. Only the highest boost counts
# (bank_accounts_bank_accounts_(general)_046).
CHECKING_BOOST = {
    "Blue Account": {"Silver Plus Account": D("0.35"), "Platinum Account": D("0.8")},
    "Bluest Account": {"Silver Account": D("0.45"), "Bronze Account": D("0.7")},
    "Dark Green Account": {"Bronze Account": D("0.85"), "Platinum Plus Account": D("0.45")},
    "Evergreen Account": {"Green Account": D("0.55"), "Diamond Elite Account": D("0.15")},
    "Gold Years Account": {"Gold Plus Account": D("0.5"), "Silver Account": D("0.6")},
    "Green Account": {"Gold Account": D("0.75"), "Silver Account": D("0.25")},
    "Green Fee-Free Account": {"Bronze Account": D("0.4"), "Gold Plus Account": D("0.35")},
    "Light Green Account": {"Platinum Account": D("0.65"), "Diamond Elite Account": D("0.2")},
    "Purple Account": {"Platinum Plus Account": D("0.3"), "Gold Account": D("0.1")},
}

# savings level: {credit card: bonus}. Only the highest bonus counts
# (bank_accounts_bank_accounts_(general)_045).
CARD_BONUS = {
    "Bronze Account": {"Platinum Rewards Card": D("0.55"), "Diamond Elite Card": D("0.15"),
                       "Bronze Rewards Card": D("0.1"), "Gold Rewards Card": D("0.25"),
                       "Green Rewards Card": D("0.2"), "Crypto-Cash Back Card": D("0.3")},
    "Silver Account": {"Silver Rewards Card": D("0.1"), "Gold Rewards Card": D("0.5"),
                       "EcoCard": D("2.2"), "Crypto-Cash Back Card": D("0.5"),
                       "Platinum Rewards Card": D("0.2"), "Diamond Elite Card": D("0.25")},
    "Silver Plus Account": {"Bronze Rewards Card": D("0.15"), "Silver Rewards Card": D("0.15"),
                            "Gold Rewards Card": D("0.2"), "Platinum Rewards Card": D("0.15"),
                            "Diamond Elite Card": D("0.4"), "EcoCard": D("0.45"),
                            "Green Rewards Card": D("0.1")},
    "Gold Account": {"Bronze Rewards Card": D("0.15"), "Silver Rewards Card": D("0.2"),
                     "Gold Rewards Card": D("0.025"), "Platinum Rewards Card": D("0.15"),
                     "Diamond Elite Card": D("0.3"), "EcoCard": D("0.6"),
                     "Green Rewards Card": D("0.35")},
    "Gold Plus Account": {"Bronze Rewards Card": D("0.15"), "Silver Rewards Card": D("0.1"),
                          "Gold Rewards Card": D("0.35"), "Platinum Rewards Card": D("0.2"),
                          "Diamond Elite Card": D("0.25"), "EcoCard": D("0.1"),
                          "Green Rewards Card": D("0.05"), "Crypto-Cash Back Card": D("0.3")},
    "Green Account": {"EcoCard": D("0.5"), "Silver Rewards Card": D("0.45"),
                      "Platinum Rewards Card": D("0.35"), "Diamond Elite Card": D("0.6"),
                      "Green Rewards Card": D("0.4")},
    "Platinum Account": {"Gold Rewards Card": D("0.15"), "Platinum Rewards Card": D("0.25"),
                         "Diamond Elite Card": D("0.35")},
    "Platinum Plus Account": {"Gold Rewards Card": D("0.1"), "Platinum Rewards Card": D("0.4"),
                              "Diamond Elite Card": D("0.6"), "EcoCard": D("0.05"),
                              "Crypto-Cash Back Card": D("0.25")},
    "Diamond Elite Account": {"Platinum Rewards Card": D("0.1"), "Diamond Elite Card": D("0.5"),
                              "Crypto-Cash Back Card": D("0.15")},
}
CARD_BONUS_DOCS = {
    "Bronze Account": ["savings_accounts_bronze_account_006", "savings_accounts_bronze_account_007"],
    "Silver Account": ["savings_accounts_silver_account_006", "savings_accounts_silver_account_009"],
    "Silver Plus Account": ["savings_accounts_silver_plus_account_009"],
    "Gold Account": ["savings_accounts_gold_account_014"],
    "Gold Plus Account": ["savings_accounts_gold_plus_account_009"],
    "Green Account": ["savings_accounts_green_account_(savings)_003"],
    "Platinum Account": ["savings_accounts_platinum_account_010"],
    "Platinum Plus Account": ["savings_accounts_platinum_plus_account_009"],
    "Diamond Elite Account": ["savings_accounts_diamond_elite_account_011"],
}

# The two Silver pages also mention a small relationship bonus, but they do not
# say exactly when it applies, so both readings are accepted. On a Gold Account
# the same 0.025% is the Gold Rewards Card bonus, which is already in CARD_BONUS.
RELATIONSHIP_BONUS = {
    "Silver Account": (D("0.025"), "savings_accounts_silver_account_002"),
    "Silver Plus Account": (D("0.025"), "savings_accounts_silver_plus_account_002"),
}

# --- ATM fees on checking accounts -----------------------------------------
# Each side is one of:
#   ("flat", fee)                   ("percent", rate, minimum, maximum)
#   ("tiers", [(up_to, fee), ...])  up_to None means no limit
# free = withdrawals each month before the fee starts.
ATM_FEES = {
    "Blue Account": {
        "home": ("percent", D(1), None, D("3.00")), "abroad": ("percent", D(3), D("5.00"), None),
        "docs": ["checking_accounts_blue_account_001", "checking_accounts_blue_account_012"]},
    "Bluest Account": {
        "home": ("flat", D("2.00")), "abroad": ("flat", D("0.00")), "rebate_cap": D(50),
        "docs": ["checking_accounts_bluest_account_010", "checking_accounts_bluest_account_003"]},
    "Dark Green Account": {
        "home": ("percent", D(1), D("1.50"), None), "abroad": ("percent", D("2.5"), None, D("6.00")),
        "docs": ["checking_accounts_dark_green_account_001", "checking_accounts_dark_green_account_002"]},
    "Evergreen Account": {
        "home": ("percent", D(1), None, D("2.50")), "abroad": ("percent", D(2), D("3.00"), None),
        "docs": ["checking_accounts_evergreen_account_008", "checking_accounts_evergreen_account_001"]},
    "Gold Years Account": {
        "home": ("flat", D("0.00")), "abroad": ("flat", D("3.50")), "abroad_waived_from": D(10000),
        "docs": ["checking_accounts_gold_years_account_002"]},
    "Green Account": {
        "home": ("flat", D("3.00")), "abroad": ("percent", D(3), D("5.00"), None),
        "docs": ["checking_accounts_green_account_(checking)_001", "checking_accounts_green_account_(checking)_012"]},
    "Green Fee-Free Account": {
        "home": ("flat", D("0.00")), "abroad": ("flat", D("0.00")),
        "docs": ["checking_accounts_green_fee-free_account_005"]},
    "Light Blue Account": {
        "home": ("flat", D("2.50")), "abroad": ("flat", D("4.00")), "free_home": 2, "free_abroad": 2,
        "docs": ["checking_accounts_light_blue_account_004", "checking_accounts_light_blue_account_006"]},
    "Light Green Account": {
        "home": ("flat", D("1.50")), "free_home": 4,
        "abroad": ("tiers", [(D(100), D("2.00")), (D(300), D("3.50")), (None, D("5.00"))]),
        "docs": ["checking_accounts_light_green_account_001", "checking_accounts_light_green_account_013"]},
    "Purple Account": {
        "home": ("flat", D("2.50")), "abroad": ("flat", D("0.00")), "rebate_cap": D(30),
        "docs": ["checking_accounts_purple_account_012", "checking_accounts_purple_account_001"]},
}

# --- Credit card retention offers ------------------------------------------
# Offer by tier: credit_cards_credit_card_account_logistics_003
# Cards in each tier: credit_cards_credit_cards_(general)_015
RETENTION_CREDIT = {"entry": D(5), "mid": D(20), "premium": D(50)}
CARD_TIER = {
    "Bronze Rewards Card": "entry", "EcoCard": "entry", "Business Bronze Rewards Card": "entry",
    "Crypto-Cash Back Card": "entry",
    "Silver Rewards Card": "mid", "Business Silver Rewards Card": "mid",
    "Green Rewards Card": "mid", "Silver Zoom Card": "mid",
    "Gold Rewards Card": "premium", "Business Gold Rewards Card": "premium",
    "Platinum Rewards Card": "premium", "Business Platinum Rewards Card": "premium",
    "Diamond Elite Card": "premium",
}

# --- Debit card dispute liability ------------------------------------------
# bank_accounts_bank_accounts_(general)_031. The limits are about unauthorised use.
LIABILITY_DOC = "bank_accounts_bank_accounts_(general)_031"
UNAUTHORISED = {"unauthorized_transaction", "card_present_fraud", "card_not_present_fraud"}

# Savings accounts: goodwill credits above this typically need a supervisor.
GOODWILL_LIMIT = D("25")  # bank_accounts_(general)_043
