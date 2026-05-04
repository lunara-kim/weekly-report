# Phase 3: Jira Collection & Classification - Research

**Researched:** 2026-04-21
**Domain:** Jira Cloud REST API, `jira` 3.10.5 Python 라이브러리, JQL 날짜 필터, 상태 정규화
**Confidence:** HIGH (핵심 API는 venv에 설치된 3.10.5 소스코드 직접 검증)

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01 서버 종류:** Jira Cloud (atlassian.net), `basic_auth=(email, token)` 초기화
- **D-01 페이지네이션:** `nextPageToken` 방식 — `startAt`/`total` 패턴 사용 금지
- **D-02 완료 이슈:** `resolutiondate >= mon_kst AND resolutiondate <= thu_kst` — KST 경계는 `get_week_boundaries_kst()` 재사용
- **D-02 진행중 이슈:** 날짜 필터 없이 현재 상태만 — `assignee + status IN (진행중 상태 목록)`
- **D-03 업무내용:** Jira `summary` 필드 그대로 (전처리 없음)
- **D-04 차주 이슈:** `assignee + status IN (업무등록, 개발중)` — due date 조건 없음
- **D-05 진행중 이슈 중복 허용:** 금주/차주 양쪽에 동일 등장 가능, dedup 로직 불필요
- **D-06 이어지는 결정:**
  - `assignee_name = "김은혜"` (config.toml) — JQL assignee 필터
  - `project_keys = ["STONE", "WX", "ADM"]` (config.toml) — 선택적 적용
  - `jira_status_map` (config.toml) — 상태 정규화 매핑
  - `keyring.get_password("weekly-report-jira", "token")` / `"email"` — 자격증명 조회
  - KST 경계: `get_week_boundaries_kst()` (`src/gitlab_client.py`) 재사용

### Claude's Discretion

- JQL assignee 방식: display name vs accountId — 동작 여부 확인 후 결정 (연구에서 권고 제시)
- project_keys 필터 포함 여부: `project IN (STONE, WX, ADM)` 추가 여부
- `jira` 3.10.5 nextPageToken API 정확한 사용법 — researcher가 결정
- 수집 결과 dict 스키마 — Phase 4 포맷터 소비 필드 구조

### Deferred Ideas (OUT OF SCOPE)

- Jira 이슈 번호 prefix 제거 (regex 정제) — Phase 4 또는 v2
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| COLL-03 | 해당 주 본인(김은혜) 담당의 Jira 이슈(완료/진행중)를 수집할 수 있다 (JQL 기반) | `enhanced_search_issues` + resolutiondate JQL 패턴 |
| COLL-04 | 차주 본인(김은혜) 담당의 Jira 이슈(상태=업무등록 또는 개발중)를 수집할 수 있다 | `enhanced_search_issues` + status IN JQL 패턴 |
| CLASS-02 | Jira 이슈 상태를 config.toml 매핑에 따라 '진행중' 또는 '완료'로 변환한다 | `jira_status_map` 역방향 조회 로직 |
</phase_requirements>

---

## Summary

`jira` 3.10.5는 Jira Cloud 전용 `enhanced_search_issues()` 메서드를 제공하며, 내부적으로 `nextPageToken` 기반 페이지네이션을 완전히 처리한다. `maxResults=0`을 전달하면 라이브러리가 자동으로 전체 결과를 루프로 가져온다 — 별도의 수동 루프 구현이 불필요하다. [VERIFIED: `.venv/Lib/site-packages/jira/client.py` 직접 소스 검증]

JQL assignee 필터에서 Jira Cloud는 2019년 4월 이후 `username`/`userKey` 대신 `accountId` 사용을 강제한다. display name("김은혜") 직접 JQL 사용은 불가능하거나 신뢰할 수 없으므로, `jira.search_users(query=email)` 로 accountId를 먼저 조회해야 한다. [VERIFIED: Atlassian deprecation notice + jira client.py `search_users` 구현]

