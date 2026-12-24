"""Keeps model calls inside the free limits and stops before they are crossed.

Every attempt is one row in data/quota.db, including failed ones. SQLite lets
only one writer in at a time, so two programs running together share one count.
The free tier resets at midnight Pacific time.
"""

import json
import sqlite3
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import litellm

FILE = Path(__file__).resolve().parents[2] / "data" / "quota.db"
CALLS_PER_MINUTE = 13
CALLS_PER_DAY = 480
TOKENS_PER_MINUTE = 200_000  # the free tier allows 250,000
TRIES = 6


class DailyLimitReached(Exception):
    pass


class Meter:
    def __init__(self, complete=litellm.completion, file=FILE, per_minute=CALLS_PER_MINUTE, per_day=CALLS_PER_DAY,
                 tokens_per_minute=TOKENS_PER_MINUTE):
        self.complete, self.file, self.per_minute, self.per_day = complete, file, per_minute, per_day
        self.tokens_per_minute = tokens_per_minute
        with closing(self.open()) as saved:
            saved.execute("CREATE TABLE IF NOT EXISTS calls (model TEXT, day TEXT, at REAL, tokens INTEGER)")

    def open(self) -> sqlite3.Connection:
        return sqlite3.connect(self.file, timeout=60, isolation_level=None)

    def today(self) -> str:
        return datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()

    def wait_for(self, model: str, tokens: int) -> float:
        """Take a place if there is one and return 0, or return the seconds to wait."""
        with closing(self.open()) as saved:
            saved.execute("BEGIN IMMEDIATE")  # nobody else can count until COMMIT
            today, now = self.today(), time.time()
            used = saved.execute("SELECT COUNT(*) FROM calls WHERE model=? AND day=?", (model, today)).fetchone()[0]
            if used >= self.per_day:
                raise DailyLimitReached(f"{model}: {self.per_day} calls used today")
            recent, first, sent = saved.execute(
                "SELECT COUNT(*), MIN(at), TOTAL(tokens) FROM calls WHERE model=? AND at>?", (model, now - 60)).fetchone()
            if recent >= self.per_minute or (recent and sent + tokens > self.tokens_per_minute):
                return max(0.1, 60.1 - (now - first))
            saved.execute("INSERT INTO calls VALUES (?, ?, ?, ?)", (model, today, now, tokens))
            saved.execute("COMMIT")
            return 0

    def take_turn(self, model: str, tokens: int) -> None:
        while pause := self.wait_for(model, tokens):
            time.sleep(pause)  # outside the lock, so other models carry on

    def __call__(self, *, model: str, **kwargs):
        kwargs.pop("num_retries", None)
        # About three letters to a token, which is on the high side for English.
        tokens = len(json.dumps([kwargs.get("messages"), kwargs.get("tools")], default=str)) // 3
        for attempt in range(TRIES):
            self.take_turn(model, tokens)
            try:
                return self.complete(model=model, num_retries=0, timeout=90, **kwargs)
            except (litellm.RateLimitError, litellm.ServiceUnavailableError,
                    litellm.InternalServerError, litellm.Timeout, litellm.APIConnectionError):
                if attempt == TRIES - 1:
                    raise
                time.sleep(min(60, 5 * 2**attempt))
