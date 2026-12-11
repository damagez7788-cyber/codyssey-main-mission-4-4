#!/usr/bin/env bash
set -euo pipefail
# 4-4에서만 프로세스별 RSS/CPU/스레드를 기록. 4-3의 시스템 전체 지표와 구분.
exec python3 /opt/codyssey/observe.py "$1" --seconds "$2" --out "$3"