JQL 날짜 형식은 `'yyyy-MM-dd HH:mm'` 이며 timezone offset을 지원하지 않는다. Jira 계정 timezone이 KST로 설정된 경우 KST 시간 문자열을 그대로 넣으면 된다. UTC로 설정된 경우 UTC 시간 문자열을 넣어야 한다. `get_week_boundaries_kst()`에서 얻은 KST datetime 객체를 `strftime('%Y-%m-%d %H:%M')` 으로 변환해 JQL에 주입하되, 실제 Jira 계정 timezone과 일치하는 값을 사용해야 한다. [VERIFIED: Atlassian Community + jira.readthedocs.io 공식 문서]

**Primary recommendation:** `enhanced_search_issues(jql_str, maxResults=0, fields=[...])` 한 호출로 전체 페이지네이션 처리 + accountId로 assignee 필터 + KST datetime 직접 JQL 주입.

---

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Jira API 인증 | API Client (`src/jira_client.py`) | — | credentials.py에서 token 조회 후 JIRA 초기화 |
| JQL 구성 및 이슈 수집 | API Client | — | jira 라이브러리가 HTTP/pagination 담당 |
| resolutiondate 필터 (금주) | API Client | — | KST datetime → JQL string 변환 포함 |
| 상태 정규화 (진행중/완료) | API Client | — | jira_status_map 역방향 조회 |
| 결과 dict 스키마 | API Client (produces) | Formatter (consumes) | Phase 4 포맷터가 소비할 계약 |
| 구분 컬럼 매핑 | — | Phase 4 범위 | Jira 이슈는 repo/branch 없음, category는 Phase 4에서 Jira 고정값으로 처리 |

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `jira` (pycontribs) | 3.10.5 | Jira Cloud REST API 클라이언트 | 이미 설치됨 (`pip show jira` 확인). Cloud 전용 `enhanced_search_issues` 포함 |
| `keyring` | (기존) | Windows Credential Manager 토큰 조회 | Phase 1에서 확립된 패턴 |
| `tomllib` | stdlib | config.toml 파싱 | Phase 1/2 기존 패턴 |
| `zoneinfo` + `tzdata` | stdlib + ≥2024.1 | KST datetime 처리 | Phase 2에서 `requirements.txt`에 이미 추가됨 |

### No New Dependencies

Phase 3는 신규 패키지 설치 없음. 모든 의존성이 Phase 1-2에서 확립되었다.

---

## Architecture Patterns

### System Architecture Diagram

```
[config.toml] --jira_status_map, server_url, assignee_name--> [jira_client.py]
[keyring] --jira_token, jira_email--> [jira_client.py]
[gitlab_client.get_week_boundaries_kst()] --week_start_kst, week_end_kst--> [jira_client.py]
                                                    |
                              +---------------------+----------------------+
                              |                     |                      |
                    [Jira Cloud REST API]  [Jira Cloud REST API]  [Jira Cloud REST API]
                    search_users(email)   enhanced_search_issues  enhanced_search_issues
                    -> accountId         (완료+진행중 이슈)        (차주 예정 이슈)
                              |                     |                      |
                              +---------------------+----------------------+
                                                    |
                                        [상태 정규화: jira_status_map]
                                                    |
                              +---------------------+----------------------+
                              |                                            |
                    [list[dict]: this_week_items]            [list[dict]: next_week_items]
                              |                                            |
                              +---------------------+----------------------+
                                                    |
                                        [main.py: jira_items 반환]
                                                    |
                                        [Phase 4 포맷터 소비]
```

### Recommended Project Structure

기존 구조 유지, `src/jira_client.py` 신규 추가:

```
src/
├── credentials.py      # (Phase 1 기존) ensure_credentials(), get_credential()
├── gitlab_client.py    # (Phase 2 기존) collect_week_items(), get_week_boundaries_kst()
└── jira_client.py      # (Phase 3 신규) collect_jira_items()
```

### Pattern 1: Jira Cloud 초기화 (basic_auth)

**What:** email + API token으로 Basic Auth 초기화. `get_server_info=True`(기본값)로 `deploymentType="Cloud"` 자동 감지.
**When to use:** 항상. Cloud 감지 후 `enhanced_search_issues`가 활성화됨.

