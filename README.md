# 시스템 장애 원인 관찰과 전후 비교

강준권 · 본과정 4-4 · 2026-12-11.

공식 agent-app-leak.zip의 원본을 수정하지 않고 격리 컨테이너의 일반 계정으로 실행했습니다. 메모리 보호 종료·CPU 보호 종료·동시 자원 대기를 실제 관찰하고 환경변수 변경 전후를 비교했습니다. 바이너리 역분석은 하지 않았습니다.

- [메모리 보고서](reports/OOM.md): 50→100MB, 약 6→12초 후 내부 보호 종료.
- [CPU 보고서](reports/CPU.md): 작업 상한 100→10%, 보호 종료와 50초 관찰 생존 비교. top 0.1초 실제 순간 부하 포함.
- [교착 보고서](reports/Deadlock.md): 다중 스레드 true/false, 자원 보유·대기 로그와 실제 스레드 정체 비교.
- [실험별 설정·수치](evidence/summary.json), [원본 해시](evidence/provided-manifest.md), [커널 메모리 이벤트·설치 해시](evidence/kernel-and-binary.txt).

`observe.py`는 현재 사용자 소유 공식 앱 PID의 RSS(KiB)·CPU(1코어=100%)·스레드 대기 함수를 CSV로 읽습니다. `/proc` 운영 지표만 읽으며 키·프로세스 메모리 내용·내부 코드를 읽지 않습니다. 부모는 실행 포장 프로세스일 수 있어 실제 작업 자식 PID를 선택했습니다. `monitor.sh`는 이 프로세스별 수집기를 실행하며, 4-3의 시스템 전체 관제와 단위를 구분합니다. run_trial.py는 앱과 수집기의 시작·설정·관찰 제한·소유 프로세스 정리를 담당합니다.

## 과제 목표와 확인 위치

프로그램이 멈췄을 때 메모리가 늘어난 경우, CPU를 많이 쓴 경우, 서로 기다린 경우를 구분했습니다. 각 실험에서 무엇을 바꿨고 무엇을 실제로 측정했는지 함께 읽습니다.

### 1. 메모리 구조와 누적이 시스템에 미치는 영향

프로그램은 함수 호출에 필요한 정보를 스택에 두고, 실행 중에 필요한 객체를 힙에 할당합니다. 필요가 끝난 메모리를 계속 붙잡고 있으면 다른 프로그램이 쓸 여유가 줄고, 디스크로 데이터를 옮기는 작업이나 강제 종료가 생길 수 있습니다. 앱이 보고한 힙 크기와 실제 물리 메모리에 올라온 양인 **RSS**는 서로 다른 지표입니다.

**구현 내용 및 확인 방법**

앱의 메모리 한도를 50MB에서 100MB로 바꾸자 종료까지 약 6초에서 12초로 늘었습니다. 내부 보호 로그와 격리 환경의 `oom_kill=0`을 함께 확인했습니다. 이 결과는 앱의 자체 보호 종료를 뒷받침하며 어떤 객체가 누수됐는지까지 확정하지는 못합니다.

**관련 소스코드**

