"""Unit tests for dev failure extraction and leakage guard."""

from decimal import Decimal
import json
from pathlib import Path

import pytest

from src.extract_dev_failures import (
    build_failure_record,
    compute_money_diffs,
    moves_money,
    parse_decimal_money,
)

ROOT = Path(__file__).resolve().parent.parent


def test_parse_decimal_money_exact() -> None:
    assert parse_decimal_money("$14.50") == Decimal("14.50")
    assert parse_decimal_money(203.4) == Decimal("203.40")
    assert parse_decimal_money("1,250.005") == Decimal("1250.01")
    assert parse_decimal_money(True) is None
    assert parse_decimal_money("not-money") is None


def test_compute_money_diffs_matches_discoverable_tool() -> None:
    agent = [{"tool": "discoverable:issue_refund", "arguments": {"amount": 14.0}}]
    exp = [{"tool": "discoverable:issue_refund", "arguments": {"amount": 14.5}}]
    diffs, max_abs = compute_money_diffs(agent, exp)
    assert len(diffs) == 1
    assert diffs[0]["diff_agent_minus_expected"] == "-0.50"
    assert max_abs == "0.50"


def test_compute_money_diffs_does_not_cross_match_wrong_transaction() -> None:
    agent = [{"tool": "discoverable:file_debit_dispute", "arguments": {"transaction_id": "t2", "disputed_amount": 14.99}}]
    exp = [
        {"tool": "discoverable:file_debit_dispute", "arguments": {"transaction_id": "t1", "disputed_amount": 89.99}},
        {"tool": "discoverable:file_debit_dispute", "arguments": {"transaction_id": "t2", "disputed_amount": 14.99}},
    ]
    diffs, max_abs = compute_money_diffs(agent, exp)
    assert len(diffs) == 1
    assert diffs[0]["entity"] == {"transaction_id": "t2"}
    assert diffs[0]["diff_agent_minus_expected"] == "0.00"
    assert max_abs is None


def test_build_failure_record_blocks_sealed_task() -> None:
    sim = {"task_id": "task_001", "reward_info": {"reward": 0.0}, "messages": []}
    with pytest.raises(ValueError, match="Leakage guard"):
        build_failure_record(sim, {"sim_id": "x", "try_index": 1}, {"task_001"})


def test_extracted_40_disjoint_from_sealed() -> None:
    sealed_path = ROOT / "results" / "sealed_test_ids.json"
    dev40_path = ROOT / "data" / "dev_failures_40.json"
    if not dev40_path.exists():
        pytest.skip("dev_failures_40.json not generated yet")
    sealed_ids = set(json.loads(sealed_path.read_text(encoding="utf-8"))["sealed_task_ids"])
    dev40 = json.loads(dev40_path.read_text(encoding="utf-8"))
    assert len(dev40) == 40
    assert len({r["task_id"] for r in dev40}) == 40
    assert {r["task_id"] for r in dev40}.isdisjoint(sealed_ids)
    assert all(float(r["reward"]) < 1.0 - 1e-9 for r in dev40)


def test_spacing_search_tools_and_customer_actions_are_read_correctly() -> None:
    """Three faults found on 24 December: text comparison, missed searches, missed customer actions."""
    sim = {
        "task_id": "task_x",
        "messages": [
            {"role": "assistant", "tool_calls": [{"id": "s1", "name": "KB_search_bm25", "arguments": {"query": "fees"}}]},
            {"role": "tool", "id": "s1", "content": "ID: doc_fees_001"},
            {"role": "assistant", "tool_calls": [{"id": "c1", "name": "call_discoverable_agent_tool", "arguments": {
                "agent_tool_name": "apply_statement_credit_8472", "arguments": '{"amount":14.50}'}}]},
            {"role": "user", "tool_calls": [{"id": "u1", "name": "apply_for_credit_card", "arguments": {"card_type": "A"}}]},
        ],
        "reward_info": {"reward": 0.0, "action_checks": [
            {"action_match": False, "action": {"requestor": "assistant", "name": "call_discoverable_agent_tool",
             "arguments": {"agent_tool_name": "apply_statement_credit_8472", "arguments": '{"amount": 14.5}'}}},
            {"action_match": True, "action": {"requestor": "user", "name": "apply_for_credit_card", "arguments": {"card_type": "A"}}},
        ]},
    }
    rec = build_failure_record(sim, {"sim_id": "x", "try_index": 1}, set())
    assert rec["kb_search_count"] == 1
    assert rec["unmatched_expected_actions"] == []


def test_only_balance_changes_count_as_money_moved() -> None:
    assert moves_money("discoverable:apply_savings_account_credit_6831")
    assert not moves_money("discoverable:file_debit_card_transaction_dispute_6281")


def test_transfers_are_compared_with_the_same_pair_of_accounts() -> None:
    def transfer(to: str, amount: float) -> dict[str, object]:
        return {"tool": "transfer", "arguments": {
            "source_account_id": "a", "destination_account_id": to, "amount": amount}}

    diffs, max_abs = compute_money_diffs([transfer("c", 2500)], [transfer("b", 150), transfer("c", 2500)])
    assert len(diffs) == 1 and max_abs is None