```python
# Source: .venv/Lib/site-packages/jira/client.py line 467-487 (VERIFIED)
from jira import JIRA

jira_client = JIRA(
    server=cfg["jira"]["server_url"],   # "https://yourcompany.atlassian.net"
    basic_auth=(jira_email, jira_token) # (email, API_token)
)
# jira_client._is_cloud == True (deploymentType="Cloud" 자동 감지)
```

### Pattern 2: accountId 조회 (`search_users`)

**What:** display name이나 email로 Jira 사용자 accountId 조회.
**When to use:** JQL `assignee = "accountId"` 필터 구성 전 1회 호출.

```python
# Source: .venv/Lib/site-packages/jira/client.py search_users() (VERIFIED)
# Jira Cloud에서 query 파라미터 사용 (username 파라미터는 deprecated)
users = jira_client.search_users(query=jira_email, maxResults=5)
if not users:
    raise RuntimeError(f"Jira 사용자를 찾을 수 없습니다: {jira_email}")
account_id = users[0].accountId  # Resource.__getattr__로 동적 접근

# JQL에서 사용:
jql = f'assignee = "{account_id}" AND ...'
```

**중요:** `search_users(user=...)` 는 Data Center용. Cloud에서는 반드시 `query=` 파라미터 사용. [VERIFIED: client.py docstring "username query parameter is deprecated in Jira Cloud; the expected parameter now is query"]

### Pattern 3: `enhanced_search_issues` — 전체 페이지네이션 자동 처리

**What:** `maxResults=0` 전달 시 라이브러리 내부에서 nextPageToken 루프를 완전히 처리함. 수동 루프 불필요.
**When to use:** 이슈 전체 조회. DEFAULT_BATCH=100씩 자동 요청.

```python
# Source: .venv/Lib/site-packages/jira/client.py lines 3691-3779, 916-965 (VERIFIED)
# maxResults=0 -> _fetch_pages_searchToken의 fetch_all=True -> nextPageToken 루프

issues = jira_client.enhanced_search_issues(
    jql_str=jql,
    maxResults=0,                           # 0 = 전체 조회 (nextPageToken 루프)
    fields=["summary", "status", "resolutiondate", "assignee"],
)
# issues는 ResultList[Issue] — list처럼 순회 가능
# issues.nextPageToken: str | None — 마지막 페이지 토큰 (fetch_all 시 None)

for issue in issues:
    summary = issue.fields.summary         # str
    status = issue.fields.status.name     # str (e.g., "완료", "진행중")
    resdate = issue.fields.resolutiondate  # str | None ("2026-04-20T09:00:00.000+0900")
    key = issue.key                        # str (e.g., "STONE-123")
```

**주의:** `enhanced_search_issues`는 `@cloud_api` 데코레이터가 붙어 있어 `_is_cloud=True` 인 경우에만 동작. Server/DC에서는 None 반환 후 경고 로그. [VERIFIED: client.py `check_if_cloud` wrapper 소스]

**주의2:** Cloud에서 `search_issues(startAt != 0)` 호출 시 `JIRAError` 발생. Cloud에서는 `startAt` 기반 오프셋 pagination이 완전히 폐기됨. [VERIFIED: client.py line 3634]

### Pattern 4: JQL 날짜 형식 — KST 직접 주입

**What:** JQL datetime은 timezone offset 미지원. `'yyyy-MM-dd HH:mm'` 형식만 허용. Jira 계정 timezone 기준으로 해석됨.
**When to use:** `resolutiondate >= ...` 필터 구성 시.

```python
# Source: Atlassian Community 공식 답변 (MEDIUM confidence — 공식 문서 명시 부재)
# Jira 계정 timezone이 KST로 설정된 경우 (STATE.md 확인 필요)

week_start_kst, week_end_kst, _, _ = get_week_boundaries_kst()

# JQL에는 KST 시간 문자열 직접 주입 (timezone offset 없음)
jql_start = week_start_kst.strftime('%Y-%m-%d %H:%M')   # "2026-04-20 00:00"
jql_end   = week_end_kst.strftime('%Y-%m-%d %H:%M')     # "2026-04-23 23:59"

jql = (
    f'assignee = "{account_id}" '
    f'AND resolutiondate >= "{jql_start}" '
    f'AND resolutiondate <= "{jql_end}" '
    f'AND status IN ("완료", "Done", "Resolved", "Closed")'
)
```

