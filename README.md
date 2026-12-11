# 시스템 장애 원인 관찰과 전후 비교

강준권 · 본과정 4-4 · 2026-12-11 · 작성·실행 지원: 루미짱(Codex).

공식 agent-app-leak.zip의 원본을 수정하지 않고 격리 컨테이너의 일반 계정으로 실행했습니다. 메모리 보호 종료·CPU 보호 종료·동시 자원 대기를 실제 관찰하고 환경변수 변경 전후를 비교했습니다. 바이너리 역분석은 하지 않았습니다.

- [메모리 보고서](reports/OOM.md): 50→100MB, 약 6→12초 후 내부 보호 종료.
- [CPU 보고서](reports/CPU.md): 작업 상한 100→10%, 보호 종료와 50초 관찰 생존 비교. top 0.1초 실제 순간 부하 포함.
- [교착 보고서](reports/Deadlock.md): 다중 스레드 true/false, 자원 보유·대기 로그와 실제 스레드 정체 비교.
- [실험별 설정·수치](evidence/summary.json), [원본 해시](evidence/provided-manifest.md), [커널 메모리 이벤트·설치 해시](evidence/kernel-and-binary.txt).

`observe.py`는 현재 사용자 소유 공식 앱 PID의 RSS(KiB)·CPU(1코어=100%)·스레드 대기 함수를 CSV로 읽습니다. `/proc` 운영 지표만 읽으며 키·프로세스 메모리 내용·내부 코드를 읽지 않습니다. 부모는 실행 포장 프로세스일 수 있어 실제 작업 자식 PID를 선택했습니다. `monitor.sh`는 이 프로세스별 수집기를 실행하며, 4-3의 시스템 전체 관제와 단위를 구분합니다. run_trial.py는 앱과 수집기의 시작·설정·관찰 제한·소유 프로세스 정리를 담당합니다.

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

실제 실행 기록을 보존했으며 준짱의 실행·구두 설명 연습을 완료했다고 기록하지 않습니다. GitHub Issue 등록과 코디세이 공식 제출·평가는 별도 단계입니다. 스케줄링 알고리즘 추론 보너스는 수행하지 않았습니다.
