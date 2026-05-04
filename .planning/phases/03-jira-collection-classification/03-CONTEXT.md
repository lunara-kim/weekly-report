# Phase 3: Jira Collection & Classification - Context

**Gathered:** 2026-04-21
**Status:** Ready for planning

<domain>
## Phase Boundary

금주(월~목 KST) 완료/진행중 Jira 이슈와 차주 예정 이슈를 수집하고, 상태를 보고서 값으로 정규화한다.
산출물: `src/jira_client.py` (이슈 수집 + 상태 정규화)

새로운 기능 추가 없음 — 포맷팅·Slack 발송은 Phase 4 범위.
</domain>

<decisions>
## Implementation Decisions

### D-01: Jira 서버 종류
- **Cloud (atlassian.net)** 사용
- 인증: email + API Token으로 Basic Auth (`jira.JIRA(server_url, basic_auth=(email, token))`)
- 페이지네이션: `nextPageToken` 방식 사용 (`jira` 3.10.5의 `enhanced_search_issues` 메서드 또는 수동 loop)
- Pitfall 4 대응: `startAt`/`total` 패턴 사용 금지

### D-02: 금주 이슈 수집 기준
- **완료 이슈:** `resolutiondate >= "월요일KST" AND resolutiondate <= "목요일23:59:59KST"` — 이번 주에 실제로 해결된 이슈만
  - Pitfall 3 대응: `startOfWeek()` 등 JQL 상대 함수 사용 금지, 반드시 explicit UTC/KST ISO 8601 문자열 사용
  - KST 경계는 `get_week_boundaries_kst()` (Phase 2에서 이미 구현) 재사용
- **진행중 이슈:** 날짜 필터 없이 현재 상태만 — `assignee = "김은혜" AND status IN (진행중 상태 목록)`
  - 오래된 이슈라도 현재 진행중이면 포함
- 두 쿼리를 별도 JQL로 실행 후 합산

### D-03: 업무내용 텍스트
- Jira 이슈 `summary` 필드 그대로 사용
- 전처리 없음 (이슈 번호 prefix 제거 등 regex 변환 적용 안 함)
- GitLab D-02와 동일한 "그대로" 원칙

### D-04: 차주 이슈 수집 기준
- `assignee = "김은혜" AND status IN (업무등록, 개발중)` — 상태 필터만
- due date 조건 없음 — due date가 없는 이슈도 포함
- config.toml `jira_status_map` 의 상태명을 기준으로 JQL 구성

### D-05: 진행중 이슈 중복 허용
- 진행중 이슈는 금주 보고서와 차주 보고서 양쪽에 동일하게 등장 가능
- 별도 dedup 로직 불필요 — 실제 보고서 양식과 동일한 동작

### D-06: Phase 1·2에서 이어지는 결정
- `assignee_name = "김은혜"` (config.toml) — JQL assignee 필터 기준
- `project_keys = ["STONE", "WX", "ADM"]` (config.toml) — JQL project 필터 (선택적 적용)
- `jira_status_map` (config.toml) — 상태 정규화 매핑 (진행중/완료 분류)
- `keyring.get_password("weekly-report-jira", "token")` / `"email"` — 자격증명 조회
- KST 경계: `get_week_boundaries_kst()` (`src/gitlab_client.py`) 재사용

### Claude's Discretion
- JQL assignee 방식: display name (`"김은혜"`) vs account ID 조회 — Jira Cloud에서 display name 필터 동작 여부 확인 후 결정; 안 되면 API로 account ID 조회 후 사용
- project_keys 필터 포함 여부: JQL에 `project IN (STONE, WX, ADM)` 추가할지 — 전체 이슈 vs 특정 프로젝트 이슈, planner 판단
- `jira` 라이브러리 정확한 nextPageToken API (`enhanced_search_issues` vs 수동 loop) — researcher가 3.10.5 문서 확인 후 결정
- 수집 결과 dict 스키마 — Phase 4 포맷터가 소비할 필드 구조 (planner 정의)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### 프로젝트 설정
- `.planning/research/PITFALLS.md` — Pitfall 3 (JQL 상대 함수 UTC 불일치), Pitfall 4 (pagination startAt 지양)
- `.planning/research/STACK.md` — `jira` 3.10.5 API 패턴, enhanced_search_issues, Cloud 인증

### Phase 1·2 산출물 (인터페이스)
- `.planning/phases/01-project-skeleton-credentials/01-02-SUMMARY.md` — credentials.py ensure_credentials() 반환 dict 키 (`jira_token`, `jira_email`)
- `.planning/phases/02-gitlab-collection-classification/02-01-SUMMARY.md` — get_week_boundaries_kst() 함수 시그니처 및 반환값
- `config.toml` — [jira] 섹션 (server_url, assignee_name, project_keys), [jira_status_map] 섹션

### 보고서 포맷 (CLAUDE.md)
- `CLAUDE.md` — ## Report Format (완료일자 포맷: MM월 DD일, 담당자: 김은혜 고정)

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `src/gitlab_client.py` — `get_week_boundaries_kst()` 함수: 월~목 KST/UTC 경계 반환 (재사용 가능)
- `src/credentials.py` — `ensure_credentials()`: `creds["jira_token"]`, `creds["jira_email"]` 포함
- `config.toml` — `tomllib.load()` 패턴, `cfg["jira"]`, `cfg["jira_status_map"]` 이미 정의됨
- `main.py` — `BASE_DIR`, `CONFIG_PATH`, `setup_logging()`, `logging.getLogger("weekly_report")` 재사용

### Established Patterns
- 절대경로: `Path(__file__).parent` 기반
- 로깅: `logging.getLogger("weekly_report")` 공통 logger
- 설정: `tomllib.load(open(CONFIG_PATH, "rb"))` 패턴
- 단독 실행 블록: `if __name__ == "__main__":` — GitLab client와 동일하게 구현

### Integration Points
- `main.py` TODO Phase 3 위치: `# TODO Phase 3: Jira 데이터 수집`
- `creds` dict에서 `creds["jira_token"]`, `creds["jira_email"]` 로 자격증명 전달
- Phase 4 포맷터가 `jira_items: list[dict]` 를 소비할 예정

</code_context>

<specifics>
## Specific Ideas

- `src/jira_client.py` 단독 실행 시 금주 이슈 목록을 콘솔에 출력 (GitLab client와 동일한 패턴)
- 상태 정규화는 `jira_status_map`의 키(진행중/완료) 역방향 조회로 구현 — Jira 상태명이 어느 bucket에 속하는지 매핑
- JQL에 explicit ISO 8601 KST 타임스탬프 주입: `resolutiondate >= "2026-04-20T00:00:00+09:00"`

</specifics>

<deferred>
## Deferred Ideas

- Jira 이슈 번호 prefix 제거 (regex 정제) — Phase 4 또는 v2로 연기 (D-03에서 "그대로" 선택)

</deferred>

---

*Phase: 03-jira-collection-classification*
*Context gathered: 2026-04-21*