**전제조건:** Jira 계정 프로필 timezone = `Asia/Seoul (UTC+9)` 로 설정되어 있어야 함. STATE.md의 Blockers: "Phase 3 전 확인 필요: Jira 계정 타임존이 KST로 설정되어 있는지 확인" 반드시 체크.

### Pattern 5: resolutiondate 파싱 (클라이언트 사이드)

**What:** API가 반환하는 resolutiondate 문자열을 KST datetime으로 변환.
**When to use:** 완료일자 필드를 dict에 담을 때.

```python
from datetime import datetime
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")

def _parse_resolutiondate(raw: str | None) -> datetime | None:
    """resolutiondate 문자열 → KST aware datetime. None이면 None 반환."""
    if not raw:
        return None
    # Jira Cloud 반환 형식: "2026-04-20T09:00:00.000+0900"
    # fromisoformat은 "+0900" 형식 처리 가능 (Python 3.11+)
    # 또는 replace로 처리
    try:
        dt = datetime.fromisoformat(raw)
        return dt.astimezone(KST)
    except ValueError:
        # fallback: 날짜만 있는 경우
        return datetime.fromisoformat(raw[:10]).replace(tzinfo=KST)
```

### Pattern 6: 상태 정규화 (역방향 조회)

**What:** config.toml `jira_status_map`의 역방향 매핑으로 Jira 상태명 → 보고서 상태 변환.
**When to use:** 이슈 수집 후 각 이슈의 `status.name` 처리 시.

```python
# Source: CONTEXT.md D-06, config.toml [jira_status_map] (VERIFIED)
# config.toml:
#   [jira_status_map]
#   "진행중" = ["진행중", "개발중", "In Progress", "업무등록"]
#   "완료" = ["완료", "Done", "Resolved", "Closed"]

def _build_status_map(jira_status_map: dict) -> dict[str, str]:
    """역방향 매핑: {"진행중": "진행중", "개발중": "진행중", ...}"""
    reverse: dict[str, str] = {}
    for report_status, jira_statuses in jira_status_map.items():
        for s in jira_statuses:
            reverse[s] = report_status
    return reverse

# 사용:
status_map = _build_status_map(cfg["jira_status_map"])
report_status = status_map.get(issue.fields.status.name, "기타")
```

### Anti-Patterns to Avoid

- **`startAt` 기반 pagination (Cloud 불가):** Cloud에서 `search_issues(startAt != 0)` 호출 시 JIRAError 발생. 반드시 `enhanced_search_issues` 또는 `search_issues(startAt=0)` (자동으로 enhanced로 위임) 사용.
- **`search_users(user=...)` on Cloud:** Cloud에서는 `username` 파라미터 deprecated. `query=` 파라미터 사용.
- **JQL에 timezone offset 포함:** `resolutiondate >= "2026-04-20T00:00:00+09:00"` 형식은 JQL에서 파싱 오류. `'yyyy-MM-dd HH:mm'` 형식만 사용.
- **JQL 상대 함수:** `startOfWeek()`, `startOfDay()` 사용 금지 — Pitfall 3 (계정 timezone 의존).
- **display name을 JQL assignee에 직접 사용:** `assignee = "김은혜"` 형식은 Jira Cloud에서 지원 안 함 (2019년 4월 deprecation). 반드시 accountId 사용.
- **`enhanced_search_issues`를 Server/DC에서 호출:** `@cloud_api` 데코레이터로 보호됨 — Server에서 호출 시 None 반환(경고 로그). Server URL이 atlassian.net이 아니면 `_is_cloud=False`.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| nextPageToken 루프 | 수동 while 루프 + nextPageToken 관리 | `enhanced_search_issues(maxResults=0)` | 라이브러리가 `_fetch_pages_searchToken`에서 완전 처리 |
| Basic Auth 헤더 | requests + base64 인코딩 수동 | `JIRA(basic_auth=(email, token))` | 라이브러리 내부 `_create_http_basic_session` 처리 |
| accountId 조회 | REST 직접 호출 | `jira.search_users(query=email)` | 라이브러리 추상화 이미 제공 |
| 이슈 필드 파싱 | raw JSON 수동 파싱 | `issue.fields.summary` 등 attribute 접근 | `dict2resource`로 자동 변환됨 |

