# Phase 1: Project Skeleton & Credentials - Context

**Gathered:** 2026-04-20
**Status:** Ready for planning

<domain>
## Phase Boundary

Python 프로젝트 기반 구조 생성, API 토큰 안전 저장(keyring), config.toml 스키마 정의.
이 Phase가 완료되면 모든 API 클라이언트 모듈이 자격증명과 설정을 안전하게 읽을 수 있는 기반이 존재한다.

</domain>

<decisions>
## Implementation Decisions

### 프로젝트 구조

- **D-01:** `src/` 레이아웃 사용 — `src/gitlab_client.py`, `src/jira_client.py`, `src/mapper.py`, `src/formatter.py`, `src/slack_sender.py` 등 역할별 모듈로 분리. 각 모듈이 API 없이 독립적으로 테스트 가능해야 한다.
- **D-02:** Python 환경은 `venv + pip` 사용 (`requirements.txt` + `python -m venv venv`). uv/poetry 사용 안 함.

### 토큰 설정 방식

- **D-03:** 첫 실행 시 자동 프롬프트 — `main.py` 실행 시 keyring에 토큰이 없으면 `getpass`로 입력을 요청하고 Windows Credential Manager에 저장. 별도 `setup.py` 스크립트 불필요.
- **D-04:** 실행 시작 시 토큰 존재 여부 검사 — 3개 토큰(GitLab PAT, Jira Token, Slack Bot Token) 모두 keyring에 있는지 확인. 없으면 입력 프롬프트, 있으면 계속 진행.

### config.toml 구조

- **D-05:** 레포→구분 매핑은 **regex 패턴 순서 매칭** — `config.toml`의 rules 배열을 순서대로 평가, 첫 번째 매칭 규칙 사용. 미매칭 시 catch-all `"기타"`.

  ```toml
  [category_map]
  # 순서대로 평가, 첫 번째 매칭 사용
  rules = [
    { pattern = "stonefm.*", category = "StoneFM" },
    { pattern = "weather.*|날씨.*", category = "날씨정보(한줄날씨)" },
    { pattern = "admin.*|관리.*", category = "관리자" },
    { pattern = "2\\.0.*", category = "2.0" },
    { pattern = ".*", category = "기타" }  # catch-all
  ]
  ```

- **D-06:** Jira 상태 매핑은 **실제 Jira 인스턴스의 상태명을 직접 입력** — 인스턴스마다 상태명이 다를 수 있으므로 config.toml에서 명시적으로 지정.

  ```toml
  [jira_status_map]
  진행중 = ["진행중", "개발중", "In Progress", "업무등록"]
  완료 = ["완료", "Done", "Resolved", "Closed"]
  ```

### 실행 진입점

- **D-07:** `python main.py` 스타일 — `python main.py --dry-run` 또는 `python main.py`. 추가 설치 없이 바로 실행. Task Scheduler 연동도 단순.
- **D-08:** 실행 로그는 `run.log` 파일로 저장 — 프로젝트 폴더에 `run.log` 생성. 실행 시각, 성공/실패, 오류 메시지 기록. Task Scheduler가 켜져 있는 경우에도 실행 기록 확인 가능.

### Claude's Discretion

- 로깅 라이브러리 선택 (Python 표준 `logging` 모듈이 적절)
- `requirements.txt` 정확한 라이브러리 버전 (research에서 정의된 버전 사용)
- `.gitignore` 내용 (표준 Python gitignore + `run.log`, `.env`)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### 요구사항
- `.planning/REQUIREMENTS.md` — CONF-01, CONF-02, CONF-03 상세 요구사항

### 리서치 결과
- `.planning/research/STACK.md` — python-gitlab 8.2.0, jira 3.10.5, slack-sdk 3.41.0, keyring 버전 및 선택 근거
- `.planning/research/ARCHITECTURE.md` — 모듈 구조, 자격증명 저장 패턴, config.toml 스키마 상세
- `.planning/research/PITFALLS.md` — Windows Task Scheduler 경로 문제, `.gitignore` 누락 시 토큰 노출 위험

### 프로젝트 가이드
- `CLAUDE.md` — 핵심 규칙 (KST 타임존, keyring 사용, Jira 페이지네이션 등)

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- 없음 — 신규 프로젝트 (greenfield)

### Established Patterns
- 없음 — 이 Phase에서 패턴을 처음 확립함

### Integration Points
- `main.py`가 `src/` 하위 모듈들을 import하는 오케스트레이터 역할
- `config.toml`은 모든 Phase의 모듈이 공유하는 설정 소스

</code_context>

<specifics>
## Specific Ideas

- config.toml의 `[category_map]` regex 패턴은 레포명과 브랜치명 모두에 대해 적용 (어느 쪽이든 먼저 매칭되는 규칙 사용)
- `.gitignore`에 `run.log`를 포함시켜 로그 파일이 git에 올라가지 않도록 처리
- `run.log`는 로테이션 없이 append 방식으로 단순하게 관리 (파일 크기 문제는 v2에서)

</specifics>

<deferred>
## Deferred Ideas

- 로그 로테이션 / 용량 제한 — v2에서 고려
- `.env.example` 파일 생성 — keyring 방식 사용하므로 불필요하지만 README에 필요한 keyring 키 목록 명시로 대체

</deferred>

---

*Phase: 01-project-skeleton-credentials*
*Context gathered: 2026-04-20*
