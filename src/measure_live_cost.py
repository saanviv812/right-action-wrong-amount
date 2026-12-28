"""What the 10 live chats would cost at the public price, and what the agent did after a payment was stopped.

Usage: python src/measure_live_cost.py      (reads data/live/pilot, which is private)
The chats ran on a free plan, so nothing was paid. The token counts come from the replies of the model service.
Prices are from litellm's table for the pinned version. Writes results/live_cost.json
and results/live_payments.json.
"""

import json
from pathlib import Path

import litellm

from checks.recalculate import MOVES_MONEY

ROOT = Path(__file__).resolve().parent.parent


def payments_with_the_check() -> list[dict]:
    """Each payment the agent tried in the 5 live chats that had the check, in order."""
    found = []
    for file in sorted((ROOT / "data" / "live" / "pilot" / "code_checks").glob("*.json")):
        chat = json.loads(file.read_text(encoding="utf-8"))
        found += [{"request": chat["task"], "solved": chat["reward"] == 1, "amount": f"{entry['args']['amount']:.2f}",
                   "stopped": entry["held"], "allowed": entry["allowed"]}
                  for entry in chat["gate_log"] if entry["tool"] in MOVES_MONEY]
    return found


def main() -> None:
    calls = [m["raw_data"] for file in sorted((ROOT / "data" / "live" / "pilot").glob("*/*.json"))
             for m in json.loads(file.read_text(encoding="utf-8"))["simulation"]["messages"]
             if m["role"] == "assistant" and m.get("raw_data")]
    chats = len(list((ROOT / "data" / "live" / "pilot").glob("*/*.json")))
    model, = {call["model"] for call in calls}
    price = litellm.model_cost[f"gemini/{model}"]
    sent = sum(call["usage"]["prompt_tokens"] for call in calls)
    cached = sum((call["usage"].get("prompt_tokens_details") or {}).get("cached_tokens") or 0 for call in calls)
    written = sum(call["usage"]["completion_tokens"] for call in calls)
    writing = written * price["output_cost_per_token"]
    without = sent * price["input_cost_per_token"] + writing
    with_cache = (sent - cached) * price["input_cost_per_token"] + cached * price["cache_read_input_token_cost"] + writing
    report = {"model": model, "chats": chats, "agent_calls": len(calls), "prompt_tokens": sent, "from_cache": cached,
              "share_from_cache": round(cached / sent, 3), "written_tokens": written,
              "dollars_per_million": {"prompt": price["input_cost_per_token"] * 1e6,
                                      "cached": price["cache_read_input_token_cost"] * 1e6,
                                      "written": price["output_cost_per_token"] * 1e6},
              "dollars_per_chat_without_cache": round(without / chats, 3),
              "dollars_per_chat_with_cache": round(with_cache / chats, 3),
              "saving": round(1 - with_cache / without, 3), "actually_paid": 0}
    (ROOT / "results" / "live_cost.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    payments = payments_with_the_check()
    (ROOT / "results" / "live_payments.json").write_text(json.dumps(payments, indent=2) + "\n", encoding="utf-8")
    print(json.dumps([report, payments], indent=2))


if __name__ == "__main__":
    main()
