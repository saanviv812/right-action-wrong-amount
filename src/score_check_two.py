"""Run Check two over published conversations and count what it raises.

Usage: python src/score_check_two.py open
       python src/score_check_two.py sealed   (once, after the freeze)
Writes results/check_two_<group>.json and data/check_two_<group>_findings.json
"""

import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from checks.commitments import unfinished
from freeze import confirm_frozen

ROOT = Path(__file__).resolve().parent.parent


def findings_in(steps: list[list[str]]) -> list[dict]:
    """The first time each kind of claim is raised in one conversation."""
    said, did, raised = [], [], {}
    for what, value in steps:
        if what == "did":
            did.append(value)
            continue
        said.append(value)
        for finding in unfinished(said, did):
            raised.setdefault((finding.type, finding.kind), finding.sentence)
    return [{"type": t, "kind": k, "sentence": s, "done_in_chat": sorted(set(did))} for (t, k), s in raised.items()]


def score_run(file: Path) -> tuple[str, Counter, list[dict]]:
    count, found_here = Counter(), []
    for line in json.loads(file.read_text(encoding="utf-8")):
        outcome = "solved" if line["solved"] else "failed"
        found = findings_in(line["steps"])
        count[f"{outcome} conversations"] += 1
        count[f"{outcome} flagged"] += bool(found)
        found_here += [{"run": file.stem, "task": line["task"], "try": line["try"], "outcome": outcome, **f}
                       for f in found]
    return file.stem, count, found_here


def main() -> None:
    group = sys.argv[1] if len(sys.argv) > 1 else ""
    if group not in ("open", "sealed"):
        sys.exit("say open or sealed")
    out = ROOT / "results" / f"check_two_{group}.json"
    if group == "sealed" and out.exists():
        sys.exit("The sealed requests were already scored. That is done once.")
    if group == "sealed":
        confirm_frozen()
    with ProcessPoolExecutor(4) as pool:
        runs = list(pool.map(score_run, sorted((ROOT / "data" / "replay" / group).glob("*.json"))))
    findings = [f for _, _, found in runs for f in found]
    report = {"group": group, "totals": dict(sum((count for _, count, _ in runs), Counter())),
              "kinds": dict(Counter(f"{f['type']}: {f['kind']}" for f in findings).most_common()),
              "by_run": {name: dict(count) for name, count, _ in runs}}
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (ROOT / "data" / f"check_two_{group}_findings.json").write_text(json.dumps(findings, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "by_run"}, indent=1))


if __name__ == "__main__":
    main()
