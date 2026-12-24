"""B7 rerun tables: share right, bootstrap 95% over the 90 questions, medians, agent tokens, post checks.

  python report_numbers.py <old original graded.jsonl>

Reads reports/b7v3, reports/b7v2-regraded and reports/logs/b7v3-llm-calls.log; prints JSON.
Cost is from repeat 1 only (later repeats hit the prompt cache).
"""
from __future__ import annotations

import json
import os
import random
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines()]


def mean(v):
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else None


def med(v):
    v = [x for x in v if x is not None]
    return statistics.median(v) if v else None


def boot(rows: list[dict], key: str, n: int = 10000) -> list[float]:
    """Percentile bootstrap over questions: each question's share right across its repeats."""
    per = defaultdict(list)
    for r in rows:
        per[r["id"]].append(r[key] == 1)
    vals = [mean(v) for v in per.values()]
    rng = random.Random(7)
    means = sorted(sum(rng.choices(vals, k=len(vals))) / len(vals) for _ in range(n))
    return [round(100 * means[int(0.025 * n)], 1), round(100 * means[int(0.975 * n) - 1], 1)]


def summary(rows: list[dict]) -> dict:
    pct = lambda x: None if x is None else round(100 * x, 1)
    first = [r for r in rows if r["repeat"] == "r1"]
    bugs = [r for r in rows if r["type"] == "jira"]
    return {
        "n": len(rows),
        "a": pct(mean([r["judge_a"] == 1 for r in rows])), "a_ci": boot(rows, "judge_a"),
        "b": pct(mean([r["judge_b"] == 1 for r in rows])), "b_ci": boot(rows, "judge_b"),
        "half_a": pct(mean([r["judge_a"] for r in rows])),
        "facts": pct(mean([r["fact_recall"] for r in rows])),
        "types": {t: pct(mean([r["judge_a"] == 1 for r in rows if r["type"] == t])) for t in ("code", "docs", "jira", "kip", "multi")},
        "bugs_abc": [sum(r["judge_a"] == s for r in bugs) for s in (1, 0.5, 0)],
        "by_repeat": {k: pct(mean([r["judge_a"] == 1 for r in rows if r["repeat"] == k])) for k in sorted({r["repeat"] for r in rows})},
        "sec": med([r["seconds"] for r in rows]), "tools": round(mean([r["tool_calls"] for r in rows]), 1),
        "in": round(mean([r["input_tokens"] for r in rows]) or 0), "out": round(mean([r["output_tokens"] for r in rows]) or 0),
        "cost_r1": mean([r["cost_usd"] for r in first]),
    }


def table(path: Path) -> dict:
    by = defaultdict(list)
    for r in load(path):
        by[r["arm"]].append(r)
    return {a: summary(v) for a, v in sorted(by.items())}


new_rows = load(ROOT / "reports/b7v3/graded.jsonl")
out = {"new": table(ROOT / "reports/b7v3/graded.jsonl"),
       "old_regraded": table(ROOT / "reports/b7v2-regraded/graded.jsonl"),
       "old_original": table(Path(sys.argv[1]))}

# agent tokens: llm_call.end lines joined to answers by conversation_id
use = defaultdict(Counter)
for line in (ROOT / "reports/logs/b7v3-llm-calls.log").read_text().splitlines():
    f = dict(re.findall(r"(\w+)=(\S+)", line))
    if "conversation_id" in f:
        use[f["conversation_id"]].update({"calls": 1, "in": int(f.get("tokens_in") or 0), "out": int(f.get("tokens_out") or 0),
                                          "cache": int(f.get("cache_read_tokens") or 0)})
agent = defaultdict(list)
for p in (ROOT / "reports/b7v3").glob("r*/agent-*/*[0-9].json"):
    agent[p.parent.name].append(use.get(json.loads(p.read_text())["conversation_id"]))
out["agent_tokens"] = {a: {"answers": len(v), "with_usage": sum(x is not None for x in v),
                           **{k: round(mean([x[k] for x in v if x])) for k in ("calls", "in", "out", "cache")}} for a, v in agent.items()}

# post claims
by = defaultdict(list)
for r in new_rows:
    by[r["arm"], r["id"]].append(r)
ids = sorted({r["id"] for r in new_rows})
lost = [i for i in ids if any(r["judge_a"] != 1 for r in by["cc-pipeshub", i])]
out["pipeshub_lost"] = {"questions": len(lost),
                        "export_right_every_try": sum(all(r["judge_a"] == 1 for r in by["cc-dump", i]) for i in lost),
                        "export_right_every_try_of_those_pipeshub_never_right": [
                            sum(all(r["judge_a"] == 1 for r in by["cc-dump", i]) for i in lost if all(r["judge_a"] != 1 for r in by["cc-pipeshub", i])),
                            sum(all(r["judge_a"] != 1 for r in by["cc-pipeshub", i]) for i in lost)],
                        "agent_right_every_try": sum(all(r["judge_a"] == 1 for r in by["agent-with-company", i]) for i in lost)}
out["graphify_used"] = sum(any(t.startswith("mcp__graphify") or t == "Bash" for t in json.loads(p.read_text())["tools"])
                           for p in (ROOT / "reports/b7v3").glob("r*/cc-graphify/*[0-9].json"))
j12 = []
for r in load(ROOT / "reports/b7v3/source_hits.jsonl"):
    if r["id"] == "b7v2-jira-12" and r["setup"] == "cc-pipeshub":
        j12.append({k: r[k] for k in ("repeat", "judge_a", "source_seen", "quote_seen")})
out["jira12_pipeshub"] = sorted(j12, key=lambda x: x["repeat"])
ag = json.loads((ROOT / "reports/b7v3/results.json").read_text())["judge_agreement"]
out["agreement"] = ag
dump = Path(os.environ.get("B7G_SCRATCH", ROOT / "bench/work/b7g")) / "kafka-dump/_company"
out["export_files"] = {d.name: sum(1 for p in d.rglob("*.md")) for d in sorted(dump.glob("*"))}
print(json.dumps(out))
