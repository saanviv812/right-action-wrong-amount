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


def tokens(calls: list[dict]) -> tuple[int, int, int]:
    """Read by the model, how much of that came from the cache, and written by the model."""
    return (sum(call["usage"]["prompt_tokens"] for call in calls),
            sum((call["usage"].get("prompt_tokens_details") or {}).get("cached_tokens") or 0 for call in calls),
            sum(call["usage"]["completion_tokens"] for call in calls))


def dollars(calls: list[dict], price: dict, use_cache: bool) -> float:
    sent, cached, written = tokens(calls)
    if not use_cache:
        cached = 0
    return ((sent - cached) * price["input_cost_per_token"] + cached * price["cache_read_input_token_cost"]
            + written * price["output_cost_per_token"])


def main() -> None:
    by_chat = [[m["raw_data"] for m in json.loads(file.read_text(encoding="utf-8"))["simulation"]["messages"]
                if m["role"] == "assistant" and m.get("raw_data")]
               for file in sorted((ROOT / "data" / "live" / "pilot").glob("*/*.json"))]
    calls = [call for chat in by_chat for call in chat]
    chats = len(by_chat)
    model, = {call["model"] for call in calls}
    price = litellm.model_cost[f"gemini/{model}"]
    sent, cached, written = tokens(calls)
    without, with_cache = dollars(calls, price, False), dollars(calls, price, True)
    each = [round(dollars(chat, price, True), 3) for chat in by_chat]
    report = {"model": model, "chats": chats, "agent_calls": len(calls), "prompt_tokens": sent, "from_cache": cached,
              "share_from_cache": round(cached / sent, 3), "written_tokens": written,
              "dollars_per_million": {"prompt": price["input_cost_per_token"] * 1e6,
                                      "cached": price["cache_read_input_token_cost"] * 1e6,
                                      "written": price["output_cost_per_token"] * 1e6},
              "dollars_per_chat_without_cache": round(without / chats, 3),
              "dollars_per_chat_with_cache": round(with_cache / chats, 3),
              "cheapest_and_costliest_chat": [min(each), max(each)],
              "saving": round(1 - with_cache / without, 3), "actually_paid": 0}
    (ROOT / "results" / "live_cost.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    payments = payments_with_the_check()
    (ROOT / "results" / "live_payments.json").write_text(json.dumps(payments, indent=2) + "\n", encoding="utf-8")
    print(json.dumps([report, payments], indent=2))


if __name__ == "__main__":
    main()
