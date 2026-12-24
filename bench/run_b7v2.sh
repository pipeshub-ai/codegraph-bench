#!/usr/bin/env bash
# B7: the user-style questions through seven Claude Code setups and PipesHub's agent, then two-judge grading.
#   Claude Code (Sonnet, one prompt) x {plain, graphify, pipeshub-code, pipeshub, dump, history, closed}: 3 repeats
#   PipesHub's own agent x {code-only, with-company} on the same instance: 2 repeats
# Build the folders first: checkout.sh graphify history dump
# Each step waits until CPU and memory are both under 85%.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); cd "$HERE/b7"
. "$HERE/env.sh"   # PY, MODELS_JSON, PIPESHUB_SRC
Q=${Q:-questions_v2.jsonl} OUT=${OUT:-b7v2}
gate() { while :; do c=$(vmstat 3 2 | tail -1 | awk '{print 100-$15}'); m=$(free | awk '/Mem/{printf "%d", $3/$2*100}');
  [ "$c" -lt 85 ] && [ "$m" -lt 85 ] && return; echo "$(date +%T) waiting: cpu $c% mem $m%"; sleep 60; done; }
L=../../reports/logs; mkdir -p $L
S=${B7G_SCRATCH:-$ROOT/bench/work/b7g}
# Claude Code can read outside its working folder, so with LOCK=1 one setup runs at a time and every
# other folder under $S is closed to it: no setup can read another's history or exported records.
folder() { case $1 in graphify) echo kafka;; dump) echo kafka-dump;; history) echo kafka-full;; closed) echo empty;; *) echo kafka-nograph;; esac; }
lock() { for d in "$S"/*/; do [ "$(basename "$d")" = "$1" ] || chmod 000 "$d"; done; }
unlock() { for d in "$S"/*/; do [ -d "$d" ] && chmod 755 "$d"; done; return 0; }
trap unlock EXIT
ask() { gate; $PY -u ask_cc.py $1 --questions $Q --out $OUT --repeat $2 --jobs "${JOBS:-2}" >> $L/$OUT-cc-$1.log 2>&1; }
for r in $(seq 1 "${REPEATS:-3}"); do
  for a in ${CC_ARMS:-plain graphify pipeshub-code pipeshub dump history closed}; do
    if [ "${LOCK:-1}" = 1 ]; then lock "$(folder $a)"; ask $a $r; unlock; else ask $a $r & fi
  done
  wait; echo "$(date +%T) cc repeat $r done"
done
for r in $(seq 1 "${AGENT_REPEATS:-2}"); do
  for p in with-company code-only; do gate; $PY -u ask.py $p --questions $Q --out $OUT --repeat $r --jobs 3 >> $L/$OUT-agent-$p.log 2>&1 & done
  wait; echo "$(date +%T) agent repeat $r done"
done
$PY -u grade_v2.py --questions $Q --out $OUT > $L/$OUT-grade.log 2>&1; echo "$(date +%T) graded rc=$?"
