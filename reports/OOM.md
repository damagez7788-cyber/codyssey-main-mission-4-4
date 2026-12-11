# [Bug] 메모리 누적에 따른 MemoryGuard 자체 보호 종료

강준권 · 2026-12-11 · 공식 제공 바이너리 미수정 · 작성·실행 지원: 루미짱(Codex).

## 1. Description (현상 설명)

격리 Linux 컨테이너의 agent-admin으로 실행했습니다. CPU_MAX_OCCUPY=100, MULTI_THREAD_ENABLE=false를 고정하고 MEMORY_LIMIT만 50→100MB로 바꿨습니다. 각각 약 6초와 12초 뒤 메모리 임계 초과·자체 종료 로그와 함께 종료되었습니다.

## 2. Evidence & Logs (증거 자료)

| 실험 | MEMORY_LIMIT(MB) | CPU_MAX_OCCUPY(%) | 다중 스레드 | 관찰/생존(s) | 자연 종료 | 관찰 RSS(KiB) |
|---|---:|---:|---|---:|---|---|
| oom50 | 50 | 100 | false | 6.04 | -9 | 21180~46784 |
| oom100 | 100 | 100 | false | 12.08 | -9 | 21236~98048 |

RSS는 운영체제에서 관찰한 실제 상주 메모리(KiB)이며 앱의 Current Heap/MB와 같은 수치가 아닙니다. 1초 샘플 사이에서 종료되므로 마지막 RSS를 종료 순간의 최고값으로 단정하지 않습니다. 두 실험의 monitor.sh→observe.py CSV는 [50MB](../evidence/oom50/usage.csv)·[100MB](../evidence/oom100/usage.csv), 프로세스 출력은 각 폴더 ps.txt, 설정·종료 기록은 result.json입니다.

```text

2026-12-11 00:18:53,797 [INFO] [MemoryWorker] Current Heap: 25MB
2026-12-11 00:18:56,817 [INFO] [MemoryWorker] Current Heap: 50MB
2026-12-11 00:18:59,856 [INFO] [MemoryWorker] Current Heap: 75MB
2026-12-11 00:19:02,885 [INFO] [MemoryWorker] Current Heap: 100MB
2026-12-11 00:19:02,886 [CRITICAL] [MemoryGuard] Memory limit exceeded (100MB >= 100MB) / (Recommend Over 256MB)
2026-12-11 00:19:02,886 [CRITICAL] [MemoryGuard] Self-terminating process 2045 to prevent system instability.
```

## 3. Root Cause Analysis (원인 분석)

앱은 Current Heap이 25→50→75→100MB로 증가했다고 기록했고, 실제 RSS도 관찰 구간에서 증가했습니다. 임계 초과 직후 MemoryGuard가 Self-terminating을 기록했습니다. 프로세스 종료 시그널은 SIGKILL(-9)입니다. -9만으로 커널 OOM killer를 단정하지 않았습니다. 같은 컨테이너 cgroup의 memory.events는 실험 뒤 oom=0, oom_kill=0이었습니다. 이 증거에서는 앱 내부의 메모리 보호 종료가 원인으로 뒷받침됩니다. 호스트 전체 커널 OOM 이력을 조사한 결과라고 확대하지 않습니다.

## 4. Workaround & Verification (조치 및 검증)

MEMORY_LIMIT 50→100MB 변경으로 종료까지 약 6.04→12.08초로 늘었습니다. 한도를 높이는 일은 누적을 제거하는 근본 해결이 아니며, 무제한 생존·운영 안전성을 보장하지 않습니다. 수정이 금지된 제공 앱은 그대로 두고 환경값만 변경했습니다. 실제 서비스라면 누적 데이터의 수명·해제 지점을 소유 코드에서 검토해야 합니다.
