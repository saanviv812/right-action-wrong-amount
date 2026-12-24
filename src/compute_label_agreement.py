"""Compute dual-labeller agreement, Cohen's kappa, and final tie-broken labels.

Pure Python (standard library only) so unit tests run with zero external keys.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
from collections import Counter
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RESULTS_DIR = ROOT / "results"

VALID_LABELS = (
    "right_action_wrong_amount",
    "right_action_wrong_other_detail",
    "missed_or_unfinished_step",
    "wrong_action_or_policy_violation",
    "retrieval_or_tool_error",
    "unclear",
)
VALID_CONFIDENCE = ("high", "medium", "low")


def validate_label_list(items: list[dict[str, object]], expected_ids: set[str], name: str) -> dict[str, dict[str, object]]:
    by_id: dict[str, dict[str, object]] = {}
    for row in items:
        task_id = str(row["task_id"])
        label = str(row["label"])
        conf = str(row["confidence"])
        proof = str(row["proof"]).strip()
        if label not in VALID_LABELS:
            raise ValueError(f"{name} has invalid label '{label}' for {task_id}")
        if conf not in VALID_CONFIDENCE:
            raise ValueError(f"{name} has invalid confidence '{conf}' for {task_id}")
        causes = row["all_causes"]
        if not isinstance(causes, list) or label not in causes or not set(causes) <= set(VALID_LABELS):
            raise ValueError(f"{name} has invalid all_causes for {task_id}")
        if not proof:
            raise ValueError(f"{name} has empty proof for {task_id}")
        if task_id in by_id:
            raise ValueError(f"{name} has duplicate task_id {task_id}")
        by_id[task_id] = row

    found_ids = set(by_id.keys())
    if found_ids != expected_ids:
        missing = sorted(expected_ids - found_ids)
        extra = sorted(found_ids - expected_ids)
        raise ValueError(f"{name} task_id mismatch. missing={missing[:5]} extra={extra[:5]}")
    return by_id


def cohens_kappa(labels_a: list[str], labels_b: list[str]) -> float:
    """Compute unweighted Cohen's kappa for two aligned label lists."""
    if len(labels_a) != len(labels_b):
        raise ValueError("Label lists must have equal length")
    n = len(labels_a)
    if n == 0:
        raise ValueError("Cannot compute Cohen's kappa on empty lists")

    observed = sum(1 for a, b in zip(labels_a, labels_b) if a == b) / n
    counts_a = Counter(labels_a)
    counts_b = Counter(labels_b)
    categories = set(counts_a.keys()) | set(counts_b.keys())
    expected = sum((counts_a[c] / n) * (counts_b[c] / n) for c in categories)

    if abs(1.0 - expected) < 1e-12:
        return 1.0 if abs(observed - 1.0) < 1e-12 else 0.0
    return (observed - expected) / (1.0 - expected)


def wilson_95(count: int, total: int) -> list[float]:
    """95% range for a share (Wilson method), which behaves well with small samples."""
    z = 1.959964
    p = count / total
    centre = (p + z * z / (2 * total)) / (1 + z * z / total)
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return [round(centre - half, 3), round(centre + half, 3)]


def load_failure_weights() -> dict[str, tuple[int, int]]:
    """For each request: expected actions, and how many of its 4 Qwen tries failed."""
    with (ROOT / "reference" / "published_scores.csv").open(newline="", encoding="utf-8") as handle:
        return {
            r["task_id"]: (int(r["expected_actions"]), sum(r[f"Qwen 3.8 Max try {i}"] == "0" for i in range(1, 5)))
            for r in csv.DictReader(handle)
        }


def load_run(run: str) -> list[dict[str, object]]:
    """Each run was written as two batch files of 20 examples."""
    rows: list[dict[str, object]] = []
    for batch in (1, 2):
        path = DATA_DIR / f"labels_run_{run}_batch_{batch}.json"
        rows += json.loads(path.read_text(encoding="utf-8"))
    return rows


def count_any_cause(run: dict[str, dict[str, object]]) -> dict[str, int]:
    """In how many conversations each cause appears at all, not only as the first cause."""
    return dict(sorted(Counter(c for row in run.values() for c in set(row["all_causes"])).items()))  # type: ignore[call-overload]