**Key insight:** `jira` 3.10.5는 Cloud pagination을 완전히 추상화한다. `maxResults=0` 하나로 전체 결과를 얻는다.

---

## Common Pitfalls

### Pitfall A: JQL assignee에 display name 사용 → 이슈 미수집

**What goes wrong:** `assignee = "김은혜"` JQL이 Jira Cloud에서 0건 반환 또는 오류.
**Why it happens:** 2019-04-29 이후 Jira Cloud JQL은 accountId만 허용. display name/username 검색은 폐기됨.
**How to avoid:** 초기화 시 `search_users(query=jira_email)[0].accountId` 로 accountId 조회 후 캐시. JQL에는 항상 accountId 사용.
**Warning signs:** `enhanced_search_issues` 결과가 0건인데 Jira UI에서는 이슈가 보임.

### Pitfall B: JQL timezone offset 파싱 오류

**What goes wrong:** `resolutiondate >= "2026-04-20T00:00:00+09:00"` 사용 시 JQL 파싱 오류 또는 `+` 문자 reserved error.
**Why it happens:** JQL datetime 형식은 `'yyyy-MM-dd HH:mm'` 고정. timezone offset, ISO 8601 T 구분자 미지원.
**How to avoid:** `week_start_kst.strftime('%Y-%m-%d %H:%M')` 형식 사용. Jira 계정 timezone = KST 전제.
**Warning signs:** JQL 쿼리 실패 exception 또는 예상보다 9시간 다른 결과.

### Pitfall C: Jira 계정 timezone이 UTC인 경우 resolutiondate 9시간 오차

**What goes wrong:** Jira 계정 timezone이 UTC로 설정되어 있으면, KST 시간 문자열을 JQL에 넣어도 UTC로 해석 → 월요일 00:00 KST = 일요일 15:00 UTC 이슈까지 포함.
**Why it happens:** JQL datetime 해석 기준은 인증된 사용자의 계정 timezone (JRACLOUD-74279).
**How to avoid:** Phase 3 실행 전 Jira 계정 프로필 → 타임존 → `Asia/Seoul` 확인. 불확실하면 `jira.myself()["timeZone"]` API로 런타임 확인 추가.
**Warning signs:** 월요일 이전 이슈가 금주 완료로 보고됨.

### Pitfall D: `enhanced_search_issues` Cloud 전용 — Server에서 None 반환

**What goes wrong:** `config.toml`의 `server_url`이 atlassian.net이 아닌 자체 Jira Server URL인 경우, `_is_cloud=False` → `enhanced_search_issues` 호출 시 경고 로그 후 None 반환 → `NoneType is not iterable` 오류.
**Why it happens:** `@cloud_api` 데코레이터가 `_is_cloud=False`이면 None 반환.
**How to avoid:** 초기화 후 `jira_client._is_cloud` 확인. 현재 프로젝트는 Cloud 확정(D-01)이므로 server_url이 atlassian.net인지 확인 후 실행.
**Warning signs:** `jira_client._is_cloud` 가 False인데 enhanced_search_issues 호출.

### Pitfall E: resolutiondate 반환 형식 파싱 오류

**What goes wrong:** Jira Cloud API가 반환하는 resolutiondate 형식이 `"2026-04-20T09:00:00.000+0900"` — Python 3.10 이하에서 `+0900` 형식을 `fromisoformat`이 파싱 실패.
**Why it happens:** Python 3.11 미만에서 `datetime.fromisoformat`은 `+HH:MM` 형식만 처리 (`+HHMM` 불가).
**How to avoid:** 프로젝트는 Python 3.12 사용(CLAUDE.md), 문제없음. 단 방어적으로 `.replace('+0900', '+09:00')` 또는 `replace('.000', '')` 전처리 고려.
**Warning signs:** `ValueError: Invalid isoformat string`.

---

## Code Examples

### 전체 패턴: collect_jira_items() 공개 API 스켈레톤

