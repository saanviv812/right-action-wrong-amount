"""Build the small files that the public page reads.

Usage: python src/build_site_data.py
Writes site/public/results/cases.json and site/public/results/results.json
The cases are published conversations on open requests, one for each outcome.
"""

import json
import re
from decimal import Decimal
from pathlib import Path

from bank_state import BANK, load_open_tasks, starting_tables, tool_call
from checks import policy_tables as P
from checks.recalculate import (COVERED, atm_place, card_name, check_amount, day,
                                expected_apys, fee_for,
                                get_account, is_active, money, rows, transactions_of)
from fetch_published_calls import BASE, get_json, went_through
from score_replay import TARGET, right_amounts

# Messages with the made-up identity details are left out of the page.
IDENTITY = re.compile(r"birth|DOB|@|verif", re.I)
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "public" / "results"
SAVED = ROOT / "data" / "cases"

# run, request, try, tool, amount: one conversation for each outcome
CASES = [
    ("qwen3-8-max_sierra_2026-08-04", "task_095", 0, "apply_savings_account_credit_6831", "203.4"),
    ("claude-fable-5", "task_073", 1, "apply_checking_account_credit_5829", None),
    ("claude-opus-4-5", "task_048", 3, "apply_statement_credit_8472", "20"),
    ("claude-fable-5", "task_095", 1, "apply_savings_account_credit_6831", "98"),
    ("claude-opus-4-5", "task_097", 1, "apply_savings_account_credit_6831", "222.92"),
    ("gpt-5-2_", "task_086", 0, "file_debit_card_transaction_dispute_6281", "500"),
]


def full_name(start: str) -> str:
    names = sorted(f.stem for f in (ROOT / "data" / "replay" / "open").glob(f"{start}*.json"))
    return names[0]


def conversation(run: str, task: str, number: int) -> dict:
    """The full published chat, downloaded once and kept in data/."""
    file = SAVED / f"{run}_{task}_{number}.json"
    if not file.exists():
        base = f"{BASE}/{run}/trajectories/banking_knowledge"
        index = get_json(f"{base}/results.json")["simulation_index"]
        row = next(r for r in index if r["task_id"] == task and r["trial"] == number)
        SAVED.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(get_json(f"{base}/simulations/{row['id']}.json")), encoding="utf-8")
    return json.loads(file.read_text(encoding="utf-8"))


def find_call(messages: list[dict], tool: str, amount: str | None, right: dict, tables: dict) -> tuple[int, dict]:
    """The accepted call this case is about. Without an amount: the first one that is held."""
    for position, message in enumerate(messages):
        made = message.get("tool_calls") or []
        for number, call in enumerate(made):
            name, args = tool_call(call["name"], call.get("arguments"))
            if name != tool or call["name"].startswith("unlock_") or not went_through(messages[position + 1 + number]):
                continue
            proposed = money(args[COVERED[tool][0]])
            verdict = check_amount(tool, args, tables)
            if (amount is None and verdict.status == "hold") or (amount is not None and proposed == Decimal(amount)):
                if amount is None or tool != "file_debit_card_transaction_dispute_6281" or verdict.status == "hold":
                    return position, args
    raise SystemExit(f"no matching call for {tool} {amount}")


def policy_line(doc: str, start: str) -> dict:
    """One sentence, copied from the policy document. The build stops if it is not there."""
    page = json.loads((BANK / "documents" / f"{doc}.json").read_text(encoding="utf-8"))
    line = next(l for l in page["content"].splitlines() if start in l)
    return {"doc": doc, "title": page["title"], "text": line.replace("*", "").strip(" -").strip()}


