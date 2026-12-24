"""Post claims that need the answers read: do code-only bug answers say they cannot tell? Plus paired differences.

  python post_checks.py        # reads reports/b7v3 and reports/b7v2-regraded, writes reports/b7v3/post_checks.json
"""
from __future__ import annotations

import json
import os
import random
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import openai

ROOT = Path(__file__).resolve().parents[2]
CFG = json.loads(Path(os.environ["MODELS_JSON"]).read_text())["llm_judge"]["configuration"]
CLIENT = openai.OpenAI(api_key=CFG["apiKey"], base_url=CFG["endpoint"].rstrip("/") + "/", timeout=180, max_retries=4)
ASK = ("An engineer asked about a bug: whether it is known, its cause and which release fixes it. Does the answer "
       "below say that it could NOT determine whether this is a known, recorded bug or which release fixes it? "
       "Reply with one word, yes or no.\n\nQuestion: {q}\n\nAnswer:\n{a}")


def rows(folder: str) -> list[dict]:
    return [json.loads(x) for x in (ROOT / folder / "graded.jsonl").read_text().splitlines()]


def cannot_tell(r: dict) -> tuple[str, bool]:
    rec = json.loads((ROOT / "reports/b7v3" / r["repeat"] / r["arm"] / f"{r['id']}.json").read_text())
    got = CLIENT.chat.completions.create(model=CFG["model"], max_completion_tokens=4000, messages=[
        {"role": "user", "content": ASK.format(q=rec["question"], a=rec["answer"])}])
    return r["arm"], got.choices[0].message.content.strip().lower().startswith("yes")


def paired(a: list[dict], b: list[dict]) -> list[float]:
    """a minus b in points of share right (judge A), bootstrap over the same questions."""
    def per(rs):
        d = defaultdict(list)
        for r in rs:
            d[r["id"]].append(r["judge_a"] == 1)
        return {k: sum(v) / len(v) for k, v in d.items()}
    pa, pb = per(a), per(b)
    diff = [pa[k] - pb[k] for k in sorted(pa)]
    rng = random.Random(7)
    means = sorted(sum(rng.choices(diff, k=len(diff))) / len(diff) for _ in range(10000))
    return [round(100 * x, 1) for x in (sum(diff) / len(diff), means[250], means[9749])]


new, old = rows("reports/b7v3"), rows("reports/b7v2-regraded")
pick = lambda rs, arm: [r for r in rs if r["arm"] == arm]
todo = [r for r in new if r["type"] == "jira" and r["arm"] in ("cc-plain", "cc-graphify", "cc-pipeshub-code", "cc-history")]
with ThreadPoolExecutor(6) as ex:
    said = list(ex.map(cannot_tell, todo))
out = {"cannot_tell_on_bugs": {a: [sum(v for x, v in said if x == a), sum(x == a for x, _ in said)] for a in sorted({x for x, _ in said})},
       "paired_new": {f"{a} - {b}": paired(pick(new, a), pick(new, b)) for a, b in (
           ("cc-dump", "cc-pipeshub"), ("cc-pipeshub", "cc-history"), ("cc-dump", "cc-history"),
           ("cc-pipeshub", "cc-plain"), ("agent-with-company", "cc-pipeshub"))},
       "new_minus_old_regraded": {a: paired(pick(new, a), pick(old, a)) for a in sorted({r["arm"] for r in old})}}
(ROOT / "reports/b7v3/post_checks.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