```python
# Source: jira/client.py 직접 검증 (VERIFIED) + CONTEXT.md D-01~D-06

from jira import JIRA
from datetime import datetime
from zoneinfo import ZoneInfo
import tomllib, logging
from pathlib import Path

logger = logging.getLogger("weekly_report")
KST = ZoneInfo("Asia/Seoul")

def collect_jira_items(
    config: dict,
    jira_email: str,
    jira_token: str,
    week_start_kst: datetime,
    week_end_kst: datetime,
) -> dict[str, list[dict]]:
    """
    금주(완료+진행중) 및 차주(예정) Jira 이슈 수집 + 상태 정규화.

    Returns:
        {
          "this_week": list[dict],   # 완료 + 진행중 이슈
          "next_week": list[dict],   # 차주 예정 이슈
        }
    """
    # 1. 초기화
    jira_client = JIRA(
        server=config["jira"]["server_url"],
        basic_auth=(jira_email, jira_token),
    )

    # 2. accountId 조회 (JQL assignee 필터용)
    account_id = _get_account_id(jira_client, jira_email)

    # 3. 상태 역방향 맵 구성
    status_map = _build_status_map(config["jira_status_map"])

    # 4. 금주 완료 이슈 수집
    done_statuses = config["jira_status_map"].get("완료", [])
    in_progress_statuses = config["jira_status_map"].get("진행중", [])

    this_week = []
    this_week += _fetch_resolved_issues(jira_client, account_id, week_start_kst, week_end_kst, done_statuses, status_map)
    this_week += _fetch_inprogress_issues(jira_client, account_id, in_progress_statuses, status_map)

    # 5. 차주 예정 이슈 수집 (D-04: 업무등록, 개발중 상태)
    next_week_statuses = ["업무등록", "개발중"]  # config에서 가져오거나 하드코딩
    next_week = _fetch_next_week_issues(jira_client, account_id, next_week_statuses, status_map)

    logger.info(f"Jira 수집 완료: 금주 {len(this_week)}건, 차주 {len(next_week)}건")
    return {"this_week": this_week, "next_week": next_week}
```

### accountId 조회 헬퍼

```python
# Source: client.py search_users() 구현 (VERIFIED)
def _get_account_id(jira_client: JIRA, email: str) -> str:
    users = jira_client.search_users(query=email, maxResults=5)
    if not users:
        raise RuntimeError(f"Jira 사용자 미발견: {email}")
    account_id = users[0].accountId  # Resource.__getattr__ 동적 접근
    logger.info(f"Jira accountId 확인: {account_id}")
    return account_id
```

### 완료 이슈 수집 (resolutiondate 필터)

```python
# Source: CONTEXT.md D-02 + Pitfall 3 (JQL timezone 직접 주입)
def _fetch_resolved_issues(jira_client, account_id, week_start_kst, week_end_kst, done_statuses, status_map):
    # JQL datetime 형식: 'yyyy-MM-dd HH:mm' (timezone offset 없음)
    jql_start = week_start_kst.strftime('%Y-%m-%d %H:%M')
    jql_end   = week_end_kst.strftime('%Y-%m-%d %H:%M')

    statuses_jql = '", "'.join(done_statuses)
    jql = (
        f'assignee = "{account_id}" '
        f'AND resolutiondate >= "{jql_start}" '
        f'AND resolutiondate <= "{jql_end}" '
        f'AND status IN ("{statuses_jql}")'
    )
    logger.info(f"금주 완료 JQL: {jql}")

    issues = jira_client.enhanced_search_issues(
        jql_str=jql,
        maxResults=0,  # 전체 조회 (nextPageToken 루프 자동)
        fields=["summary", "status", "resolutiondate", "assignee"],
    )
    return [_issue_to_dict(iss, status_map) for iss in issues]
```

### 이슈 → dict 변환

