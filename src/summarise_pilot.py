"""Count what happened in the 10 pilot chats on open requests.

Usage: python src/summarise_pilot.py      writes results/pilot.json
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    chats = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((ROOT / "data" / "live" / "pilot").glob("*/*.json"))]
    calls = [sum(m["role"] == "assistant" for m in c["simulation"]["messages"]) for c in chats]
    report = {
        "chats": len(chats), "solved": sum(c["reward"] == 1.0 for c in chats),
        "mean_agent_calls": round(sum(calls) / len(calls), 1),
        "chats_that_fit_the_free_limit": int(480 * 3 * 0.8 / (sum(calls) / len(calls))),
        "live_comparison_runs": sum(c["reward"] == 1.0 for c in chats) >= 2,
        "by_chat": [{"task": c["task"], "version": c["arm"], "solved": c["reward"] == 1.0, "agent_calls": n,
                     "amounts": [f"{line['args'].get('amount', line['args'].get('amount_difference', line['args'].get('customer_max_liability_amount')))}: {line['decision']}"
                                 for line in c["gate_log"]]} for c, n in zip(chats, calls)],
    }
    (ROOT / "results" / "pilot.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "by_chat"}, indent=1))


if __name__ == "__main__":
    main()
