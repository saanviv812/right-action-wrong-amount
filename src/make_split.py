"""Create the sealed 20-request test split from reference/published_scores.csv.

Leakage guard: reads ONLY task_id, expected_actions, and Qwen try pass/fail
columns from published_scores.csv. Never opens any task text or conversation.
"""

from __future__ import annotations

import csv
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCORES_CSV = ROOT / "reference" / "published_scores.csv"
SEALED_OUT = ROOT / "results" / "sealed_test_ids.json"
DEV_OUT = ROOT / "data" / "dev_task_ids.json"

MIN_EXPECTED_ACTIONS = 4
TEST_SIZE = 20
RANDOM_SEED = 42


def load_score_rows(csv_path: Path = SCORES_CSV) -> list[dict[str, str]]:
    with csv_path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def build_split(
    rows: list[dict[str, str]],
    min_expected_actions: int = MIN_EXPECTED_ACTIONS,
    test_size: int = TEST_SIZE,
    seed: int = RANDOM_SEED,
) -> tuple[dict[str, object], dict[str, object]]:
    task_ids = [r["task_id"] for r in rows]
    if len(task_ids) != len(set(task_ids)):
        raise ValueError("Duplicate task_id found in published_scores.csv")

    qualifying = sorted(
        r["task_id"]
        for r in rows
        if int(r["expected_actions"]) >= min_expected_actions
    )
    if len(qualifying) < test_size:
        raise ValueError(
            f"Need at least {test_size} qualifying tasks, found {len(qualifying)}"
        )

    rng = random.Random(seed)
    sealed_ids = sorted(rng.sample(qualifying, test_size))
    sealed_set = set(sealed_ids)
    dev_ids = sorted(r["task_id"] for r in rows if r["task_id"] not in sealed_set)

    qwen_dev_failed_tasks = sorted(
        r["task_id"]
        for r in rows
        if r["task_id"] not in sealed_set
        and any(int(r[f"Qwen 3.8 Max try {i}"]) == 0 for i in range(1, 5))
    )

    sealed_payload: dict[str, object] = {
        "source_file": "reference/published_scores.csv",
        "selection_rule": f"expected_actions >= {min_expected_actions}",
        "total_tasks": len(rows),
        "qualifying_tasks": len(qualifying),
        "seed": seed,
        "sealed_count": len(sealed_ids),
        "sealed_task_ids": sealed_ids,
    }
    dev_payload: dict[str, object] = {
        "source_file": "reference/published_scores.csv",
        "seed": seed,
        "dev_count": len(dev_ids),
        "dev_task_ids": dev_ids,
        "qwen_failed_dev_task_count": len(qwen_dev_failed_tasks),
        "qwen_failed_dev_task_ids": qwen_dev_failed_tasks,
    }
    return sealed_payload, dev_payload


def main() -> None:
    rows = load_score_rows()
    sealed_payload, dev_payload = build_split(rows)

    if SEALED_OUT.exists() and json.loads(SEALED_OUT.read_text(encoding="utf-8")) != sealed_payload:
        raise SystemExit("Refusing to overwrite: the saved sealed list is different from this draw.")

    SEALED_OUT.parent.mkdir(parents=True, exist_ok=True)
    DEV_OUT.parent.mkdir(parents=True, exist_ok=True)
    SEALED_OUT.write_text(json.dumps(sealed_payload, indent=2) + "\n", encoding="utf-8")
    DEV_OUT.write_text(json.dumps(dev_payload, indent=2) + "\n", encoding="utf-8")

    print(
        f"Total tasks: {sealed_payload['total_tasks']} | "
        f"Qualifying (expected_actions >= {MIN_EXPECTED_ACTIONS}): {sealed_payload['qualifying_tasks']} | "
        f"Sealed: {sealed_payload['sealed_count']} | "
        f"Dev: {dev_payload['dev_count']} | "
        f"Dev tasks with >=1 Qwen failure (tries 1-4): {dev_payload['qwen_failed_dev_task_count']}"
    )


if __name__ == "__main__":
    main()