- [메모리 측정 · `observe.py` 5~16줄](https://github.com/damagez7788-cyber/codyssey-main-mission-4-4/blob/main/observe.py#L5-L16)
- [한도별 실측값 · `reports/OOM.md` 9~16줄](https://github.com/damagez7788-cyber/codyssey-main-mission-4-4/blob/main/reports/OOM.md?plain=1#L9-L16)
- [보호 종료의 근거와 대응 · `reports/OOM.md` 28~34줄](https://github.com/damagez7788-cyber/codyssey-main-mission-4-4/blob/main/reports/OOM.md?plain=1#L28-L34)

### 2. CPU를 한 프로그램이 오래 쓰면 느려지는 이유

운영체제는 실행할 일을 여러 프로그램에 나누어 배정합니다. 한 프로그램이 CPU를 오래 사용하면 다른 작업이 실행될 순서를 기다려 응답이 늦어질 수 있습니다. 앱의 부하 설정값과 운영체제가 관측한 실제 사용률을 구분해야 합니다.

**구현 내용 및 확인 방법**

같은 부하 설정에서도 측정 간격에 따라 짧은 사용량 상승이 가려집니다. 추가 실험에서 1초 표본의 최고값 4%와 0.1초 간격 `top`의 최고값 50%를 비교합니다. 두 수치는 이 실험의 프로세스 기준이며 전체 컴퓨터 사용률로 해석하지 않습니다.

**관련 소스코드**

- [CPU 사용률 계산 · `observe.py` 49~54줄](https://github.com/damagez7788-cyber/codyssey-main-mission-4-4/blob/main/observe.py#L49-L54)
- [설정과 측정 간격 비교 · `reports/CPU.md` 9~17줄](https://github.com/damagez7788-cyber/codyssey-main-mission-4-4/blob/main/reports/CPU.md?plain=1#L9-L17)
- [부하를 낮춘 결과 · `reports/CPU.md` 37~39줄](https://github.com/damagez7788-cyber/codyssey-main-mission-4-4/blob/main/reports/CPU.md?plain=1#L37-L39)

### 3. 두 작업이 서로 기다리는 교착상태 진단하기

**교착상태**는 각 작업이 자원을 하나씩 잡은 채 상대방이 가진 자원을 기다려 진행할 수 없는 상태입니다. 첫 스레드는 메모리 A를 가진 채 소켓 B를 기다리고, 두 번째 스레드는 B를 가진 채 A를 기다렸습니다. CPU 사용량이 낮아도 이 상태는 계속될 수 있습니다.

**구현 내용 및 확인 방법**

프로세스가 남아 있는지 확인하고 스레드의 대기 위치와 앱 로그를 대조합니다. `futex_do_wait`만으로 교착을 확정할 수 없어 두 자원의 보유·대기 방향을 함께 확인했습니다. 다중 스레드를 끈 비교 실험에서는 같은 순환 대기가 관찰되지 않았습니다.

**관련 소스코드**

- [스레드 대기 위치 수집 · `observe.py` 12~16줄](https://github.com/damagez7788-cyber/codyssey-main-mission-4-4/blob/main/observe.py#L12-L16)
- [스레드 대기 증거 · `reports/Deadlock.md` 9~16줄](https://github.com/damagez7788-cyber/codyssey-main-mission-4-4/blob/main/reports/Deadlock.md?plain=1#L9-L16)
- [서로 기다린 자원 · `reports/Deadlock.md` 35~37줄](https://github.com/damagez7788-cyber/codyssey-main-mission-4-4/blob/main/reports/Deadlock.md?plain=1#L35-L37)
- [비교 실험 · `reports/Deadlock.md` 47~49줄](https://github.com/damagez7788-cyber/codyssey-main-mission-4-4/blob/main/reports/Deadlock.md?plain=1#L47-L49)

### 4. 동료가 재현할 수 있는 장애 기록과 GitHub Issue 작성법

GitHub Issue는 동료와 한 문제의 원인과 조치를 함께 추적하는 게시물입니다. 제목에는 증상을 적고 본문에는 누가, 언제, 어디서, 무엇을, 어떻게 겪었는지와 왜 그렇게 판단했는지를 구분해 적습니다. 확인된 로그와 추정 원인을 나누면 동료가 같은 조건으로 검증하기 쉽습니다.

**구현 내용 및 확인 방법**

메모리 사례라면 ‘50MB 설정에서 약 6초 뒤 앱 종료’로 제목을 잡습니다. 본문에는 실행 계정·격리 환경, 시작 후 경과 시간, 재현 설정, 보호 종료 로그, 한도를 바꾼 결과를 붙입니다. 아래 링크는 이슈 작성에 사용할 저장소의 보고서입니다.

**관련 소스코드**

- [세 가지 장애 보고서 · `evidence/alert-and-reports.md` 3~10줄](https://github.com/damagez7788-cyber/codyssey-main-mission-4-4/blob/main/evidence/alert-and-reports.md?plain=1#L3-L10)
- [실험 조건과 결과 · `reports/OOM.md` 5~14줄](https://github.com/damagez7788-cyber/codyssey-main-mission-4-4/blob/main/reports/OOM.md?plain=1#L5-L14)
- [경고 판정 · `observe.py` 17~27줄](https://github.com/damagez7788-cyber/codyssey-main-mission-4-4/blob/main/observe.py#L17-L27)
- [경고와 대응 기준 · `evidence/alert-and-reports.md` 12~22줄](https://github.com/damagez7788-cyber/codyssey-main-mission-4-4/blob/main/evidence/alert-and-reports.md?plain=1#L12-L22)

## 재현 방법과 명령어 해석

전용 컨테이너의 `/etc/codyssey-lab-id`가 맞고 agent-admin 계정이며, 앞 미션의 /srv/agent-app·키 파일·로그 권한이 준비되어야 합니다. 공식 바이너리를 /srv/agent-app/agent-leak-app에 설치하고 observe.py를 /opt/codyssey/observe.py, monitor.sh를 /srv/agent-app/diagnosis/monitor.sh로 설치합니다. 포트 15034를 쓰는 이전 앱은 소유한 정확한 PID를 확인해 먼저 종료합니다. 실제 업무 서버에는 이 실습을 실행하지 않습니다.

```sh
python3 run_trial.py 새실험이름 100 100 false 50
```

python3는 Python 실행기, run_trial.py는 실험 수집기, 뒤의 값은 차례로 새 결과 폴더 이름·메모리 한도(MB)·CPU 작업 상한(%)·다중 스레드 사용 여부·관찰 제한(초)입니다. 기존 결과 폴더는 덮어쓰지 않습니다. MEMORY_LIMIT 허용 범위는 50~512, CPU_MAX_OCCUPY는 10~100, 관찰은 2~180초입니다. 소스 환경변수 4종과 AGENT_LOG_DIR도 수집기에서 절대 경로로 고정합니다. API 키 내용은 기록하지 않습니다.

자연 종료 -9는 SIGKILL, -15는 SIGTERM입니다. ended_by_observer=true는 정해 둔 관찰 시간이 끝나 수집기가 종료한 경우로, 앱 자체 오류 종료와 구분합니다. 앱 로그의 Heap/Load와 OS의 RSS/CPU는 같은 수치가 아닙니다. Linux 기록 시각은 UTC이고 한국시간은 +9시간입니다. 본 실습의 임시 조치는 근본적인 결함 수정이나 실제 서비스 운영 검증을 뜻하지 않습니다.

## 설명 연습

1. MemoryGuard 종료와 커널 OOM killer를 어떻게 구분했나요?
2. 프로세스 CPU 50%와 전체 8코어 CPU 50%는 왜 다르나요?
3. futex 대기만으로 교착을 확정하면 왜 안 되나요?
4. 자원 보유·대기 고리와 동시 실행 끄기의 효과를 설명해 보세요.

실제 실행 기록은 evidence/에 보존했습니다. GitHub Issue 등록과 코디세이 공식 제출·평가는 별도 단계입니다. 스케줄링 알고리즘 추론 보너스는 수행하지 않았습니다.

## 장애 조기 탐지와 재실행 결과 판정

아래 임계치는 이 실습의 시작 기준입니다. 서비스 사용량과 정상 기준치를 확보한 뒤 운영 임계치를 정합니다.

| 문제 | 로그·알림 시작 기준 | 치명도와 장기 예방 |
| --- | --- | --- |
| 메모리 증가 | RSS가 설정 MEMORY_LIMIT의 80%를 3회 연속 초과하며 증가하면 경고, 95% 또는 비정상 종료 즉시 알림 | 프로세스가 종료되면 높음. 입력 크기를 제한하고 반복 작업의 메모리 해제를 검증하며 컨테이너 격리와 제한을 유지 |
| CPU | 1초 평균과 top의 순간값을 구분하고 기준을 3회 연속 넘으면 알림. CPU 제어 메시지와 같은 시각의 로그를 대조 | 요청 지연만 있으면 중간, 프로세스가 종료되면 높음. 작업별 시간 제한·처리량 제한·장기 부하 시험 |
| 교착 | 10초 이상 완료 로그가 없고 여러 스레드가 futex 대기 상태를 반복하면 경고. 어느 스레드가 무엇을 소유·대기하는지 로그로 확인 | 계속 실행되지만 작업이 끝나지 않으면 높음. 락 획득 순서를 통일하고 테스트 제한 시간 및 스레드 덤프를 둠 |

우선순위는 실제 종료와 사용자가 체감하는 장애를 우선하고, 이후 RSS/CPU 추이와 이벤트 시각을 맞춥니다. 메모리 한도와 프로세스 SIGKILL이 함께 관찰돼도 커널 OOM인지 앱이 내린 종료인지는 cgroup memory.events, 커널 로그, 상위 프로세스 로그를 확인한 뒤 판단합니다. 단일 측정은 장기 재현률이 아닙니다. 아래 표는 evidence/summary.json에 기록된 실측이며 종료 시각은 시험 시작 이후입니다.

| 관찰 | 설정과 결과 | 근거 |
| --- | --- | --- |
| OOM 조건 비교 | MEMORY_LIMIT=50에서 6.04초/-9, 100에서 12.08초/-9 | evidence/oom50/usage.csv, evidence/oom100/result.json |
| CPU 조건 비교 | CPU_MAX_OCCUPY=10에서 50.49초 관찰 종료, 100에서 24.15초/-15, 같은 100의 추가 관찰은 37.22초/-15 | evidence/cpu10/result.json, evidence/cpu100/result.json, evidence/cpu-highres/top.txt |
| 교착 분리 | 낮은 CPU 설정에서 다중 스레드 55.32초 관찰 종료, 마지막 3스레드 futex 대기 | evidence/deadlock-lowcpu/result.json과 app.log |

재수행은 기존 보고서의 기준 설정을 기록한 뒤 하나의 값만 바꾸고 같은 제한 시간으로 최소 3회 비교합니다. run_trial.py를 격리 실습에서 실행하고, CSV 헤더에 맞춰 시간·RSS KiB·CPU %(코어 기준)·스레드/대기·종료를 대조합니다. top -b -n 1 -p PID는 한 번의 프로세스 스냅샷입니다. 종료 직전 1초 표본과 마지막 exit 값을 보관하며, 원인 판단에 필요한 로그가 없으면 증거가 부족한 것으로 표기합니다. 실패 사례는 이슈 제목에 증상을 쓰고 본문에 설정·재현·실측·영향과 근거 파일을 연결하며 memory/cpu/thread 라벨로 구분합니다. 최종 확인은 같은 입력에서 완료율·종료 원인·정상 시 처리량을 비교합니다.

[GitHub에 공개한 장애 3종 보고서와 실제 경고 조건](evidence/alert-and-reports.md)에서 링크·OBS_WARN 동작·심각도별 우선 조치를 확인할 수 있습니다.