def summarize_agreement(
    run_a: dict[str, dict[str, object]],
    run_b: dict[str, dict[str, object]],
) -> dict[str, object]:
    ordered_ids = sorted(run_a.keys())
    labels_a = [str(run_a[t]["label"]) for t in ordered_ids]
    labels_b = [str(run_b[t]["label"]) for t in ordered_ids]

    agreed_ids = [t for t in ordered_ids if run_a[t]["label"] == run_b[t]["label"]]
    disagreed_ids = [t for t in ordered_ids if run_a[t]["label"] != run_b[t]["label"]]
    n = len(ordered_ids)
    kappa = cohens_kappa(labels_a, labels_b)

    return {
        "total_items": n,
        "agreed_count": len(agreed_ids),
        "disagreed_count": len(disagreed_ids),
        "raw_agreement_rate": round(len(agreed_ids) / n, 4) if n else 0.0,
        "cohens_kappa": round(kappa, 4),
        "disagreed_task_ids": disagreed_ids,
        "run_a_counts": dict(sorted(Counter(labels_a).items())),
        "run_b_counts": dict(sorted(Counter(labels_b).items())),
        "run_a_any_cause_counts": count_any_cause(run_a),
        "run_b_any_cause_counts": count_any_cause(run_b),
        "pairs_a_then_b": {f"{a} | {b}": n for (a, b), n in sorted(Counter(zip(labels_a, labels_b)).items())},
    }


def resolve_labels(
    run_a: dict[str, dict[str, object]],
    run_b: dict[str, dict[str, object]],
    run_c: dict[str, dict[str, object]] | None = None,
) -> tuple[list[dict[str, object]], int]:
    """Resolve final label via 2-of-3 majority; 3-way split becomes 'unclear'."""
    resolved: list[dict[str, object]] = []
    three_way_splits = 0

    for task_id in sorted(run_a.keys()):
        la = str(run_a[task_id]["label"])
        lb = str(run_b[task_id]["label"])
        if la == lb:
            resolved.append(
                {
                    "task_id": task_id,
                    "try_index": run_a[task_id]["try_index"],
                    "final_label": la,
                    "resolution": "ab_agreed",
                    "run_a": la,
                    "run_b": lb,
                    "run_c": None,
                    "proof": run_a[task_id]["proof"],
                    "confidence": run_a[task_id]["confidence"],
                }
            )
            continue

        if run_c is None or task_id not in run_c:
            raise ValueError(f"Missing Run C tie-break label for disagreed task {task_id}")
        lc = str(run_c[task_id]["label"])
        if lc == la:
            final_label = la
            resolution = "tiebreak_ac"
            proof = run_c[task_id]["proof"]
            conf = run_c[task_id]["confidence"]
        elif lc == lb:
            final_label = lb
            resolution = "tiebreak_bc"
            proof = run_c[task_id]["proof"]
            conf = run_c[task_id]["confidence"]
        else:
            final_label = "unclear"
            resolution = "three_way_disagreement"
            three_way_splits += 1
            proof = f"Three-way disagreement across independent AI runs (A={la}, B={lb}, C={lc})."
            conf = "low"

        resolved.append(
            {
                "task_id": task_id,
                "try_index": run_a[task_id]["try_index"],
                "final_label": final_label,
                "resolution": resolution,
                "run_a": la,
                "run_b": lb,
                "run_c": lc,
                "proof": proof,
                "confidence": conf,
            }
        )

    return resolved, three_way_splits


