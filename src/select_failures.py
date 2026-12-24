"""Choose the 40 failed open conversations of Qwen 3.8 Max and download them.

Rule: every open request with a failed try gives its earliest failed try, then
40 of those are drawn with seed 42. Running it again gives the same 40.
"""

import json
import random
from concurrent.futures import ThreadPoolExecutor

from bank_state import ROOT, sealed_ids
from fetch_published_calls import BASE, get_json

RUN = "qwen3-8-max_sierra_2026-08-04"
FOLDER = ROOT / "data" / "raw" / "qwen3-8-max"
OPEN_TASKS = FOLDER / "results.json"
SEED, WANTED = 42, 40


def choose(index: list[dict], sealed: frozenset) -> list[dict]:
    earliest: dict[str, dict] = {}
    for row in sorted(index, key=lambda r: (r["task_id"], r["trial"])):
        if row["reward"] < 1.0 and row["task_id"] not in sealed:
            earliest.setdefault(row["task_id"], row)
    chosen = random.Random(SEED).sample(sorted(earliest), WANTED)
    return [{"task_id": t, "sim_id": earliest[t]["id"], "trial_0idx": earliest[t]["trial"],
             "try_index": earliest[t]["trial"] + 1, "reward": earliest[t]["reward"],
             "termination_reason": earliest[t]["termination_reason"],
             "agent_cost": earliest[t]["agent_cost"]} for t in sorted(chosen)]


def main() -> None:
    base = f"{BASE}/{RUN}/trajectories/banking_knowledge"
    if not OPEN_TASKS.exists():
        whole = get_json(f"{base}/results.json")
        whole["tasks"] = [t for t in whole["tasks"] if t["id"] not in sealed_ids()]
        FOLDER.mkdir(parents=True, exist_ok=True)
        OPEN_TASKS.write_text(json.dumps(whole), encoding="utf-8")
    index = json.loads(OPEN_TASKS.read_text(encoding="utf-8"))["simulation_index"]
    chosen = choose(index, sealed_ids())
    (FOLDER / "selected_40_manifest.json").write_text(json.dumps(chosen, indent=2), encoding="utf-8")

    folder = FOLDER / "simulations"
    folder.mkdir(exist_ok=True)
    missing = [c["sim_id"] for c in chosen if not (folder / f"{c['sim_id']}.json").exists()]

    def save(sim_id: str) -> None:
        text = json.dumps(get_json(f"{base}/simulations/{sim_id}.json"))
        (folder / f"{sim_id}.json").write_text(text, encoding="utf-8")

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(save, missing))
    print(f"{len(chosen)} chosen, {len(missing)} downloaded")


if __name__ == "__main__":
    main()
