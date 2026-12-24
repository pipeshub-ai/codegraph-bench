"""For every answer: did the agent's tools return the source the question was written from?

  python source_hits.py [--questions questions_v2.jsonl] [--out b7v3]

Needs reports/<out>/graded.jsonl (grade_v2.py). Writes source_hits.jsonl and source_hits.json.
"right" means judge A scored 1; anything less counts as wrong.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent


def identifier(source: dict) -> str | None:
    url = unquote(source["id_or_url"])
    for pattern in (r"KAFKA-\d+", r"KIP-\d+"):
        m = re.search(pattern, url)
        if m:
            return m.group(0)
    for pattern in (r"/43/([^#?]+)", r"\b[0-9a-f]{40}/([^#?]+)"):
        m = re.search(pattern, url)
        if m:
            return m.group(1).strip("/")
    path = url.split("#")[0].strip("/")
    return path or None


def found(ident: str, text: str) -> bool:
    return re.search(rf"(?<![A-Za-z0-9]){re.escape(ident)}(?!\d)", text) is not None


def squash(text: str) -> str:
    return " ".join(text.split())


def as_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(as_text(c) for c in content)
    if isinstance(content, dict):
        return content.get("text") or json.dumps(content)
    return ""


def evidence(stream: Path, record: dict) -> tuple[str, str]:
    """(text, "seen" | "cited"). A Read's path is kept with its result: the file body does not name itself."""
    out, paths = [], {}
    for line in stream.read_text().splitlines() if stream.exists() else []:
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "TOOL_CALL_RESULT":
            out.append(as_text(ev.get("content") or ev.get("result")))
        for part in (ev.get("message") or {}).get("content") or [] if ev.get("type") in ("assistant", "user") else []:
            if not isinstance(part, dict):
                continue
            if part.get("type") == "tool_use" and part.get("name") == "Read":
                paths[part["id"]] = (part.get("input") or {}).get("file_path", "")
            if part.get("type") == "tool_result":
                path = "" if part.get("is_error") else paths.get(part.get("tool_use_id"), "")
                out.append(path + "\n" + as_text(part.get("content")))
    if out or record["phase"].startswith("cc-"):
        return "\n".join(out), "seen"
    return "\n".join(f"{c.get('recordName')} {c.get('webUrl')}" for c in record.get("citations") or []), "cited"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions", default="questions_v2.jsonl")
    ap.add_argument("--out", default="b7v3")
    args = ap.parse_args()
    root = HERE.parents[1] / "reports" / args.out
    qs = {q["id"]: q for q in map(json.loads, (HERE / args.questions).read_text().splitlines())}
    rows = []
    for g in map(json.loads, (root / "graded.jsonl").read_text().splitlines()):
        if g["arm"] == "cc-closed":
            continue
        folder = root / g["repeat"] / g["arm"]
        record = json.loads((folder / f"{g['id']}.json").read_text())
        text, how = evidence(folder / f"{g['id']}.stream.jsonl", record)
        text = unquote(text)
        flat = squash(re.sub(r"(?m)^\s*\d+[\t→:|-]", "", text))
        sources = qs[g["id"]]["sources"]
        seen = [bool((i := identifier(s)) and found(i, text)) for s in sources]
        rows.append({"id": g["id"], "type": g["type"], "setup": g["arm"], "repeat": g["repeat"], "evidence": how,
                     "source_seen": any(seen), "all_sources_seen": all(seen),
                     "quote_seen": any(squash(s["quote"]) in flat for s in sources if s.get("quote")),
                     "judge_a": g["judge_a"]})
    (root / "source_hits.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    groups = defaultdict(list)
    for r in rows:
        groups[r["setup"], "all"].append(r)
        groups[r["setup"], r["type"]].append(r)
    report: dict = defaultdict(dict)
    for (setup_name, kind), rs in sorted(groups.items()):
        counts = Counter(("right" if r["judge_a"] == 1 else "wrong") + ("_seen" if r["source_seen"] else "_not_seen")
                         for r in rs)
        report[setup_name][kind] = {"n": len(rs), "share_seen": round(sum(r["source_seen"] for r in rs) / len(rs), 3),
                                    "evidence": sorted({r["evidence"] for r in rs}),
                                    **{k: counts[k] for k in ("right_seen", "right_not_seen", "wrong_seen", "wrong_not_seen")}}
    (root / "source_hits.json").write_text(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