```python
def _issue_to_dict(issue, status_map: dict[str, str]) -> dict:
    """Issue Resource → Phase 4 포맷터가 소비할 dict."""
    raw_status = issue.fields.status.name  # e.g. "완료"
    report_status = status_map.get(raw_status, "기타")

    raw_resdate = issue.fields.resolutiondate  # str | None
    resolution_kst = _parse_resolutiondate(raw_resdate)

    return {
        "type": "jira",
        "key": issue.key,                      # "STONE-123"
        "title": issue.fields.summary,          # D-03: 전처리 없음
        "status": report_status,                # "진행중" | "완료" | "기타"
        "date_kst": resolution_kst,             # datetime | None (KST aware)
        "raw_status": raw_status,               # 디버깅용
    }
```

---

## Return Dict Schema (Phase 4 계약)

Phase 4 포맷터가 소비할 `jira_items` 구조:

```python
# this_week 및 next_week 각 항목
{
    "type":       "jira",
    "key":        str,          # "STONE-123" (디버깅용)
    "title":      str,          # summary 그대로 (D-03)
    "status":     str,          # "진행중" | "완료" | "기타" (CLASS-02)
    "date_kst":   datetime | None,  # KST aware datetime (완료일자, 없으면 None)
    "raw_status": str,          # Jira 원본 상태명 (로깅/디버깅)
}
```

**Phase 4가 category 필드를 추가하거나 직접 고정값("Jira") 사용.** Jira 이슈는 repo/branch 없으므로 gitlab_client와 달리 category 필드를 미리 채우지 않는다.

---

## JQL 구성 전략 (Claude's Discretion 결정)

### 1. JQL assignee 방식: accountId 사용 권고

[VERIFIED: Atlassian deprecation notice 2019-04-29 - accountId only]

display name을 JQL에 직접 사용하는 것은 Jira Cloud에서 불가능하다. `search_users(query=email)[0].accountId` 로 한 번 조회 후 모든 JQL에 재사용한다.

### 2. project_keys 필터 포함 권고

`project IN ("STONE", "WX", "ADM")` 를 JQL에 추가하도록 권고한다. 이유:
- 이슈 수가 많은 Jira 인스턴스에서 불필요한 프로젝트 이슈까지 가져오는 것 방지
- config.toml에 이미 `project_keys` 정의됨 — 사용하지 않을 이유 없음
- 단, project_keys가 빈 배열이면 필터 제외 처리

```python
project_keys = config["jira"].get("project_keys", [])
project_clause = ""
if project_keys:
    keys_jql = '", "'.join(project_keys)
    project_clause = f'AND project IN ("{keys_jql}") '
jql = f'assignee = "{account_id}" {project_clause}AND ...'
```

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Jira 계정 timezone이 Asia/Seoul(KST)로 설정되어 있다 | Pattern 4 (JQL 날짜) | resolutiondate 필터가 9시간 틀림 → 금주 이슈 누락/오포함 |
| A2 | `config.toml`의 `server_url`이 atlassian.net (Cloud)임 | Pattern 1 (초기화) | `_is_cloud=False` → `enhanced_search_issues` None 반환 |
| A3 | `jira_status_map`의 상태명이 실제 Jira 인스턴스 상태명과 일치함 | Pattern 6 (정규화) | 상태 정규화 실패 → 모든 이슈가 "기타" 상태로 표기 |

---

## Open Questions

1. **Jira 계정 timezone 확인**
   - 현재: STATE.md에 "Phase 3 전 확인 필요: Jira 계정 타임존이 KST로 설정되어 있는지 확인" 기록됨
   - 불명확: 실제 Jira 계정이 KST인지 UTC인지 미확인
   - 권고: `jira_client.myself()["timeZone"]` 런타임 확인 로직 추가. KST가 아니면 오류 또는 경고 로그

2. **진행중 상태 JQL 구성 (금주 vs 차주)**
   - 현재: D-02에서 진행중 이슈는 `jira_status_map["진행중"]` 배열 사용, D-04에서 차주는 `["업무등록", "개발중"]` 명시
   - 불명확: D-04의 "업무등록", "개발중"이 `jira_status_map["진행중"]`에 포함됨 → 별도 JQL이 아닌 같은 배열 사용 가능 여부
   - 권고: D-04를 그대로 따라 별도 JQL 쿼리로 `status IN ("업무등록", "개발중")` 명시. 중복 허용(D-05)이므로 dedup 불필요

