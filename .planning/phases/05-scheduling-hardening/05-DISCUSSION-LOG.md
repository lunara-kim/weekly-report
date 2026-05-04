# Phase 5: Scheduling & Hardening - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-24
**Phase:** 05-scheduling-hardening
**Areas discussed:** Task Scheduler 등록 방법, run.log 성공/실패 포맷, bat 파일 출력 캡처

---

## Task Scheduler 등록 방법

| Option | Description | Selected |
|--------|-------------|----------|
| schtasks.exe 스크립트 | setup_task.bat 하나로 자동 등록. 한 번 실행으로 완료, 재등록도 동일하게 | ✓ |
| XML export/import | TaskScheduler XML 파일 제공 후 사용자가 GUI에서 import. 문서화는 되지만 수동 단계 필요 | |
| 수동 가이드만 | README에 단계별 스크린샷 + schtasks.exe 콘솔 명령어 포함. 코드는 없음 | |

**User's choice:** schtasks.exe 스크립트

---

## Task Scheduler 실행 조건

| Option | Description | Selected |
|--------|-------------|----------|
| 로그온 중에만 실행 | 목요일 16시는 업무 시간이라 대부분 로그온 상태. 비밀번호/관리자 권한 불필요 | ✓ |
| 로그온 여부 무관하게 실행 | PC는 켜져 있지만 잠김이라도 가능. 관리자 권한 + 비밀번호 저장 필요 | |

**User's choice:** 로그온 중에만 실행

---

## Task Scheduler 실패 시 재시도

| Option | Description | Selected |
|--------|-------------|----------|
| 재시도 없음 | 주간 1회 보고서라 실패 시 run.log 확인 후 수동 재실행. 재시도는 선행 문제(GitLab 다운) 해결 후에 하는 게 안전 | ✓ |
| 30분 후 1회 재시도 | Slack/GitLab 일시적 장애에 대비. Task Scheduler 설정에서 재시도 간격/횟수 지정 | |

**User's choice:** 재시도 없음

---

## run.log 성공/실패 요약 라인

| Option | Description | Selected |
|--------|-------------|----------|
| 현재 포맷으로 충분 | 이미 시작/완료/오류 로그 있음. 수동으로 run.log 보면 편집 가능 | ✓ |
| RESULT 요약 라인 추가 | `grep 'RESULT'`로 결과만 빠르게 확인 가능. 실패 시 ok/fail 플래그 명확 | |

**User's choice:** 현재 포맷으로 충분

---

## run.log 로그 회전(rotation)

| Option | Description | Selected |
|--------|-------------|----------|
| 회전 없음 (append 무한) | 주 1회 로그라 연간 ~52회. 파일 커지는 실질적 문제 없음 | ✓ |
| TimedRotatingFileHandler (1년 주기) | RotatingFileHandler로 매년 새 파일로 교체, 이전 로그 1개 보존. 코드 변경 필요 | |

**User's choice:** 회전 없음

---

## bat 파일 stdout/stderr 처리

| Option | Description | Selected |
|--------|-------------|----------|
| main.py 로깅에만 맡기기 | bat은 간단한 launcher만. Python이 run.log에 다 쓰기 때문에 중복 리다이렉트 불필요 | ✓ |
| bat에서 >> run.log 2>&1 추가 | Python 내부 로거 외에 bat 레벨 메시지도 캡처. 로그 중복/포맷 혼잡 가능성 있음 | |

**User's choice:** main.py 로깅에만 맡기기

---

## Claude's Discretion

- `schtasks.exe` 정확한 플래그 조합 (트리거, missed-run 설정)
- `setup_task.bat` 내 작업 이름 문자열
- bat 내 venv python.exe 절대경로 계산 방법

## Deferred Ideas

- 로그 회전(TimedRotatingFileHandler) — 실용적 문제 없으므로 v2로 연기
- Task Scheduler 실패 시 재시도 — 수동 재실행으로 충분
- RESULT 요약 라인 — 현재 포맷으로 충분
