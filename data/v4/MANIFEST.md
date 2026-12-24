# data/v4: B11 as published (PipesHub main + the path-search change)

The runs behind the post "Code Graph vs grep for Claude Code: PipesHub vs Graphify" (runs 2026-12-23/24). B11's
answer keys did not change: they are `truth-b11.tar.gz` in `data/v2/` (`./bootstrap.sh data4` checks both and
unpacks the keys).

| Asset | What it holds |
| --- | --- |
| `b11-reports.tar.gz` | One folder per codebase and model, `b11-vscode-<model>` and `b11-django32-<model>`, with the six runs behind the post: Claude Code alone (`r1`, `r2`), + Graphify 0.9.132 (`r3`, `r4`) and + PipesHub on the `b11` pin (`r5`, `r6`), all with Claude Code 2.1.357 at medium effort. Each run is `r<N>/runs/<arm>/<id>.json` (the answer, tokens, time, cost); `RUNS.md` maps them. `scored*.jsonl` scores every answer; `results*.json` is the mean over all runs (`-strip-src` for VS Code): the post's accuracy and tokens. The post's cost is each setup's first run (`r1`, `r3`, `r5`). `b11-timing/`: `timing.json` gives each setup's mean seconds on 60 questions per model, measured one run at a time with 8 in flight, and the `main-*-b13-time-*` folders it comes from; `main-vscode-sonnet-b13-anchor` is a 30-question check of the API's speed. All Django timings, and VS Code Sonnet and Opus alone and Graphify timings, overlapped other runs on the machine. |
| `SHA256SUMS` | Checksum of the archive. |

Agent transcripts (`*.stream.jsonl`) are not included. Local paths and the private snapshot repositories' owner are
replaced by `<bench>` and `<you>/codegraph-snapshot-`.
