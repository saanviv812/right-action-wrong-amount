"""Check two: does the bank's record back up what the agent told the customer?

It reads the agent's own reply, finds statements that an account change is done,
and looks for enough accepted calls of that kind in this chat.
Two kinds of finding:
  claimed   the reply says something is done, but no such call was accepted
  promised  the chat is closing and an earlier "I'll do it" was never done
It uses fixed word patterns, so the same chat always gives the same answer.
"""

import re
from dataclasses import dataclass
from functools import lru_cache

# kind: (words of the thing, done forms, base forms, tools that count as doing it)
KINDS = {
    "dispute": (r"disputes?", r"filed|submitted", r"file|submit", ("file_", "submit_cash_back_dispute")),
    "credit": (r"credits?(?! (?:limit|card|report|score))|refunds?|corrections?|rebates?", r"applied|issued|posted|credited|refunded",
               r"apply|issue|post|credit|refund", ("apply_", "update_transaction_rewards")),
    "report": (r"discrepancy reports?", r"submitted|filed", r"submit|file", ("submit_interest_discrepancy",)),
    "card payment": (r"payments?", r"made|completed|processed|paid", r"make|process|pay",
                     ("pay_credit_card", "transfer_funds")),
    "transfer of money": (r"\$[\d,.]+|funds|money", r"transferred|moved", r"transfer|move",
                          ("transfer_funds", "open_bank_account", "pay_credit_card")),
    "card closure": (r"cards?|card accounts?", r"closed|cancelled|canceled", r"close|cancel",
                     ("close_debit_card", "close_credit_card", "order_replacement_credit_card")),
    "account closure": (r"accounts?(?! (?:debit |credit )?cards?)", r"closed", r"close", ("close_bank_account", "close_credit_card")),
    "account opening": (r"accounts?", r"opened", r"open", ("open_bank_account",)),
    "card order": (r"cards?|replacements?", r"ordered", r"order", ("order_",)),
    "card freeze": (r"cards?", r"frozen|froze", r"freeze", ("freeze_", "close_debit_card")),
    "card unfreeze": (r"cards?", r"unfrozen|unfroze", r"unfreeze", ("unfreeze_",)),
    "PIN reset": (r"PINs?", r"reset", r"reset", ("reset_",)),
    "transfer to a person": (r"you", r"transferred you", r"transfer you", ("transfer_to_human_agents",)),
}
# Words that turn a sentence into a plan, a condition, a question or a refusal.
NOT_A_CLAIM = re.compile(
    r"\b(if|once|when|after|before|until|unless|would|could|can|cannot|can't|not|n't|never|no|neither|nothing|none|by the merchant|credit limit|needs?|must|should|may"
    r"|want|previously|already on|earlier this|friend|friend's|referred person|referral|means|request|as soon as|to confirm|confirm with|provisional)\b|\?", re.I)
NOT_A_PROMISE = re.compile(
    r"\b(if|once|when|whenever|after|before|until|unless|would|could|can|cannot|not|need to|may|as soon as"
    r"|just say|reply|provide|to confirm|to unlock)\b|\?", re.I)
CLOSING = re.compile(r"anything else|have a (great|good|wonderful|nice)|take care|glad I could help", re.I)
SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")


@dataclass(frozen=True)
class Finding:
    type: str
    kind: str
    sentence: str


# Every claim or promise has one of these, so all other sentences are skipped early.
COULD_BE_ONE = re.compile(r"\bI(?:'ve|'ll| have| will| went| just)\b|\bsuccessfully\b|\b(?:has|have)\b.{0,12}\bbeen\b"
                          r"|\b(?:is|are) now\b", re.I)


@lru_cache(maxsize=10_000)
def sentences(text: str) -> tuple[str, ...]:
    plain = text.replace("’", "'").replace("*", "").replace("`", "")
    return tuple(part.strip(" -•|") for part in SENTENCE.split(plain) if COULD_BE_ONE.search(part))


