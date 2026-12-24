"""Send each step to Langfuse when its keys are set. Without keys, nothing is sent."""

import os
from contextlib import contextmanager
from functools import lru_cache


@lru_cache
def client():
    if not os.environ.get("LANGFUSE_PUBLIC_KEY") or not os.environ.get("LANGFUSE_SECRET_KEY"):
        return None
    from langfuse import get_client
    return get_client()


@contextmanager
def step(name: str, kind: str, **details):
    """Usage: with step("think", "generation") as record: ...; record(output=...)"""
    if client() is None:
        yield lambda **_: None
        return
    with client().start_as_current_observation(name=name, as_type=kind, **details) as span:
        def record(output=None, usage=None):
            tokens = {k: v for k, v in (usage or {}).items() if isinstance(v, int)}
            span.update(output=output, **({"usage_details": tokens} if tokens else {}))
        yield record