3. **resolutiondate 클라이언트 사이드 필터 필요 여부**
   - 현재: JQL timezone 불확실성으로 인해 JQL 필터가 정확하지 않을 수 있음
   - 권고: JQL 필터 후 클라이언트 사이드에서도 `resolution_kst >= week_start_kst` 재확인 추가 (방어적 접근). Pitfall C 대응.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| `jira` 라이브러리 | Jira API 호출 | ✓ | 3.10.5 | — |
| `tzdata` | ZoneInfo Asia/Seoul | ✓ | requirements.txt에 포함 | — |
| Jira Cloud 인스턴스 | 실제 이슈 수집 | 미확인 | — | 단독 실행 시 mock 데이터로 테스트 |
| Jira API 토큰 | Basic Auth | ✓ (keyring) | — | main.py 실행 후 prompt |

---

## Project Constraints (from CLAUDE.md)

1. **KST timezone:** `zoneinfo.ZoneInfo("Asia/Seoul")` 사용 — `datetime.now()` raw 금지
2. **Credentials:** 토큰을 파일에 저장 금지 — `keyring` / Windows Credential Manager만
3. **Jira pagination:** `nextPageToken` 패턴 사용 — deprecated `startAt`/`total` 금지
4. **Report format:** 완료일자 `MM월 DD일` 형식, 담당자 `김은혜` 고정 (Phase 4 범위)

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `search_issues(startAt=N)` offset pagination | `enhanced_search_issues(maxResults=0)` nextPageToken | jira 3.10.x + Jira Cloud 2025 | Cloud에서 startAt≠0 JIRAError |
| `search_users(user=name)` on Cloud | `search_users(query=email)` on Cloud | 2019-04-29 | username 파라미터 deprecated |
| JQL `assignee = "displayName"` | JQL `assignee = "accountId"` | 2019-04-29 | Cloud에서 display name 불가 |
| `startOfWeek()` JQL 함수 | explicit datetime 문자열 | 계속 주의 필요 | 계정 timezone 의존 불확실성 |

---

## Sources

### Primary (HIGH confidence)
- `.venv/Lib/site-packages/jira/client.py` (3.10.5 소스 직접 검증) — `enhanced_search_issues`, `_fetch_pages_searchToken`, `search_users`, `_is_cloud`, `search_issues` Cloud 분기
- `.venv/Lib/site-packages/jira/resources.py` (3.10.5 소스) — `Issue._IssueFields`, `User`, `Resource.__getattr__`, `dict2resource`
- `.planning/research/PITFALLS.md` — Pitfall 3 (JQL 상대 함수), Pitfall 4 (pagination)
- `.planning/research/STACK.md` — jira 3.10.5 선택 근거

### Secondary (MEDIUM confidence)
- [Atlassian Deprecation Notice — username/userKey removal](https://developer.atlassian.com/cloud/jira/platform/deprecation-notice-user-privacy-api-migration-guide/) — accountId 강제 2019-04-29
- [JRACLOUD-74279](https://jira.atlassian.com/browse/JRACLOUD-74279) — JQL timezone 계정 timezone 의존
- [Atlassian Community — JQL datetime no timezone](https://community.atlassian.com/forums/Jira-questions/JIRA-API-JQL-datetime-format-does-not-have-timezone/qaq-p/870844) — `yyyy-MM-dd HH:mm` 형식 확인
- [jira readthedocs examples](https://jira.readthedocs.io/examples.html) — basic_auth Cloud 패턴

### Tertiary (LOW confidence)
- WebSearch 결과 (resolutiondate ISO 8601 파싱 형식) — 실제 Jira Cloud 반환값으로 검증 필요

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — venv에 설치된 3.10.5 소스 직접 검증
- Architecture: HIGH — jira client.py 소스 기반
- JQL 날짜 형식: MEDIUM — 공식 문서 명시 부재, Community 다수 의견
- JQL accountId 강제: HIGH — Atlassian 공식 deprecation notice
- Pitfalls: HIGH — 소스코드 + 공식 문서 교차 확인

**Research date:** 2026-04-21
**Valid until:** 2026-07-21 (안정 라이브러리, 90일)