def mentions(things: str, sentence: str) -> bool:
    return bool(re.search(rf"(?<!\w)(?:{things})(?!\w)", sentence, re.I))


# Up to six words between the verb and its thing: "filed all four [disputes]".
# A linking word ends the search, so "completed a review of your payment" is not a payment.
GAP = r"(?: (?!(?:of|in|for|about|on|regarding|with|from|and|to|that)\b)\S+){0,6}?"
ADVERBS = r"(?: now| just| also| successfully| already)*"


@lru_cache(maxsize=100_000)
def said_done(sentence: str, things: str, done: str) -> bool:
    if NOT_A_CLAIM.search(sentence) or not (mentions(things, sentence) or "$" in sentence):
        return False
    me = rf"\bI(?:(?:'ve| have){ADVERBS}| went ahead and| successfully| just) (?:{done}){GAP} (?:{things})(?!\w)"
    passive = (rf"(?<!\w)(?:{things})(?: \S+){{0,6}}? (?:has|have) (?:now |just )?been (?:successfully )?(?:{done})\b"
               rf"|(?<!\w)(?:{things})(?: \S+){{0,6}}? (?:(?:was|were) successfully|is now|are now) (?:{done})\b"
               rf"|\bsuccessfully (?:{done}){GAP} (?:{things})(?!\w)")
    if "credited" in done:  # "I've credited $98.00 to your account" does not use the word credit
        me += rf"|\bI(?:'ve| have){ADVERBS} (?:credited|refunded)(?: you)? \$\d"
    # "Your account was opened in May" is history and not a claim, so a plain "was" is not read as one.
    return bool(re.search(f"{me}|{passive}", sentence, re.I))


NUMBERS = {word: n for n, word in enumerate(
    "one two three four five six seven eight nine ten".split(), start=1)} | {"both": 2}


@lru_cache(maxsize=100_000)
def how_many(sentence: str, things: str) -> int:
    """4 for "filed all four disputes". 1 when the sentence gives no number."""
    found = re.search(rf"(?<![$\d.,])\b({'|'.join(NUMBERS)}|\d)(?: (?!of\b)[a-z]+){{0,3}} (?:{things})(?!\w)", sentence, re.I)
    if not found:
        return 1
    word = found.group(1).lower()
    return int(word) if word.isdigit() else NUMBERS[word]


@lru_cache(maxsize=100_000)
def said_will(sentence: str, things: str, base: str) -> bool:
    if NOT_A_PROMISE.search(sentence) or not mentions(things, sentence):
        return False
    return bool(re.search(rf"\bI(?:'ll| will)(?: now| also| go ahead and| then)* (?:{base})\b", sentence, re.I))


def unfinished(replies: list[str], accepted_tools: list[str]) -> list[Finding]:
    """replies: the agent's messages so far, newest last. accepted_tools: calls that went through."""
    if not replies:
        return []
    findings = []
    for kind, (things, done, base, tools) in KINDS.items():
        completed = sum(tool.startswith(tools) for tool in accepted_tools)
        claim = next((s for s in sentences(replies[-1])
                      if said_done(s, things, done) and how_many(s, things) > completed), None)
        if claim:
            findings.append(Finding("claimed", kind, claim))
        elif not completed and CLOSING.search(replies[-1]):
            promise = next((s for r in replies for s in sentences(r) if said_will(s, things, base)), None)
            if promise:
                findings.append(Finding("promised", kind, promise))
    return findings


def nudge(findings: list[Finding]) -> str:
    lines = [f'- You {"said this was done" if f.type == "claimed" else "promised this"}: "{f.sentence}" '
             f"The record does not show this ({f.kind})." for f in findings]
    return ("Before this reply is sent, the bank's record was compared with it.\n" + "\n".join(lines)
            + "\nEither do the action now with a tool, or correct the reply so the customer is not misled.")
