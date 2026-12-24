"""Unit tests for Cohen's kappa, validation, and tie-break resolution."""

import pytest

from src.compute_label_agreement import (
    cohens_kappa,
    resolve_labels,
    summarize_agreement,
    summarize_money_diffs,
    validate_label_list,
    wilson_95,
)


def test_cohens_kappa_perfect_and_partial() -> None:
    assert cohens_kappa(["a", "a", "b", "b"], ["a", "a", "b", "b"]) == pytest.approx(1.0)
    # 2/4 agreed, expected = 0.5*0.5 + 0.5*0.5 = 0.5 -> kappa = 0.0
    assert cohens_kappa(["a", "a", "b", "b"], ["a", "b", "a", "b"]) == pytest.approx(0.0)


def test_resolve_labels_majority_and_three_way_split() -> None:
    run_a = {
        "t1": {"task_id": "t1", "try_index": 1, "label": "right_action_wrong_amount", "all_causes": ["right_action_wrong_amount"], "proof": "a", "confidence": "high"},
        "t2": {"task_id": "t2", "try_index": 1, "label": "missed_or_unfinished_step", "all_causes": ["missed_or_unfinished_step"], "proof": "a", "confidence": "high"},
        "t3": {"task_id": "t3", "try_index": 2, "label": "wrong_action_or_policy_violation", "all_causes": ["wrong_action_or_policy_violation"], "proof": "a", "confidence": "medium"},
    }
    run_b = {
        "t1": {"task_id": "t1", "try_index": 1, "label": "right_action_wrong_amount", "all_causes": ["right_action_wrong_amount"], "proof": "b", "confidence": "high"},
        "t2": {"task_id": "t2", "try_index": 1, "label": "retrieval_or_tool_error", "all_causes": ["retrieval_or_tool_error"], "proof": "b", "confidence": "medium"},
        "t3": {"task_id": "t3", "try_index": 2, "label": "missed_or_unfinished_step", "all_causes": ["missed_or_unfinished_step"], "proof": "b", "confidence": "medium"},
    }
    run_c = {
        "t2": {"task_id": "t2", "try_index": 1, "label": "missed_or_unfinished_step", "all_causes": ["missed_or_unfinished_step"], "proof": "c", "confidence": "high"},
        "t3": {"task_id": "t3", "try_index": 2, "label": "retrieval_or_tool_error", "all_causes": ["retrieval_or_tool_error"], "proof": "c", "confidence": "low"},
    }

    ag = summarize_agreement(run_a, run_b)
    assert ag["agreed_count"] == 1
    assert ag["disagreed_count"] == 2

    resolved, splits = resolve_labels(run_a, run_b, run_c)
    by_id = {r["task_id"]: r for r in resolved}
    assert splits == 1
    assert by_id["t1"]["final_label"] == "right_action_wrong_amount"
    assert by_id["t2"]["final_label"] == "missed_or_unfinished_step"
    assert by_id["t3"]["final_label"] == "unclear"


def test_validate_label_list_rejects_bad_label() -> None:
    bad = [{"task_id": "t1", "try_index": 1, "label": "not_a_label", "all_causes": ["not_a_label"], "proof": "x", "confidence": "high"}]
    with pytest.raises(ValueError, match="invalid label"):
        validate_label_list(bad, {"t1"}, "test")


def test_summarize_money_diffs_decimal_exact() -> None:
    examples = [
        {"task_id": "t1", "max_abs_money_diff": "0.10"},
        {"task_id": "t2", "max_abs_money_diff": "0.20"},
        {"task_id": "t3", "max_abs_money_diff": None},
    ]
    resolved = [{"task_id": "t1"}, {"task_id": "t2"}, {"task_id": "t3"}]
    summary = summarize_money_diffs(examples, resolved)
    assert summary["items_with_numeric_diff"] == 2
    assert summary["total_abs_diff"] == "0.30"
    assert summary["median_abs_diff"] == "0.15"


def test_wilson_range_matches_known_value() -> None:
    assert wilson_95(20, 40) == [0.352, 0.648]
