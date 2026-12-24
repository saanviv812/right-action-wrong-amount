"""Keeps model calls inside the free limits and stops before they are crossed.

Counts are saved in data/quota.json by model and by day. The free tier resets
at midnight Pacific time. Every attempt counts, including failed ones.
"""

import json
import threading
import time
from collections import defaultdict, deque
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import litellm

FILE = Path(__file__).resolve().parents[2] / "data" / "quota.json"
CALLS_PER_MINUTE = 13
CALLS_PER_DAY = 480
TRIES = 6


class DailyLimitReached(Exception):
    pass


class Meter:
    def __init__(self, complete=litellm.completion, file=FILE, per_minute=CALLS_PER_MINUTE, per_day=CALLS_PER_DAY):
        self.complete, self.file, self.per_minute, self.per_day = complete, file, per_minute, per_day
        self.recent = defaultdict(deque)
        self.lock = threading.Lock()

    def today(self) -> str:
        return datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()

    def used(self) -> dict:
        saved = json.loads(self.file.read_text(encoding="utf-8")) if self.file.exists() else {}
        return saved.get(self.today(), {})

    def wait_for(self, model: str) -> float:
        """Take a place if there is one and return 0, or return the seconds to wait."""
        with self.lock:
            used = self.used()
            if used.get(model, 0) >= self.per_day:
                raise DailyLimitReached(f"{model}: {self.per_day} calls used today")
            calls, now = self.recent[model], time.monotonic()
            while calls and now - calls[0] > 60:
                calls.popleft()
            if len(calls) >= self.per_minute:
                return 60.1 - (now - calls[0])
            calls.append(now)
            saved = json.loads(self.file.read_text(encoding="utf-8")) if self.file.exists() else {}
            saved.setdefault(self.today(), {})[model] = used.get(model, 0) + 1
            self.file.write_text(json.dumps(saved, indent=1), encoding="utf-8")
            return 0

    def take_turn(self, model: str) -> None:
        while pause := self.wait_for(model):
            time.sleep(pause)  # outside the lock, so other models carry on

    def __call__(self, *, model: str, **kwargs):
        kwargs.pop("num_retries", None)
        for attempt in range(TRIES):
            self.take_turn(model)
            try:
                return self.complete(model=model, num_retries=0, timeout=90, **kwargs)
            except (litellm.RateLimitError, litellm.ServiceUnavailableError,
                    litellm.InternalServerError, litellm.Timeout, litellm.APIConnectionError):
                if attempt == TRIES - 1:
                    raise
                time.sleep(min(60, 5 * 2**attempt))