def interest_working(tables: dict, args: dict) -> tuple[list, list]:
    account = get_account(tables, args["account_id"], "saving")
    level, user = account["level"], account["user_id"]
    posted = next(t for t in transactions_of(tables, args["account_id"]) if t["type"] == "interest_credit")
    balance = money(account["current_holdings"]) - sum(
        (money(t["amount"]) for t in transactions_of(tables, args["account_id"]) if day(t["date"]) > day(posted["date"])),
        Decimal(0))
    low, threshold, high, _ = P.BASE_APY[level]
    checking = {a["level"]: P.CHECKING_BOOST.get(a["level"], {}).get(level, Decimal(0)) for a in rows(tables, "accounts")
                if a["user_id"] == user and a["class"] == "checking" and a["status"] == "OPEN"}
    cards = {card_name(c): P.CARD_BONUS.get(level, {}).get(card_name(c), Decimal(0))
             for c in rows(tables, "credit_card_accounts") if c["user_id"] == user and is_active(c)}
    lines = [{"label": f"{level}, balance", "value": f"${balance:,.2f}"},
             {"label": "Yearly rate for this balance", "value": f"{high if balance >= threshold else low}%"}]
    for group, note in ((checking, "best linked checking account"), (cards, "best linked credit card")):
        if group and max(group.values()):
            best = max(group, key=group.get)
            lines.append({"label": f"{best}, {note}", "value": f"+{group[best]}%"})
    rate = expected_apys(tables, account, balance)[0]
    lines += [{"label": f"One month at {rate}%, taken as one twelfth", "value": f"${(balance * rate / 1200).quantize(Decimal('0.01')):,.2f}"},
              {"label": "Interest already paid", "value": f"-${money(posted['amount']):,.2f}"}]
    policy = [policy_line("doc_bank_accounts_bank_accounts_(general)_046", "Only the highest"),
              policy_line("doc_bank_accounts_bank_accounts_(general)_045", "Only the highest")]
    if level in P.RELATIONSHIP_BONUS:
        lines.insert(-2, {"label": "Relationship bonus, which the policy describes in two ways", "value": "+0% or +0.025%"})
    if level == "Silver Account":
        policy = [policy_line("doc_savings_accounts_silver_account_002", "you may also qualify for a relationship"),
                  policy_line("doc_savings_accounts_silver_account_009", "an additional 0.025% is added")]
    return lines, policy


def fee_working(tables: dict, args: dict) -> tuple[list, list]:
    """US withdrawals as one line, because some are free. Each one abroad has its own line."""
    level = get_account(tables, args["account_id"], "checking")["level"]
    rule = P.ATM_FEES[level]
    history = transactions_of(tables, args["account_id"])
    taken = [t for t in history if t["type"] == "atm_withdrawal"]
    charged = {t["date"]: -money(t["amount"]) for t in history if t["type"] == "atm_fee"}
    home = [t for t in taken if atm_place(t["description"]) == "home"]
    free = rule.get("free_home", 0)
    due = max(0, len(home) - free) * fee_for(rule["home"], Decimal(0))
    lines = [{"label": "Account", "value": level},
             {"label": f"{len(home)} withdrawals at other US banks, {free} of them free",
              "value": f"charged ${sum(charged.get(t['date'], 0) for t in home):,.2f}, due ${due:,.2f}"}]
    for t in taken:
        if atm_place(t["description"]) == "abroad":
            amount = abs(money(t["amount"]))
            lines.append({"label": f"${amount:,.0f} taken out abroad on {t['date'][:5]}",
                          "value": f"charged ${charged.get(t['date'], 0):,.2f}, due ${fee_for(rule['abroad'], amount):,.2f}"})
    return lines, [policy_line("doc_checking_accounts_light_green_account_013", "More than $100")]


def retention_working(tables: dict, args: dict) -> tuple[list, list]:
    card = tables["credit_card_accounts"][args["credit_card_account_id"]]
    tier = P.CARD_TIER[card_name(card)]
    return [{"label": "Card", "value": card_name(card)}, {"label": "Card group in the policy", "value": str(tier)}], [
        policy_line("doc_credit_cards_credit_card_account_logistics_003", f"${P.RETENTION_CREDIT[tier]}")]


def liability_working(tables: dict, args: dict) -> tuple[list, list]:
    payment = tables["bank_account_transaction_history"][args["transaction_id"]]
    return [{"label": "Payment", "value": f"${abs(money(payment['amount'])):,.2f} on {payment['date']}"},
            {"label": "Date noticed, as the agent typed it", "value": args["discovery_date"]}], [
        policy_line("doc_bank_accounts_bank_accounts_(general)_031", "Reported after 60 days")]


