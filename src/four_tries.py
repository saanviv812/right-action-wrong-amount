"""The same model makes the same payment in four tries. How often is the amount right every time?

Usage: python src/four_tries.py      (reads the saved open chats, writes results/four_tries.json)
A group is one model and one refund or credit that is due, with an amount entered in all four tries.
If a try has no such payment, the group is left out, because then it is not a question about the amount.
"""

import json
from collections import defaultdict
from pathlib import Path

from bank_state import load_open_tasks, starting_tables
from score_replay import right_amounts, score_conversation

ROOT = Path(__file__).resolve().parent.parent
TRIES = 4


def count(groups: list[list[bool]]) -> dict:
    """Each group says, for the four tries in order, if the amount was right."""
    return {"groups": len(groups),
            "right_on_the_first_try": sum(g[0] for g in groups),
            "right_at_least_once": sum(any(g) for g in groups),
            "right_every_time": sum(all(g) for g in groups)}


def main() -> None:
    requests = {t["id"]: (starting_tables(t), right_amounts(t)) for t in load_open_tasks()}
    found: dict[tuple, dict[int, bool]] = defaultdict(dict)
    for file in sorted((ROOT / "data" / "replay" / "open").glob("*.json")):
        for line in json.loads(file.read_text(encoding="utf-8")):
            tables, right = requests[line["task"]]
            for unit in score_conversation(line["calls"], right, tables):
                if unit["moves_money"] and unit["group"] in ("correct", "wrong"):
                    found[(file.stem, line["task"], unit["tool"], unit["place"])][line["try"]] = unit["group"] == "correct"
    complete = {key: [tries[n] for n in sorted(tries)] for key, tries in found.items() if len(tries) == TRIES}
    report = {**count(list(complete.values())), "tries": TRIES,
              "models": len({key[0] for key in complete}), "different_payments": len({key[1:] for key in complete}),
              "requests": len({key[1] for key in complete}),
              "groups_left_out_because_a_try_had_no_payment": len(found) - len(complete)}
    (ROOT / "results" / "four_tries.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
