# [Bug] 반대 순서의 두 자원 대기로 인한 작업 정체

강준권 · 2026-12-11 · 공식 제공 바이너리 미수정 · 작성·실행 지원: 루미짱(Codex).

## 1. Description (현상 설명)

MEMORY_LIMIT=512, CPU_MAX_OCCUPY=10을 고정하고 MULTI_THREAD_ENABLE=true/false를 비교했습니다. true에서는 PID가 살아 있으나 세 스레드가 futex에서 기다리고 RSS·CPU·작업 로그가 정체됐습니다. false 비교에서는 메모리/CPU 작업 로그가 계속 진행됐습니다.

## 2. Evidence & Logs (증거 자료)

| 실험 | MEMORY_LIMIT(MB) | CPU_MAX_OCCUPY(%) | 다중 스레드 | 관찰/생존(s) | 자연 종료 | 관찰 RSS(KiB) |
|---|---:|---:|---|---:|---|---|
| deadlock-lowcpu | 512 | 10 | true | 55.32 | 관찰 종료까지 생존; 수집기가 종료 | 21232~21280 |
| cpu10 | 512 | 10 | false | 50.49 | 관찰 종료까지 생존; 수집기가 종료 | 21192~431040 |

true 실험은 55초 관찰까지 자연 종료하지 않았고 수집기가 종료했습니다. 마지막 CSV에서 스레드 수는 3개이며 대기 지점은 `2263:futex_do_wait|2272:futex_do_wait|2273:futex_do_wait`입니다. 마지막 구간 RSS는 21,280KiB, CPU는 0%로 유지됐습니다. [PID·스레드 실제 ps 출력](../evidence/deadlock-lowcpu/ps.txt) · [관찰 CSV](../evidence/deadlock-lowcpu/usage.csv).

```text
2026-12-11 00:21:41,390 [WARNING] [System] CAUTION: Strict resource locking is enabled.
2026-12-11 00:21:46,391 [INFO] [Worker-Thread-1] Process Started. Attempting to lock [Shared_Memory_A]...
2026-12-11 00:21:46,391 [INFO] [AgentWorker][Worker-Thread-2] Process Started. Attempting to lock [Socket_Pool_B]...
2026-12-11 00:21:46,392 [INFO] [AgentWorker] Waiting for worker threads to complete transactions...
2026-12-11 00:21:46,392 [INFO] [AgentWorker][Worker-Thread-1] LOCK ACQUIRED: [Shared_Memory_A]. (Holding...)
2026-12-11 00:21:46,393 [INFO] [AgentWorker][Worker-Thread-2] LOCK ACQUIRED: [Socket_Pool_B]. (Holding...)
2026-12-11 00:21:46,393 [INFO] [AgentWorker][Worker-Thread-1] Processing critical data in Memory A...
2026-12-11 00:21:46,394 [INFO] [AgentWorker][Worker-Thread-2] Establishing network connections in Pool B...
2026-12-11 00:21:48,394 [INFO] [AgentWorker][Worker-Thread-1] Need resource [Socket_Pool_B] to finish job.
2026-12-11 00:21:48,395 [INFO] [AgentWorker][Worker-Thread-2] Need resource [Shared_Memory_A] to write logs.
2026-12-11 00:21:48,395 [INFO] [AgentWorker][Worker-Thread-1] WAITING for [Socket_Pool_B]... (Status: BLOCKED)
2026-12-11 00:21:48,395 [INFO] [AgentWorker][Worker-Thread-2] WAITING for [Shared_Memory_A]... (Status: BLOCKED)
```

초기 deadlock(MULTI_THREAD_ENABLE=true, CPU_MAX_OCCUPY=100) 실험은 CPU 보호가 먼저 종료시켜 교착 증거로 쓰지 않았습니다. 해당 기록도 evidence/deadlock/에 남겼습니다. CPU 설정을 낮춰 원인을 분리한 것이 deadlock-lowcpu 실험입니다.

## 3. Root Cause Analysis (원인 분석)

로그에서 Thread-1은 Shared_Memory_A를 보유한 채 Socket_Pool_B를 기다리고, Thread-2는 Socket_Pool_B를 보유한 채 Shared_Memory_A를 기다립니다. 보유·대기 관계가 순환하며 동시 정체를 뒷받침합니다. futex 대기만으로 교착을 주장하지 않았고, 자원 보유/요청 로그와 정체를 함께 근거로 삼았습니다. 소스·스택 역분석은 하지 않았습니다. 관찰 시간 범위에서 순환 대기와 교착에 부합하는 현상을 확인했으며 무한 시간의 정체를 직접 관찰했다고 표현하지 않습니다.

```mermaid
flowchart LR
  T1[Thread-1: A 보유] -->|B 요청·대기| T2[Thread-2: B 보유]
  T2 -->|A 요청·대기| T1
```

상호 배제는 한 번에 한 작업만 자원을 쓰는 것, 점유 대기는 가진 자원을 놓지 않고 다른 자원을 기다리는 것, 비선점은 다른 작업의 보유 자원을 임의로 빼앗지 않는 것, 순환 대기는 위 화살표처럼 대기가 고리를 이루는 것입니다.

## 4. Workaround & Verification (조치 및 검증)

MULTI_THREAD_ENABLE=false로 바꾸면 같은 메모리·CPU 설정의 cpu10 실험에서 로그와 RSS가 계속 변하고 50초 동안 같은 자원 순환 대기 로그가 나오지 않았습니다. 이 비교 범위에서 동시 실행을 끄는 회피를 확인했습니다. 영구적인 해결·무결함을 뜻하지 않습니다. 실제 소유 코드에서는 락 획득 순서를 통일하거나 제한 시간/취소 설계를 검토해야 합니다.
