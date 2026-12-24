"""Inspect banking_knowledge tool schemas and open dev tasks ONLY.

Leakage guard: reads results/sealed_test_ids.json and refuses to open or
summarize any sealed task file.
"""

from __future__ import annotations

import json
import os
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TAU2_DATA = ROOT / "data" / "tau2-bench" / "data"
os.environ.setdefault("TAU2_DATA_DIR", str(TAU2_DATA))

TASKS_DIR = TAU2_DATA / "tau2" / "domains" / "banking_knowledge" / "tasks"
DOCS_DIR = TAU2_DATA / "tau2" / "domains" / "banking_knowledge" / "documents"
SEALED_FILE = ROOT / "results" / "sealed_test_ids.json"
OUT_MD = ROOT / "data" / "dev_domain_summary.md"

MONEY_KEYWORDS = re.compile(
    r"(amount|fee|interest|refund|credit|debit|waive|waiver|balance|charge|payout|bonus|cashback|rate|apr|apy|limit|penalty|dollar|usd|price|cost|rebate|overdraft|reimburs)",
    re.IGNORECASE,
)


def main() -> None:
    from tau2.domains.banking_knowledge.environment import get_environment

    sealed_ids = set(json.loads(SEALED_FILE.read_text(encoding="utf-8"))["sealed_task_ids"])
    env = get_environment(retrieval_variant="bm25")
    tools = env.get_tools()

    tool_rows: list[tuple[str, str, list[str]]] = []
    for tool in tools:
        schema = tool.openai_schema if hasattr(tool, "openai_schema") else {}
        fn = schema.get("function", {})
        desc = (fn.get("description") or "").replace("\n", " ").strip()
        params = list((fn.get("parameters", {}) or {}).get("properties", {}).keys())
        tool_rows.append((tool.name, desc[:140], params))

    doc_files = sorted(DOCS_DIR.glob("*.json"))
    doc_categories = Counter()
    for df in doc_files:
        parts = df.stem.split("_")
        cat = "_".join(parts[1:3]) if len(parts) >= 3 else df.stem
        doc_categories[cat] += 1

    dev_files = sorted(TASKS_DIR.glob("task_*.json"))
    dev_action_counter: Counter[str] = Counter()
    discoverable_tool_counter: Counter[str] = Counter()
    dev_count = 0
    skipped_sealed = 0

    for tf in dev_files:
        tid = tf.stem
        if tid in sealed_ids:
            skipped_sealed += 1
            continue
        raw = json.loads(tf.read_text(encoding="utf-8"))
        assert raw.get("id", tid) not in sealed_ids, f"Leakage guard triggered on {tid}"
        dev_count += 1
        eval_crit = raw.get("evaluation_criteria") or {}
        for act in eval_crit.get("actions") or []:
            name = act.get("name", "unknown")
            args = act.get("arguments") or {}
            dev_action_counter[name] += 1
            if name in {"call_discoverable_agent_tool", "call_discoverable_tool"}:
                inner = args.get("agent_tool_name") or args.get("discoverable_tool_name") or args.get("tool_name") or args.get("name")
                if inner:
                    discoverable_tool_counter[str(inner)] += 1

    lines = [
        "# Open Dev Domain Summary (`banking_knowledge`, BM25)",
        "",
        f"- Policy documents count: **{len(doc_files)}**",
        f"- Base/BM25 agent tools count: **{len(tool_rows)}**",
        f"- Open dev task files inspected: **{dev_count}** (skipped sealed: **{skipped_sealed}**)",
        "- Leakage guard: zero sealed task files were opened.",
        "",
        "## Agent tools (BM25 variant)",
        "",
        "| Tool | Money-hint? | Parameters | Description snippet |",
        "|---|---|---|---|",
    ]
    for name, desc, params in tool_rows:
        money_flag = "yes" if MONEY_KEYWORDS.search(name + " " + " ".join(params) + " " + desc) else "no"
        lines.append(f"| `{name}` | {money_flag} | `{', '.join(params)}` | {desc} |")

    lines.extend([
        "",
        "## Top expected tool calls in the 77 open dev tasks",
        "",
        "| Action name | Count across dev tasks |",
        "|---|---|",
    ])
    for name, cnt in dev_action_counter.most_common(30):
        lines.append(f"| `{name}` | {cnt} |")

    if discoverable_tool_counter:
        lines.extend([
            "",
            "## Top discoverable banking tools in the 77 open dev tasks",
            "",
            "| Discoverable tool | Count across dev tasks |",
            "|---|---|",
        ])
        for name, cnt in discoverable_tool_counter.most_common(40):
            lines.append(f"| `{name}` | {cnt} |")

    lines.extend([
        "",
        "## Policy document groups (top 25)",
        "",
        "| Group prefix | Docs |",
        "|---|---|",
    ])
    for cat, cnt in doc_categories.most_common(25):
        lines.append(f"| `{cat}` | {cnt} |")

    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUT_MD} | docs={len(doc_files)} tools={len(tool_rows)} dev_tasks={dev_count} skipped_sealed={skipped_sealed}")


if __name__ == "__main__":
    main()