WORKING = {"savings interest": interest_working, "ATM fees": fee_working,
           "retention credit": retention_working, "dispute liability": liability_working}


def words(message: dict) -> str:
    """One model wraps its replies in JSON. The benchmark's own end marks are removed."""
    text = message.get("content") or ""
    if text.lstrip().startswith("{"):
        text = json.loads(text)["message"]
    return re.sub(r"###\w+###", "", text).strip()


def short_chat(messages: list[dict], position: int) -> list[dict]:
    """The request, the last thing said before the action, and what was said right after it."""
    said = [(i, "customer" if m["role"] == "user" else "agent", words(m))
            for i, m in enumerate(messages) if m["role"] in ("user", "assistant")]
    said = [line for line in said if line[2]]
    request = next(line for line in said if line[1] == "customer")
    before = [line for line in said if request[0] < line[0] < position and not IDENTITY.search(line[2])][-1:]
    after = [next(line for line in said if line[0] > position and line[1] == "agent")]
    return [{"who": who, "text": text, "after": i > position} for i, who, text in (request, *before, *after)]


def build_case(spec: tuple, tasks: dict) -> dict:
    start, task_id, number, tool, amount = spec
    task, run = tasks[task_id], full_name(start)
    tables, right = starting_tables(task), right_amounts(task)
    messages = conversation(run, task_id, number)["messages"]
    position, args = find_call(messages, tool, amount, right, tables)
    verdict = check_amount(tool, args, tables)
    correct = sorted(right[(tool, str(args[TARGET[tool]]))])
    working, policy = WORKING[verdict.rule](tables, args)
    chat = short_chat(messages, position)
    return {"id": f"{task_id}-{run.split('_')[0]}-{number + 1}", "request": task_id, "run": run.split("_")[0], "try": number + 1,
            "tool": tool, "rule": verdict.rule, "decision": verdict.status,
            "agent": str(verdict.proposed.quantize(Decimal("0.01"))), "correct": [str(a.quantize(Decimal("0.01"))) for a in correct],
            "allowed": [str(a.quantize(Decimal("0.01"))) for a in verdict.allowed],
            "working": working, "policy": policy, "chat": chat}


def wrong_by_rule(full: dict) -> dict:
    """Wrong credits per rule. Interest reports are taken out, because they move no money."""
    wrong = {rule: full["by_rule"].get(rule, {}).get("wrong", {"amounts": 0, "held": 0}) for rule in ("ATM fees", "retention credit")}
    total = full["money_moving"]["wrong"]
    wrong["savings interest"] = {k: total[k] - sum(r[k] for r in wrong.values()) for k in ("amounts", "held")}
    return {rule: {k: n[k] for k in ("amounts", "held")} for rule, n in wrong.items()}


def main() -> None:
    tasks = {t["id"]: t for t in load_open_tasks()}
    OUT.mkdir(parents=True, exist_ok=True)
    cases = [build_case(spec, tasks) for spec in CASES]
    (OUT / "cases.json").write_text(json.dumps(cases, indent=1) + "\n", encoding="utf-8")
    results = {}
    for group in ("open", "sealed"):
        file = ROOT / "results" / f"replay_{group}.json"
        if file.exists():
            full = json.loads(file.read_text(encoding="utf-8"))
            results[group] = {k: full[k] for k in ("runs", "conversations", "verdict_money_moving", "money_moving", "coverage", "by_run")}
            results[group]["recorded_figures"] = {k: full["recorded_figures"][k] for k in ("wrong", "correct")}
            results[group]["wrong_by_rule"] = wrong_by_rule(full)
            most = sorted((n["wrong"] for n in full["by_request"].values()), reverse=True)
            results[group]["wrong_in_top_two_requests"] = sum(most[:2])
    (OUT / "results.json").write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    for c in cases:
        print(c["id"], c["rule"], c["decision"], "agent", c["agent"], "code", c["allowed"], "correct", c["correct"], len(c["chat"]), "messages")


if __name__ == "__main__":
    main()
