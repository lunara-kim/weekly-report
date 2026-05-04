---
phase: "05"
plan: "01"
subsystem: scheduling
tags: [bat, task-scheduler, launcher, windows, scheduling]
dependency_graph:
  requires: [04-02-SUMMARY.md]
  provides: [run_report.bat, setup_task.bat]
  affects: [Task Scheduler, Windows OS]
tech_stack:
  added: []
  patterns:
    - "%~dp0 기반 절대경로 계산"
    - "schtasks XML export→patch→import (StartWhenAvailable)"
    - "exit /b %ERRORLEVEL% exit code 전파"
key_files:
  created:
    - run_report.bat
    - setup_task.bat
  modified: []
decisions:
  - "D-05: bat 런처는 cd /d + venv python 절대경로만 담당 — 로깅/비즈니스 로직은 main.py에 위임"
  - "D-06: bat에서 >> run.log 리다이렉트 없음 — main.py setup_logging() FileHandler가 담당"
  - "D-07: exit /b %ERRORLEVEL%로 Python exit code 0/1을 Task Scheduler까지 전파"
  - "D-04: StartWhenAvailable=true를 schtasks XML export→PowerShell 수정→import 방식으로 설정 (schtasks.exe가 직접 지원하지 않으므로)"
  - "D-02: /RL LIMITED로 관리자 권한 없이 로그온 사용자 세션에서 실행"
  - "D-01: setup_task.bat은 멱등 — 기존 작업 삭제 후 재등록"
metrics:
  duration: "1m 3s"
  completed: "2026-04-24"
  tasks_completed: 2
  files_created: 2
  files_modified: 0
---

# Phase 5 Plan 01: Scheduling Bat Files Summary

**One-liner:** `run_report.bat` venv 런처 + `setup_task.bat` Task Scheduler 등록 스크립트 (목요일 16:00 KST, StartWhenAvailable missed-run catch-up)

## What Was Built

### run_report.bat
프로젝트 루트에 위치하는 최소 런처 배치 파일. Task Scheduler가 이 파일을 실행 진입점으로 사용한다.

핵심 설계:
- `cd /d "%~dp0"`: bat 파일 위치(프로젝트 루트)로 이동 → `main.py`의 `BASE_DIR = Path(__file__).parent` 가 올바른 절대경로를 계산
- `"%~dp0.venv\Scripts\python.exe" main.py`: CLAUDE.md Critical Rules — "Always use absolute path to venv python.exe in the task action"
- `exit /b %ERRORLEVEL%`: Python exit code 0(성공)/1(오류)를 그대로 반환 → Task Scheduler 실행 이력에 성공/실패 기록
- 로그 리다이렉트 없음(D-06): `main.py`의 `setup_logging()` FileHandler(append, cp949)가 `run.log`에 기록

### setup_task.bat
Windows Task Scheduler에 `Weekly_Report_Bot` 작업을 등록하는 멱등 스크립트.

핵심 설계:
- **멱등(D-01)**: 스크립트 시작 시 기존 작업 삭제 후 재등록 → 여러 번 실행해도 동일 결과
- **스케줄**: `/SC WEEKLY /D THU /ST 16:00` — 매주 목요일 16:00 (Windows Task Scheduler는 로컬 시스템 시간 사용 = KST)
- **권한(D-02)**: `/RL LIMITED` — 관리자 권한 불필요, 로그온 사용자 세션에서 실행
- **missed-run catch-up(D-04)**: `StartWhenAvailable=true`를 XML export → PowerShell 수정 → schtasks import 방식으로 설정 (schtasks.exe가 이 플래그를 직접 지원하지 않음)
- **에러 핸들링**: 각 단계(등록/XML export/XML 수정/XML import)에서 `ERRORLEVEL` 체크 + 실패 메시지 출력
- **keyring 경고**: 완료 후 `python main.py --dry-run` 1회 수동 실행 안내 (자동 실행 전 자격증명 등록 필수)

## Task Commits

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | run_report.bat 런처 생성 | c3584d3 | run_report.bat |
| 2 | setup_task.bat Task Scheduler 등록 스크립트 생성 | 88f77ef | setup_task.bat |

## Deviations from Plan

None - plan executed exactly as written.

## Known Stubs

None - both files are complete implementations.

## Threat Flags

| Flag | File | Description |
|------|------|-------------|
| threat_flag: Tampering | run_report.bat | T-05-01 (accepted): 단일 사용자 PC, 로컬 파일 무결성 위협 낮음 |
| threat_flag: Elevation of Privilege | setup_task.bat | T-05-02 (mitigated): /RL LIMITED 명시로 관리자 권한 불필요 확인됨 |

## Next Steps (05-02-PLAN.md)

1. `setup_task.bat` 실제 실행 → Task Scheduler에 `Weekly_Report_Bot` 등록
2. Task Scheduler GUI에서 트리거(목요일 16:00), StartWhenAvailable 설정 시각 확인
3. `run_report.bat` 직접 실행으로 `run.log` 기록 확인
4. (선택) 스케줄 임시 변경 → 실제 자동 실행 및 catch-up 동작 확인

## Self-Check: PASSED

- run_report.bat: FOUND at C:\Users\hi\git\weekly-report\run_report.bat
- setup_task.bat: FOUND at C:\Users\hi\git\weekly-report\setup_task.bat
- Commit c3584d3: FOUND (feat(05-01): add run_report.bat venv launcher)
- Commit 88f77ef: FOUND (feat(05-01): add setup_task.bat Task Scheduler registration script)
