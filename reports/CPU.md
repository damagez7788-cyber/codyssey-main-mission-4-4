# [Bug] CPU 작업 부하 상승에 따른 자체 보호 종료

강준권 · 2026-12-11 · 공식 제공 바이너리 미수정 · 작성·실행 지원: 루미짱(Codex).

## 1. Description (현상 설명)

MEMORY_LIMIT=512, MULTI_THREAD_ENABLE=false를 고정했습니다. CPU_MAX_OCCUPY=100에서는 CPU 작업 로그 값이 상승하다 CPU Threshold Violated가 나온 직후 SIGTERM(-15)으로 종료됐습니다. CPU_MAX_OCCUPY=10으로 낮춘 비교에서는 부하 상승/냉각이 반복됐고 50초 관찰 동안 살아 있었습니다.

## 2. Evidence & Logs (증거 자료)

| 실험 | MEMORY_LIMIT(MB) | CPU_MAX_OCCUPY(%) | 다중 스레드 | 관찰/생존(s) | 자연 종료 | 관찰 RSS(KiB) |
|---|---:|---:|---|---:|---|---|
| cpu100 | 512 | 100 | false | 24.15 | -15 | 21276~21336 |
| cpu-highres | 512 | 100 | false | 37.22 | -15 | 21428~21488 |
| cpu10 | 512 | 10 | false | 50.49 | 관찰 종료까지 생존; 수집기가 종료 | 21192~431040 |

앱 로그의 Current Load와 운영체제 CPU 측정을 구분합니다. 1초 간격 CSV에서 cpu100의 최고값은 6.0%, cpu-highres는 4.0%입니다. 짧은 순간 부하가 평균에 가려질 수 있어 **표준 top을 0.1초 간격으로 추가 실행**했고 동일 프로세스에서 최고 50.0%를 확인했습니다. 이 값은 1개 코어가 100%인 프로세스 지표이며 4-3의 전체 8코어 합계 사용률과 직접 비교하지 않습니다. 두 시도 간 종료 시간 차이는 런타임·부하 변화에 따른 실제 관측값입니다.

```text
2026-12-11 00:22:58,861 [INFO] [CpuWorker] Current Load: 24.77%
2026-12-11 00:23:01,962 [INFO] [CpuWorker] Current Load: 25.42%
2026-12-11 00:23:05,063 [INFO] [CpuWorker] Current Load: 25.88%
2026-12-11 00:23:08,163 [INFO] [CpuWorker] Current Load: 28.99%
2026-12-11 00:23:11,265 [INFO] [CpuWorker] Current Load: 29.72%
2026-12-11 00:23:14,365 [INFO] [CpuWorker] Current Load: 32.70%
2026-12-11 00:23:17,466 [INFO] [CpuWorker] Current Load: 41.76%
2026-12-11 00:23:20,567 [INFO] [CpuWorker] Current Load: 50.00%
2026-12-11 00:23:20,668 [CRITICAL] [CpuWorker] CPU Threshold Violated! (50.00000000000001%).
```

[고해상도 실제 top 출력](../evidence/cpu-highres/top.txt) · [원래 CPU 실행 로그](../evidence/cpu100/app.log) · [낮춘 설정 실행 로그](../evidence/cpu10/app.log). top 첫 프레임은 누적값일 수 있어 후속 반복 프레임도 함께 보존했습니다.

## 3. Root Cause Analysis (원인 분석)

제공 앱은 작업 부하를 올리다 약 50% 이상에서 CPU Threshold Violated를 출력하고 종료됐습니다. 종료 -15만으로 보호 정책을 확정하지 않고 직전 앱 로그와 실제 CPU 관측을 함께 사용했습니다. CPU_MAX_OCCUPY는 이번 실행에서 작업 부하의 목표 상한처럼 동작했으며, 이를 보호 정책 자체의 임계값이라고 임의 해석하지 않습니다. 실제 지연 시간·처리량을 재지 않았으므로 정량적인 응답 성능 저하를 측정했다고 하지 않습니다.

## 4. Workaround & Verification (조치 및 검증)

CPU_MAX_OCCUPY를 100→10으로 낮췄을 때 5~10% 구간의 부하 로그와 냉각을 반복하며 50초 동안 보호 종료가 없었습니다. 이후 수집기가 종료했고 영구 안정성을 증명한 것은 아닙니다. 임계값을 올려 보호를 약화하는 조치는 하지 않았습니다. 다른 작업과의 경합·무제한 연산의 근본 해결을 대신하지 않습니다.