def summarize_money_diffs(dev_examples: list[dict[str, object]], resolved: list[dict[str, object]]) -> dict[str, object]:
    """Summarize exact Decimal absolute dollar differences on money-error items."""
    by_id = {str(x["task_id"]): x for x in dev_examples}
    diffs: list[Decimal] = []
    for row in resolved:
        src = by_id.get(str(row["task_id"]), {})
        raw_diff = src.get("max_abs_money_diff")
        if raw_diff is not None and str(raw_diff) != "":
            diffs.append(Decimal(str(raw_diff)).quantize(Decimal("0.01")))

    if not diffs:
        return {"items_with_numeric_diff": 0, "min_abs_diff": None, "median_abs_diff": None, "max_abs_diff": None, "total_abs_diff": "0.00"}

    ordered = sorted(diffs)
    mid = len(ordered) // 2
    if len(ordered) % 2 == 1:
        median_val = ordered[mid]
    else:
        median_val = ((ordered[mid - 1] + ordered[mid]) / Decimal("2")).quantize(Decimal("0.01"))
    total_val = sum(ordered, Decimal("0.00")).quantize(Decimal("0.01"))

    return {
        "items_with_numeric_diff": len(ordered),
        "min_abs_diff": str(ordered[0]),
        "median_abs_diff": str(median_val),
        "max_abs_diff": str(ordered[-1]),
        "total_abs_diff": str(total_val),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute dual-labeller agreement and finalize labels.")
    parser.add_argument("--finalize", action="store_true", help="Apply Run C tie-breaks and write results JSON.")
    args = parser.parse_args()

    dev_examples = json.loads((DATA_DIR / "dev_failures_40.json").read_text(encoding="utf-8"))
    expected_ids = {str(x["task_id"]) for x in dev_examples}

    run_a = validate_label_list(load_run("a"), expected_ids, "run_a")
    run_b = validate_label_list(load_run("b"), expected_ids, "run_b")
    agreement = summarize_agreement(run_a, run_b)

    print(
        f"Run A vs Run B: {agreement['agreed_count']} of {agreement['total_items']} agreed "
        f"({agreement['raw_agreement_rate'] * 100:.1f}%), Cohen's kappa = {agreement['cohens_kappa']:.4f}"
    )

    disagreed_ids = set(agreement["disagreed_task_ids"])  # type: ignore[arg-type]
    if not args.finalize:
        # Run C sees the same sheets and is not told what A or B chose.
        folder = DATA_DIR / "label_sheets" / "run_c"
        folder.mkdir(parents=True, exist_ok=True)
        for sheet in (DATA_DIR / "label_sheets").glob("batch_*/*.md"):
            if sheet.stem in disagreed_ids:
                shutil.copy(sheet, folder / sheet.name)
        print(f"Copied {len(disagreed_ids)} sheets to {folder}")
        return

    run_c: dict[str, dict[str, object]] = {}
    if disagreed_ids:
        run_c = validate_label_list(
            json.loads((DATA_DIR / "labels_run_c_tiebreak.json").read_text(encoding="utf-8")),
            disagreed_ids,
            "run_c",
        )

    resolved, three_way_splits = resolve_labels(run_a, run_b, run_c)
    final_counts = dict(sorted(Counter(str(r["final_label"]) for r in resolved).items()))
    money_summary = summarize_money_diffs(dev_examples, resolved)
    weights = load_failure_weights()
    total_failed_tries = sum(weights[str(r["task_id"])][1] for r in resolved)
    breakdown = {}
    for label in VALID_LABELS:
        ids = [str(r["task_id"]) for r in resolved if r["final_label"] == label]
        breakdown[label] = {
            "count": len(ids),
            "share_95_range": wilson_95(len(ids), len(resolved)),
            "requests_under_4_actions": sum(weights[t][0] < 4 for t in ids),
            "requests_4_or_more_actions": sum(weights[t][0] >= 4 for t in ids),
            "share_weighted_by_failed_tries": round(sum(weights[t][1] for t in ids) / total_failed_tries, 3),
        }

    payload = {
        "labelled_by": "Automated LLM labelling: two separate passes of the same model, and a third pass that settles disagreements without seeing the first two",
        "agreement": agreement,
        "three_way_disagreements": three_way_splits,
        "final_counts": final_counts,
        "breakdown": breakdown,
        "money_diff_summary_all_40": money_summary,
        "items": resolved,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_file = RESULTS_DIR / "dev_failure_labels.json"
    out_file.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Final counts: {final_counts} | three-way disagreements: {three_way_splits}")
    print(f"Wrote {out_file}")


if __name__ == "__main__":
    main()
