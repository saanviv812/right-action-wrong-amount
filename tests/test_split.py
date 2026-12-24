"""Tests for the leak-free sealed 20-request split."""

import json

from src.make_split import (
    MIN_EXPECTED_ACTIONS,
    RANDOM_SEED,
    SEALED_OUT,
    TEST_SIZE,
    build_split,
    load_score_rows,
)


def test_split_counts_disjoint_and_deterministic() -> None:
    rows = load_score_rows()
    sealed_a, dev_a = build_split(rows, MIN_EXPECTED_ACTIONS, TEST_SIZE, RANDOM_SEED)
    sealed_b, dev_b = build_split(rows, MIN_EXPECTED_ACTIONS, TEST_SIZE, RANDOM_SEED)

    assert sealed_a == sealed_b
    assert dev_a == dev_b

    sealed_ids = set(sealed_a["sealed_task_ids"])  # type: ignore[arg-type]
    dev_ids = set(dev_a["dev_task_ids"])  # type: ignore[arg-type]

    assert len(rows) == 97
    assert sealed_a["qualifying_tasks"] == 74
    assert len(sealed_ids) == 20
    assert len(dev_ids) == 77
    assert sealed_ids.isdisjoint(dev_ids)
    assert len(sealed_ids | dev_ids) == 97


def test_all_sealed_tasks_meet_min_expected_actions() -> None:
    rows = load_score_rows()
    action_counts = {r["task_id"]: int(r["expected_actions"]) for r in rows}
    sealed, dev = build_split(rows)

    for task_id in sealed["sealed_task_ids"]:  # type: ignore[union-attr]
        assert action_counts[task_id] >= MIN_EXPECTED_ACTIONS

    # Brief guarantees at least 43 dev tasks qualify for Qwen failure sampling.
    assert dev["qwen_failed_dev_task_count"] >= 43  # type: ignore[operator]


def test_saved_sealed_list_is_the_seeded_draw() -> None:
    sealed, _ = build_split(load_score_rows())
    assert json.loads(SEALED_OUT.read_text(encoding="utf-8")) == sealed
