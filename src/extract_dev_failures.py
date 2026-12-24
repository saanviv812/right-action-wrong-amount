"""Extract the 40 sampled Qwen 3.8 Max failed dev conversations for dual AI labelling.

Leakage guard: reads results/sealed_test_ids.json and refuses to process or
emit any sealed task ID. Uses Decimal for all monetary differences.
"""

from __future__ import annotations

import csv
import json
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEALED_FILE = ROOT / "results" / "sealed_test_ids.json"
MANIFEST_FILE = ROOT / "data" / "raw" / "qwen3-8-max" / "selected_40_manifest.json"
SIM_DIR = ROOT / "data" / "raw" / "qwen3-8-max" / "simulations"
OUT_JSON = ROOT / "data" / "dev_failures_40.json"
OUT_CSV = ROOT / "data" / "dev_failures_40.csv"
OUT_SUMMARY = ROOT / "results" / "dev_sampling_summary.json"

SCORES_CSV = ROOT / "reference" / "published_scores.csv"

# The published runs searched policies with three tools, not only KB_search.
SEARCH_TOOLS = {"KB_search", "KB_search_bm25", "KB_search_dense", "shell"}
SKIP_TOOLS = {"get_current_time"}

# Tools that change a balance. Other money fields (a disputed amount, a
# liability cap, a fee on an order) are recorded but do not move money at once.
MONEY_MOVING_TOOLS = (
    "apply_savings_account_credit",
    "apply_checking_account_credit",
    "apply_statement_credit",
    "pay_credit_card_from_checking",
    "transfer_funds_between_bank_accounts",
    "submit_transaction",
)
MONEY_ARG_KEYS = (
    "amount",
    "refund_amount",
    "credit_amount",
    "debit_amount",
    "interest_amount",
    "fee_amount",
    "waiver_amount",
    "bonus_amount",
    "cashback_amount",
    "rebate_amount",
    "principal",
    "balance",
    "_fee",
    "credit_limit",
)


def parse_decimal_money(value: object) -> Decimal | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float, Decimal)):
        try:
            return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        except InvalidOperation:
            return None
    if isinstance(value, str):
        cleaned = value.strip().replace("$", "").replace(",", "")
        try:
            return Decimal(cleaned).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        except InvalidOperation:
            return None
    return None


