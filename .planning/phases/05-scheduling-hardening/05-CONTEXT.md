# Phase 5: Scheduling & Hardening - Context

**Gathered:** 2026-04-24
**Status:** Ready for planning

<domain>
## Phase Boundary

`run_report.bat` 런처 + `setup_task.bat` Windows Task Scheduler 등록 스크립트를 작성하고, 기존 `main.py`를 매주 목요일 16:00 KST에 자동 실행한다.
- 놓친 실행(PC 꺼짐)은 Task Scheduler의 "Run as soon as possible" 옵션으로 처리
- 운영 로깅은 현재 `main.py`의 `run.log` 구조 유지

새 기능 없음 — Jira/GitLab/Slack 로직은 Phase 1–4 완료. 이 Phase는 인프라 레이어만.

</domain>

<decisions>
## Implementation Decisions

### Task Scheduler 등록 방법
- **D-01:** `setup_task.bat` 스크립트 제공 — `schtasks.exe` 명령으로 한 번 실행 시 자동 등록
- **D-02:** 실행 조건: 로그온 중에만 실행 (`/rl LIMITED`, 비밀번호/관리자 권한 불필요)
- **D-03:** 실패 시 재시도 없음 — 주 1회 보고서라 실패 시 run.log 확인 후 수동 재실행
- **D-04:** "Run as soon as possible after a scheduled start is missed" 옵션 활성화 (`/V1 /Z` 불필요, schtasks `/RI` 또는 XML 속성으로 처리)

### run_report.bat 구조
- **D-05:** bat은 단순 launcher — `cd /d "%~dp0"` + venv activate + `python main.py`
- **D-06:** bat에서 `>> run.log 2>&1` 리다이렉트 없음 — 로깅은 `main.py`의 `setup_logging()`에 위임
- **D-07:** Python exit code를 bat이 그대로 반환 (`exit /b %ERRORLEVEL%`) — Task Scheduler가 실패 감지 가능

### run.log 포맷
- **D-08:** 현재 포맷 유지 (`"%(asctime)s [%(levelname)s] %(message)s"`, append, cp949)
- **D-09:** 명시적 RESULT 요약 라인 추가 불필요 — 기존 `"=== 주간보고 자동화 완료 ==="` / `"오류 발생: {e}"` 패턴으로 충분
- **D-10:** 로그 회전(rotation) 없음 — 주 1회 실행이라 연간 ~52회, 실용적 문제 없음

### Claude's Discretion
- `schtasks.exe` 정확한 플래그 조합 (트리거 `/sc WEEKLY /d THU /st 16:00`, missed-run 설정 방법)
- `setup_task.bat` 내 작업 이름 문자열 (예: "Weekly_Report_Bot")
- bat 내 venv python.exe 절대경로 계산 방법 (`%~dp0.venv\Scripts\python.exe`)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### 실행 환경 규칙
- `CLAUDE.md` — "Task Scheduler: Always use absolute path to venv `python.exe` in the task action" (Critical Rules 섹션)

### Phase 4 산출물 (실행 진입점)
- `.planning/phases/04-formatter-slack-delivery/04-02-SUMMARY.md` — `main.py` 실행 방법, exit code 0/1, `--dry-run` 플래그, 플레이스홀더 감지 시 dry-run 강제 전환 동작

### 프로젝트 설정
- `config.toml` — `[slack] self_user_id` (플레이스홀더 "U0XXXXXXX" 감지 로직이 main.py에 있어 자동 실행 시 dry-run 강제 전환될 수 있음 — 설정 완료 확인 필요)

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `main.py` — 진입점: `if __name__ == "__main__": sys.exit(main())`; `LOG_PATH = BASE_DIR / "run.log"` (절대경로); `setup_logging()` — FileHandler append mode, cp949 인코딩, `logging.getLogger("weekly_report")`
- `.venv/Scripts/python.exe` — 절대경로: `{프로젝트루트}\.venv\Scripts\python.exe` (CLAUDE.md Critical Rules)

### Established Patterns
- 절대경로: `Path(__file__).parent` 기반 (모든 Phase)
- 로깅: append mode FileHandler, cp949, `"%(asctime)s [%(levelname)s] %(message)s"` 포맷
- 자격증명: keyring 저장 필수 — `ensure_credentials()`가 keyring 미저장 시 `getpass`로 입력 요청 (자동 실행 환경에서는 사전에 keyring 등록 완료 필요)

### Integration Points
- Task Scheduler → `run_report.bat` → `python main.py` → `run.log` (append)
- bat 실행 위치: `%~dp0` (bat 파일과 동일 디렉토리) = 프로젝트 루트 → `BASE_DIR` 절대경로 계산 정상 작동
- exit code: Python `sys.exit(0/1)` → bat `ERRORLEVEL` → Task Scheduler 실행 이력에 기록

### Critical Constraint
- `main.py`의 `ensure_credentials()`는 keyring에 저장된 자격증명이 없으면 `getpass` 프롬프트를 띄움 → unattended 자동 실행 전에 반드시 최소 1회 수동 실행(`python main.py --dry-run`)으로 keyring 등록 완료 필요

</code_context>

<specifics>
## Specific Ideas

- `setup_task.bat` 실행 한 번으로 Task Scheduler 등록 완료 (멱등 — 이미 있으면 삭제 후 재등록)
- `run_report.bat`은 프로젝트 루트에 위치 (`%~dp0`으로 절대경로 자동 계산)
- 운영 검증: 2회 연속 목요일 run.log에서 `"=== 주간보고 자동화 완료 ==="` 확인

</specifics>

<deferred>
## Deferred Ideas

- 로그 회전(TimedRotatingFileHandler) — 주 1회 실행이라 실용적 문제 없음, v2에서 필요 시 추가
- 실패 시 Task Scheduler 재시도 — 단발 보고서라 수동 재실행으로 충분
- RESULT 요약 라인 (`grep 'RESULT'` 용) — 현재 포맷으로 충분

</deferred>

---

*Phase: 05-scheduling-hardening*
*Context gathered: 2026-04-24*
