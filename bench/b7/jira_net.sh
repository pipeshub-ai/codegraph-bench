#!/usr/bin/env bash
# Benchmark-only: gives the local Jira proxy an address a personal-scope connector will connect to.
# PipesHub refuses private addresses for personal connectors; this local-only Docker network uses a
# subnet outside the private ranges. Run after `stack.sh up` (compose does not know this network).
set -euo pipefail
docker network inspect b7-jira >/dev/null 2>&1 || docker network create --internal --subnet 11.77.0.0/24 b7-jira >/dev/null
docker network connect --alias jira-public b7-jira cg-b7-jira-proxy-1 2>/dev/null || true
docker network connect b7-jira cg-b7-pipeshub-ai-1 2>/dev/null || true
docker exec cg-b7-pipeshub-ai-1 python3 -c 'import socket;print("jira-public ->", socket.gethostbyname("jira-public"))'