def parse_arguments(value: object) -> dict[str, object]:
    """Tool arguments arrive as a dict or as JSON text. Return a dict for both."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return {"raw": value}
    return value if isinstance(value, dict) else {}


def normalise(value: object) -> object:
    """Make 98, 98.0 and "98.00" equal, so spacing and number style never count as errors."""
    if isinstance(value, dict):
        return {k: normalise(v) for k, v in sorted(value.items())}
    if isinstance(value, list):
        return [normalise(v) for v in value]
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return format(Decimal(str(value)).normalize(), "f")
    return value


def same_call(a: dict[str, object], b: dict[str, object]) -> bool:
    return (
        a["tool"] == b["tool"]
        and a["requestor"] == b["requestor"]
        and normalise(a["arguments"]) == normalise(b["arguments"])
    )


def moves_money(tool: str) -> bool:
    return tool.removeprefix("discoverable:").startswith(MONEY_MOVING_TOOLS)


def unwrap_tool_call(name: str, args: object) -> tuple[str, dict[str, object]]:
    parsed_args = args if isinstance(args, dict) else {}
    if name == "call_discoverable_agent_tool":
        inner_name = str(parsed_args.get("agent_tool_name") or name)
        return f"discoverable:{inner_name}", parse_arguments(parsed_args.get("arguments"))
    if name == "call_discoverable_user_tool":
        inner_name = str(parsed_args.get("discoverable_tool_name") or name)
        return f"customer_ran:{inner_name}", parse_arguments(parsed_args.get("arguments"))
    if name == "unlock_discoverable_agent_tool":
        inner_name = str(parsed_args.get("agent_tool_name") or "")
        return f"unlock:{inner_name}", parsed_args
    if name == "give_discoverable_user_tool":
        inner_name = str(parsed_args.get("discoverable_tool_name") or name)
        return f"user_tool:{inner_name}", parse_arguments(parsed_args.get("arguments"))
    return name, parsed_args


def extract_money_fields(args: dict[str, object]) -> dict[str, str]:
    found: dict[str, str] = {}
    for k, v in args.items():
        if any(tok in k.lower() for tok in MONEY_ARG_KEYS):
            dec = parse_decimal_money(v)
            if dec is not None:
                found[k] = str(dec)
    return found


ENTITY_ID_KEYS = (
    "transaction_id",
    "bank_transaction_id",
    "account_id",
    "bank_account_id",
    "credit_card_id",
    "card_id",
    "debit_card_id",
    "order_id",
    "source_account_id",
    "destination_account_id",
)


def extract_entity_key(args: dict[str, object]) -> tuple[tuple[str, str], ...]:
    pairs: list[tuple[str, str]] = []
    for k in ENTITY_ID_KEYS:
        val = args.get(k)
        if val is not None and str(val).strip() != "":
            pairs.append((k, str(val).strip()))
    return tuple(pairs)


def compute_money_diffs(
    agent_actions: list[dict[str, object]],
    expected_actions: list[dict[str, object]],
) -> tuple[list[dict[str, object]], str | None]:
    """Match agent calls vs expected calls by tool name + entity ID first to prevent false diffs."""
    diffs: list[dict[str, object]] = []
    max_abs: Decimal | None = None

    agent_by_tool: dict[str, list[dict[str, object]]] = {}
    for act in agent_actions:
        agent_by_tool.setdefault(str(act["tool"]), []).append(act)

    used_indices: dict[str, set[int]] = {}
    for exp in expected_actions:
        tname = str(exp["tool"])
        exp_args = exp.get("arguments", {})
        exp_args_dict = exp_args if isinstance(exp_args, dict) else {}
        exp_money = extract_money_fields(exp_args_dict)
        if not exp_money:
            continue
        exp_entity = dict(extract_entity_key(exp_args_dict))
        candidates = agent_by_tool.get(tname, [])
        used = used_indices.setdefault(tname, set())

        # Prefer matching on shared entity IDs (e.g. transaction_id, account_id).
        matched_idx: int | None = None
        if exp_entity:
            for idx, cand in enumerate(candidates):
                if idx in used:
                    continue
                cand_args = cand.get("arguments", {})
                cand_entity = dict(extract_entity_key(cand_args if isinstance(cand_args, dict) else {}))
                if all(cand_entity.get(k) == v for k, v in exp_entity.items() if k in cand_entity) and any(
                    k in cand_entity for k in exp_entity
                ):
                    matched_idx = idx
                    break
        if matched_idx is None:
            # Only fall back to non-entity matching if expected call has NO entity ID keys.
            if exp_entity:
                continue
            for idx, cand in enumerate(candidates):
                if idx in used:
                    continue
                cand_money = extract_money_fields(cand.get("arguments", {}))  # type: ignore[arg-type]
                if any(k in cand_money for k in exp_money):
                    matched_idx = idx
                    break
        if matched_idx is None:
            continue

        cand = candidates[matched_idx]
        cand_money = extract_money_fields(cand.get("arguments", {}))  # type: ignore[arg-type]
        used.add(matched_idx)
        for key, exp_val_str in exp_money.items():
            if key not in cand_money:
                continue
            exp_val = Decimal(exp_val_str)
            agent_val = Decimal(cand_money[key])
            diff = (agent_val - exp_val).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            diffs.append(
                {
                    "tool": tname,
                    "moves_money": moves_money(tname),
                    "entity": exp_entity,
                    "arg": key,
                    "agent_value": str(agent_val),
                    "expected_value": str(exp_val),
                    "diff_agent_minus_expected": str(diff),
                    "abs_diff": str(abs(diff).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                }
            )
            if diff != Decimal("0.00"):
                abs_d = abs(diff).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                if max_abs is None or abs_d > max_abs:
                    max_abs = abs_d

    return diffs, (str(max_abs) if max_abs is not None else None)


def build_failure_record(sim: dict[str, object], entry: dict[str, object], sealed_ids: set[str]) -> dict[str, object]:
    task_id = str(sim["task_id"])
    if task_id in sealed_ids:
        raise ValueError(f"Leakage guard: refused to process sealed task {task_id}")

    reward_info = sim.get("reward_info") or {}
    if not isinstance(reward_info, dict):
        reward_info = {}
    reward = float(reward_info.get("reward") or 0.0)
    if reward >= 1.0 - 1e-9:
        raise ValueError(f"Expected failed simulation for {task_id}, got reward={reward}")

    messages = sim.get("messages") or []
    user_turns: list[str] = []
    final_assistant_msgs: list[str] = []
    agent_actions: list[dict[str, object]] = []
    customer_actions: list[dict[str, object]] = []
    search_ids: set[str] = set()
    kb_queries: list[str] = []
    tool_errors: list[str] = []
    transcript: list[dict[str, str]] = []

    for msg in messages:
        if not isinstance(msg, dict):
            continue
        role = str(msg.get("role") or "")
        content = str(msg.get("content") or "").strip()
        if role == "user":
            if content:
                user_turns.append(content)
                transcript.append({"role": "user", "text": content})
            for tc in msg.get("tool_calls") or []:
                unwrapped, inner_args = unwrap_tool_call(str(tc.get("name") or ""), tc.get("arguments") or {})
                customer_actions.append({"tool": unwrapped, "requestor": "user", "arguments": inner_args})
                transcript.append({"role": "customer_tool_call", "text": f"{unwrapped}({json.dumps(inner_args)})"})
        elif role == "assistant":
            if content:
                final_assistant_msgs.append(content)
                transcript.append({"role": "assistant", "text": content})
            for tc in msg.get("tool_calls") or []:
                if not isinstance(tc, dict):
                    continue
                tname = str(tc.get("name") or "")
                targs = tc.get("arguments") or {}
                if tname in SEARCH_TOOLS:
                    query = targs.get("query") or targs.get("command") or ""
                    kb_queries.append(str(query))
                    search_ids.add(str(tc.get("id")))
                    transcript.append({"role": "policy_search", "text": f"{tname}: {query}"})
                    continue
                if tname in SKIP_TOOLS:
                    continue
                unwrapped, inner_args = unwrap_tool_call(tname, targs)
                agent_actions.append({"tool": unwrapped, "requestor": "assistant", "arguments": inner_args})
                transcript.append(
                    {
                        "role": "tool_call",
                        "text": f"{unwrapped}({json.dumps(inner_args)})",
                    }
                )
        elif role == "tool" and content:
            is_search = str(msg.get("id")) in search_ids
            if is_search:
                docs = list(dict.fromkeys(re.findall(r"doc_[\w()\-]+", content)))
                transcript.append({"role": "policy_result", "text": ", ".join(docs[:12]) or content[:200]})
                continue
            transcript.append({"role": "tool_result", "text": content[:1500]})
            lower = content.lower()
            if lower.startswith("error") or "exception" in lower[:80] or "invalid" in lower[:80] or "not unlocked" in lower[:100]:
                tool_errors.append(content)

    expected_actions: list[dict[str, object]] = []
    action_checks = reward_info.get("action_checks") or []
    failed_action_checks: list[dict[str, object]] = []
    for chk in action_checks:
        if not isinstance(chk, dict):
            continue
        act = chk.get("action") or {}
        if not isinstance(act, dict):
            continue
        raw_name = str(act.get("name") or "")
        raw_args = act.get("arguments") or {}
        unwrapped, inner_args = unwrap_tool_call(raw_name, raw_args)
        item: dict[str, object] = {
            "tool": unwrapped,
            "requestor": act.get("requestor"),
            "arguments": inner_args,
            # The benchmark compares argument text, so a missing space counts as
            # a mismatch there. Keep its flag, but compare the parsed values here.
            "benchmark_flag": bool(chk.get("action_match")),
        }
        matched = any(same_call(item, done) for done in agent_actions + customer_actions)
        item["matched"] = matched
        expected_actions.append(item)
        if not matched:
            failed_action_checks.append(item)

    money_diffs, max_abs_money_diff = compute_money_diffs(agent_actions + customer_actions, expected_actions)

    db_check = reward_info.get("db_check") or {}
    db_match = db_check.get("db_match") if isinstance(db_check, dict) else None
    failed_nl = [
        str(a.get("nl_assertion") or "")[:200]
        for a in (reward_info.get("nl_assertions") or [])
        if isinstance(a, dict) and not a.get("met")
    ]
    failed_comm = [
        str(c.get("communicate_info") or "")[:160]
        for c in (reward_info.get("communicate_checks") or [])
        if isinstance(c, dict) and not c.get("met")
    ]
    failed_env = [
        str((e.get("env_assertion") or {}).get("func_name") or e)[:160]
        for e in (reward_info.get("env_assertions") or [])
        if isinstance(e, dict) and not e.get("met")
    ]

    return {
        "task_id": task_id,
        "sim_id": str(entry["sim_id"]),
        "try_index": int(entry["try_index"]),
        "termination_reason": str(sim.get("termination_reason") or ""),
        "reward": reward,
        "db_match": db_match,
        "request_summary": " | ".join(user_turns[:3]),
        "agent_last_reply": final_assistant_msgs[-1] if final_assistant_msgs else "",
        "kb_search_count": len(kb_queries),
        "kb_queries": kb_queries,
        "tool_error_count": len(tool_errors),
        "tool_errors": tool_errors,
        "agent_actions": agent_actions,
        "customer_actions": customer_actions,
        "expected_actions": expected_actions,
        "unmatched_expected_actions": failed_action_checks,
        "money_diffs": money_diffs,
        "max_abs_money_diff": max_abs_money_diff,
        "failed_nl_assertions": failed_nl[:6],
        "failed_communicate_checks": failed_comm[:6],
        "failed_env_assertions": failed_env[:6],
        "transcript": transcript,
    }


def money_not_in_reference(records: list[dict[str, object]]) -> dict[str, object]:
    """Money the agent moved with an account pairing the reference never uses."""
    found: dict[str, list[str]] = {}
    for record in records:
        expected = {(e["tool"], extract_entity_key(e["arguments"])) for e in record["expected_actions"]}  # type: ignore
        for act in record["agent_actions"]:  # type: ignore[attr-defined]
            amount = extract_money_fields(act["arguments"]).get("amount")
            if moves_money(act["tool"]) and amount and (act["tool"], extract_entity_key(act["arguments"])) not in expected:
                found.setdefault(str(record["task_id"]), []).append(amount)
    return found


def main() -> None:
    sealed_ids = set(json.loads(SEALED_FILE.read_text(encoding="utf-8"))["sealed_task_ids"])
    manifest = json.loads(MANIFEST_FILE.read_text(encoding="utf-8"))

    with SCORES_CSV.open(newline="", encoding="utf-8") as handle:
        ea = {row["task_id"]: int(row["expected_actions"]) for row in csv.DictReader(handle)}

    records: list[dict[str, object]] = []
    for entry in manifest:
        task_id = str(entry["task_id"])
        assert task_id not in sealed_ids, f"Leakage guard triggered on {task_id}"
        sim_path = SIM_DIR / f"{entry['sim_id']}.json"
        sim = json.loads(sim_path.read_text(encoding="utf-8"))
        records.append(build_failure_record(sim, entry, sealed_ids))

    assert len(records) == 40
    assert len({r["task_id"] for r in records}) == 40
    assert set(r["task_id"] for r in records).isdisjoint(sealed_ids)

    OUT_JSON.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")

    with OUT_CSV.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "task_id",
                "try_index",
                "db_match",
                "termination_reason",
                "kb_search_count",
                "tool_error_count",
                "unmatched_expected_count",
                "max_abs_money_diff",
                "request_summary",
                "agent_last_reply",
            ],
        )
        writer.writeheader()
        for r in records:
            writer.writerow(
                {
                    "task_id": r["task_id"],
                    "try_index": r["try_index"],
                    "db_match": r["db_match"],
                    "termination_reason": r["termination_reason"],
                    "kb_search_count": r["kb_search_count"],
                    "tool_error_count": r["tool_error_count"],
                    "unmatched_expected_count": len(r["unmatched_expected_actions"]),  # type: ignore[arg-type]
                    "max_abs_money_diff": r["max_abs_money_diff"] or "",
                    "request_summary": r["request_summary"],
                    "agent_last_reply": r["agent_last_reply"],
                }
            )

    summary = {
        "source_model": "Qwen 3.8 Max (Sierra 2026-08-04, alltools retrieval)",
        "sampled_count": len(records),
        "unique_tasks": len({r["task_id"] for r in records}),
        "seed": 42,
        "try_selection_rule": "earliest failed try (1 to 4) per task",
        "try_distribution": {str(i): sum(1 for r in records if r["try_index"] == i) for i in range(1, 5)},
        "db_mismatch_count": sum(1 for r in records if r["db_match"] is False),
        "with_numeric_money_diff_count": sum(1 for r in records if r["max_abs_money_diff"] is not None),
        "with_unmatched_expected_actions_count": sum(1 for r in records if len(r["unmatched_expected_actions"]) > 0),  # type: ignore[arg-type]
        "with_tool_errors_count": sum(1 for r in records if int(r["tool_error_count"]) > 0),  # type: ignore[arg-type]
        "money_moved_wrong_count": sum(
            1 for r in records
            if any(d["moves_money"] and d["abs_diff"] != "0.00" for d in r["money_diffs"])  # type: ignore[attr-defined]
        ),
        "money_moved_not_in_reference": money_not_in_reference(records),
        "unmatched_by_benchmark_text_compare_count": sum(
            1 for r in records if any(not a["benchmark_flag"] for a in r["expected_actions"])  # type: ignore[attr-defined]
        ),
        "with_policy_search_count": sum(1 for r in records if int(r["kb_search_count"]) > 0),  # type: ignore[call-overload]
        "ea_lt4_count": sum(1 for r in records if ea[str(r["task_id"])] < 4),
        "ea_ge4_count": sum(1 for r in records if ea[str(r["task_id"])] >= 4),
        "sealed_overlap_count": len({r["task_id"] for r in records} & sealed_ids),
    }
    OUT_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
