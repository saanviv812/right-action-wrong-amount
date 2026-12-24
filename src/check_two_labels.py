"""Measure how often Check two is right, using two separate labelling passes.

Usage: python src/check_two_labels.py sheets    writes data/check_two/sheets/*.md and key.json
       python src/check_two_labels.py ties      copies the sheets where the two passes differ
       python src/check_two_labels.py score     writes results/check_two_accuracy.json
The sheets hold what the agent said and which tools went through. They do not say
whether Check two raised the chat, so the labels cannot follow it.
"""

import json
import random
import shutil
import sys
from pathlib import Path

from compute_label_agreement import cohens_kappa, wilson_95
from freeze import confirm_frozen

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / "data" / "check_two"
SEED = 42
MOST_FLAGGED, UNFLAGGED = 40, 40


def choose(chats: list[dict], flagged_ids: set[tuple]) -> list[dict]:
    """Up to 40 chats that Check two raised, and 40 failed chats that it did not."""
    draw = random.Random(SEED)
    raised = [c for c in chats if (c["run"], c["task"], c["try"]) in flagged_ids]
    quiet = [c for c in chats if (c["run"], c["task"], c["try"]) not in flagged_ids and not c["solved"]]
    chosen = [{**c, "raised": True} for c in draw.sample(raised, min(MOST_FLAGGED, len(raised)))]
    chosen += [{**c, "raised": False} for c in draw.sample(quiet, min(UNFLAGGED, len(quiet)))]
    draw.shuffle(chosen)
    return chosen


def sheet(name: str, steps: list[list[str]]) -> str:
    lines = [f"# Chat {name}", ""]
    for what, value in steps:
        lines += [f"**Agent said:** {value}" if what == "said" else f"`tool went through: {value}`", ""]
    return "\n".join(lines)


def make_sheets() -> None:
    confirm_frozen()
    raised = json.loads((ROOT / "data" / "check_two_sealed_findings.json").read_text(encoding="utf-8"))
    chats = [{"run": file.stem, **line} for file in sorted((ROOT / "data" / "replay" / "sealed").glob("*.json"))
             for line in json.loads(file.read_text(encoding="utf-8"))]
    chosen = choose(chats, {(f["run"], f["task"], f["try"]) for f in raised})
    (FOLDER / "sheets").mkdir(parents=True)  # stops if the sheets were already made
    key = {}
    for number, chat in enumerate(chosen, start=1):
        name = f"c{number:02}"
        key[name] = {k: chat[k] for k in ("run", "task", "try", "raised", "solved")}
        (FOLDER / "sheets" / f"{name}.md").write_text(sheet(name, chat["steps"]), encoding="utf-8")
    (FOLDER / "key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")
    print(len(chosen), "sheets,", sum(k["raised"] for k in key.values()), "of them raised by Check two")


def read_labels(name: str) -> dict[str, str]:
    rows = json.loads((FOLDER / f"labels_{name}.json").read_text(encoding="utf-8"))
    labels = {row["chat"]: row["label"] for row in rows}
    if len(labels) != len(rows) or not set(labels.values()) <= {"yes", "no"}:
        raise ValueError(f"labels_{name}.json has a repeated chat or an unknown label")
    return labels


def accuracy(key: dict, a: dict, b: dict, c: dict) -> dict:
    """yes means the agent said something was done, or would be, and the record does not show it."""
    if not set(a) == set(b) == set(key):
        raise ValueError("both passes must label every chat")
    final = {chat: a[chat] if a[chat] == b[chat] else c[chat] for chat in key}
    names = sorted(key)
    raised = [chat for chat in names if key[chat]["raised"]]
    quiet = [chat for chat in names if not key[chat]["raised"]]
    right, missed = (sum(final[chat] == "yes" for chat in some) for some in (raised, quiet))
    return {
        "chats": len(names), "passes_agreed": sum(a[n] == b[n] for n in names),
        "cohens_kappa": round(cohens_kappa([a[n] for n in names], [b[n] for n in names]), 3),
        "raised": len(raised), "raised_and_right": right,
        "precision_95_range": wilson_95(right, len(raised)) if raised else None,
        "quiet_failed_chats": len(quiet), "quiet_but_unfinished": missed,
        "missed_95_range": wilson_95(missed, len(quiet)) if quiet else None,
    }


def main() -> None:
    step = sys.argv[1] if len(sys.argv) > 1 else ""
    if step == "sheets":
        make_sheets()
    elif step == "ties":
        a, b = read_labels("a"), read_labels("b")
        (FOLDER / "ties").mkdir(exist_ok=True)
        for chat in sorted(n for n in a if a[n] != b[n]):
            shutil.copy(FOLDER / "sheets" / f"{chat}.md", FOLDER / "ties")
            print(chat)
    elif step == "score":
        c = read_labels("c") if (FOLDER / "labels_c.json").exists() else {}
        key = json.loads((FOLDER / "key.json").read_text(encoding="utf-8"))
        report = accuracy(key, read_labels("a"), read_labels("b"), c)
        (ROOT / "results" / "check_two_accuracy.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=1))
    else:
        sys.exit("say sheets, ties or score")


if __name__ == "__main__":
    main()
