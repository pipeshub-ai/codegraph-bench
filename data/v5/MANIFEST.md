# data/v5: B7, December 2026

`b7-reports.tar.gz`, unpacked into `reports/`:

| Path | What it holds |
| --- | --- |
| `b7v3/r<N>/<setup>/` | Every answer (`<id>.json`) and its transcript (`<id>.stream.jsonl`) |
| `b7v3/judge-a/`, `b7v3/judge-b/`, `b7v3/graded.jsonl`, `b7v3/results.json` | Both judges' grades and the means |
| `b7v3/numbers.json`, `post_checks.json`, `source_hits.json(l)` | Tables, paired differences and source hits, from `report_numbers.py`, `post_checks.py`, `source_hits.py` |
| `b7v3/leaked-originals/` | The 8 answers that read a sibling folder, before their reruns |
| `b7v2-regraded/` | The October answers under the December judges (`report_numbers.py` reads them) |
| `logs/b7v3-llm-calls.log` | The agent's token counts, one line per model call |

Local paths are replaced by `<bench>`, `<checkouts>` and `<home>`.

```bash
(cd data/v5 && sha256sum -c SHA256SUMS) && mkdir -p reports && tar -xzf data/v5/b7-reports.tar.gz -C reports
```
