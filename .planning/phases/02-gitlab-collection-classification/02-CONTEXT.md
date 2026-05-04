# Phase 2: GitLab Collection & Classification - Context

**Gathered:** 2026-04-21
**Status:** Ready for planning

<domain>
## Phase Boundary

해당 주 월~목 본인의 GitLab 커밋과 머지된 MR을 KST 경계로 수집하고, 구분 컬럼을 자동 판단한다.
산출물: `src/gitlab_client.py` (수집 + PAT 만료 체크), `src/mapper.py` (구분 분류)

새로운 기능 추가 없음 — Jira 수집·포맷팅·Slack 발송은 Phase 3~4 범위.
</domain>

<decisions>
## Implementation Decisions

### D-01: GitLab 수집 범위
- `config.toml`의 `[gitlab]` 섹션에 `group_path` (URL 슬러그)로 그룹을 지정한다
  - 예: `group_path = "hecto-dev"` (실제 GitLab URL 슬러그로 교체)
- `python-gitlab`의 `gl.groups.get(group_path)` 로 그룹을 조회한 뒤, `group.projects.list(include_subgroups=True, get_all=True)` 로 서브그룹 포함 전체 프로젝트를 스캔
- 새 프로젝트가 추가되어도 config.toml 수정 없이 자동으로 포함됨

### D-02: 업무내용 텍스트 — MR 중심
- 보고서 1행 = 머지된 MR 1개 (MR 제목 그대로 사용)
- MR이 없는 독립 커밋만 별도 행으로 추가 (커밋 메시지 첫 줄 그대로 사용)
- 제목 전처리 없음 — Jira 이슈 번호 제거 등 regex 변환 적용 안 함
- 커밋 메시지 첫 줄 기준 (개행 이후 body 제외)

### D-03: 커밋·MR 중복 제거
- MR별로 `GET /api/v4/projects/:id/merge_requests/:mr_iid/commits` 를 호출하여 SHA 목록 수집
- 수집한 SHA는 `seen_commit_shas: set[str]` 로 추적
- 독립 커밋 리스트에서 `seen_commit_shas` 에 포함된 커밋은 제외
- API 호출 비용: MR 수 × 1회 추가 호출 — 주간 MR이 보통 수십 개 이하이므로 허용 범위

### D-04: 완료일자
- MR: `merged_at` (UTC → KST 변환 후 `MM월 DD일` 포맷)
- 독립 커밋: `committed_date` (UTC → KST 변환 후 `MM월 DD일` 포맷)

### D-05: Phase 1에서 이어지는 결정
- `author_emails = ["mark117@hecto.co.kr"]` (config.toml) — 커밋 필터링 기준 이메일 목록
- `category_map.rules` (config.toml) — regex 순서대로 평가하여 구분 컬럼 결정
- `keyring.get_password("weekly-report-gitlab", "pat")` — PAT 조회

### D-06: GitLab 버전 & MR 수집 방식 (Claude's Discretion)
- STATE.md 블로커: `merged_after` 파라미터는 GitLab 18.6+에서만 지원됨
- 구현 전략: 서버 버전 자동 감지 후 분기
  - 18.6+: `merged_after` / `merged_before` 파라미터로 서버 사이드 필터
  - 이전 버전: 넓은 window로 MR 목록 fetch 후 `merged_at` client-side 필터
  - 버전 확인: `gl.version()` 으로 실행 시 자동 확인, 로그에 출력

### Claude's Discretion
- GitLab API 페이지네이션: `get_all=True` 또는 iterator 방식 — planner가 결정
- 커밋 날짜 필터: `authored_date` vs `committed_date` — Pitfall 10 참고하여 planner 판단
  - 권장: `since`/`until`을 넓게 잡고 `authored_date` 기준으로 client-side 추가 필터

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### 프로젝트 설정
- `.planning/research/PITFALLS.md` — Pitfall 1 (author email 다중 매핑), Pitfall 2 (KST/UTC 경계), Pitfall 10 (authored_date vs committed_date), Pitfall 13 (PAT 만료 체크), Pitfall 15 (pagination 중복)
- `.planning/research/ARCHITECTURE.md` — ## Repo-to-Category Mapping, ## Component Boundaries
- `.planning/research/STACK.md` — python-gitlab 8.2.0 API 패턴

### Phase 1 산출물 (인터페이스)
- `.planning/phases/01-project-skeleton-credentials/01-01-SUMMARY.md` — config.toml 섹션 구조, category_map.rules 키 이름
- `.planning/phases/01-project-skeleton-credentials/01-02-SUMMARY.md` — credentials.py ensure_credentials() 반환 dict 키, keyring service naming
- `config.toml` — [gitlab] 섹션 (server_url, author_emails), [category_map] 섹션

### 보고서 포맷 (CLAUDE.md)
- `CLAUDE.md` — ## Report Format (완료일자 포맷: MM월 DD일, 담당자: 김은혜 고정)

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `src/credentials.py` — `get_credential("weekly-report-gitlab", "pat")` 로 PAT 조회
- `config.toml` — `tomllib.load()` 로 파싱, `cfg["gitlab"]["server_url"]`, `cfg["gitlab"]["author_emails"]`, `cfg["category_map"]["rules"]` 사용
- `main.py` — `BASE_DIR`, `CONFIG_PATH` 상수 참조 가능; `setup_logging()` logger 재사용

### Established Patterns
- 절대경로: `Path(__file__).parent` 기반 (Anti-Pattern 3 방지)
- 로깅: `logging.getLogger("weekly_report")` 공통 logger 사용
- 설정: `tomllib.load(open(CONFIG_PATH, "rb"))` 패턴

### Integration Points
- `main.py` TODO Phase 2 위치: `# TODO Phase 2: GitLab 데이터 수집` (line 74)
- `main.py`의 `creds` dict에서 `creds["gitlab_pat"]` 로 토큰 전달

</code_context>

<specifics>
## Specific Ideas

- PAT 만료 30일 이내 경고는 실행 시작 시 콘솔 + run.log에 출력 (Pitfall 13)
- `src/gitlab_client.py` 단독 실행 시 (`if __name__ == "__main__"`) 수집 결과를 콘솔에 출력하여 수동 검증 가능하게 할 것
- `src/mapper.py` 도 단독 실행 가능하게 할 것 (ROADMAP 02-02 플랜 참고)

</specifics>

<deferred>
## Deferred Ideas

- GitLab 버전 자동 감지 로직 상세 구현 — planner/executor가 결정 (D-06에 방향만 기록)
- 커밋 메시지 Jira 이슈 번호 제거 prefix 정제 — Phase 4나 v2로 연기 (사용자가 "그대로" 선택)

</deferred>

---

*Phase: 02-gitlab-collection-classification*
*Context gathered: 2026-04-21*
