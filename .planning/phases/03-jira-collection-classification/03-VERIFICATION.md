---
phase: 03-jira-collection-classification
verified: 2026-04-21T14:41:00+09:00
status: human_needed
score: 6/7 must-haves verified
overrides_applied: 0
human_verification:
  - test: "src/jira_client.py 단독 실행 — 금주/차주 이슈 목록 출력 확인"
    expected: "=== 금주 이슈: N건 === 형태의 출력이 나오고, 각 이슈에 [완료] 또는 [진행중] 상태가 표시된다. 차주 이슈도 0건이어도 오류 없이 출력된다."
    why_human: "실제 Jira Cloud API 연결 + keyring 자격증명이 필요하므로 자동 검증 불가"
---

# Phase 3: Jira Collection & Classification Verification Report

**Phase Goal:** 금주 완료/진행중 Jira 이슈와 차주 예정 이슈가 수집되고, 상태가 보고서 값으로 정규화된다
**Verified:** 2026-04-21T14:41:00+09:00
**Status:** human_needed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | `src/jira_client.py`를 단독 실행하면 금주 담당자=김은혜의 완료/진행중 이슈 목록이 출력된다 | ? HUMAN | `__main__` 블록 구현 완료, 실제 Jira API 호출 필요 |
| 2 | 차주 담당자=김은혜, 상태=업무등록/개발중인 이슈 목록이 수집된다 (없으면 빈 리스트) | ✓ VERIFIED | `_fetch_next_week_issues()` 구현, 빈 리스트 반환 경로 존재 (line 288-290) |
| 3 | Jira 이슈 상태가 config.toml 매핑에 따라 '진행중' 또는 '완료'로 변환된다 | ✓ VERIFIED | `_build_status_map()` + `status_map.get(raw_status, "기타")` — 역방향 맵 로직 검증 완료 |
| 4 | JQL assignee 필터는 accountId를 사용한다 (email로 search_users 조회) | ✓ VERIFIED | `_get_account_id()` — `search_users(query=email)` → `users[0].accountId` (line 118, 127) |
| 5 | JQL 날짜는 explicit KST 문자열('YYYY-MM-DD HH:MM')을 사용한다 — startOfWeek() 금지 | ✓ VERIFIED | `strftime('%Y-%m-%d %H:%M')` 사용 (line 185-186); `startOfWeek` 는 주석에만 존재 (금지 설명) |
| 6 | 페이지네이션은 enhanced_search_issues(maxResults=0)로 처리된다 | ✓ VERIFIED | `enhanced_search_issues` 9회, `maxResults=0` 4회 — 완료/진행중/차주 각 쿼리에 적용 |
| 7 | main.py의 Phase 3 TODO가 collect_jira_items() 실제 호출로 교체된다 | ✓ VERIFIED | `# TODO Phase 3` 제거됨, `jira_result = collect_jira_items(...)` 호출로 대체 (main.py line 97-108) |

**Score:** 6/7 truths verified (Truth 1은 실제 API 호출로만 확인 가능)

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `src/jira_client.py` | `collect_jira_items()` 공개 API — `this_week / next_week list[dict]` 반환 | ✓ VERIFIED | 467줄, 문법 정상, 모든 필수 함수 구현 |
| `main.py` | Phase 3 Jira 수집 호출 와이어링 | ✓ VERIFIED | import 추가, TODO 제거, `jira_result = collect_jira_items(...)` 호출 |

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `src/jira_client.py` | Jira Cloud REST API | `JIRA(basic_auth=...).enhanced_search_issues()` | ✓ VERIFIED | `JIRA(server=..., basic_auth=(jira_email, jira_token))` (line 370-373), `enhanced_search_issues(maxResults=0)` 3곳 |
| `src/jira_client.py` | `src/gitlab_client.py` | `from src.gitlab_client import get_week_boundaries_kst` | ✓ PARTIAL | import가 `__main__` 블록 내부에만 존재 (line 440) — `collect_jira_items()` 자체는 주차 경계를 파라미터로 받으므로 모듈 수준 import 불필요. 단독 실행 시는 정상 작동 |
| `src/jira_client.py` | `config.toml [jira_status_map]` | `_build_status_map()` 역방향 조회 | ✓ VERIFIED | `_build_status_map(config["jira_status_map"])` (line 390), 역방향 dict 생성 확인 |
| `main.py` | `src/jira_client.py` | `collect_jira_items()` 호출 | ✓ VERIFIED | `from src.jira_client import collect_jira_items` (line 17) + 실제 호출 (line 98) |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|--------------|--------|--------------------|--------|
| `src/jira_client.py` | `issues` (ResultList) | `jira_client.enhanced_search_issues(jql_str=jql, maxResults=0)` | ✓ Yes — 실제 Jira API 쿼리 | ✓ VERIFIED (코드 경로 확인; API 응답은 human 확인 필요) |
| `src/jira_client.py` | `this_week` | `_fetch_resolved_issues() + _fetch_inprogress_issues()` | ✓ Yes — API 결과 변환 | ✓ FLOWING |
| `src/jira_client.py` | `next_week` | `_fetch_next_week_issues()` | ✓ Yes — API 결과 변환 (빈 리스트 허용) | ✓ FLOWING |
| `main.py` | `jira_result` | `collect_jira_items(config, creds, week_start, week_end)` | ✓ Yes — 실제 호출 | ✓ VERIFIED |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| `src/jira_client.py` 문법 검사 | `python -c "import ast; ast.parse(open('src/jira_client.py').read())"` | 오류 없음 | ✓ PASS |
| `main.py` 문법 검사 | `python -c "import ast; ast.parse(open('main.py').read())"` | 오류 없음 | ✓ PASS |
| `python main.py --help` | `.venv/Scripts/python main.py --help` | exit code 0, `--dry-run` 옵션 출력 | ✓ PASS |
| `_build_status_map` 역방향 맵 | inline 검증 | `"개발중" -> "진행중"`, `"Done" -> "완료"`, 미매핑 -> `"기타"` | ✓ PASS |
| `maxResults=0` 3회 이상 사용 | count in source | 4회 (완료/진행중/차주/기타 핸들러) | ✓ PASS |
| 금지 패턴 부재 | `startOfWeek/startOfDay/startAt/search_users(user=` | 모두 0건 (주석 내 언급만 존재) | ✓ PASS |
| 단독 실행 블록 | `__main__` 블록 존재 | line 427-467 구현 완료 | ✓ PASS |
| Jira Cloud 감지 확인 | `_is_cloud` 체크 | `getattr(jira_client, "_is_cloud", False)` (line 376) | ✓ PASS |
| timezone 런타임 확인 | `myself()` 호출 | `_check_account_timezone()` + `myself().get("timeZone")` (line 140) | ✓ PASS |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|----------|
| COLL-03 | 03-01 | 해당 주 본인 담당의 Jira 이슈(완료/진행중) 수집 | ✓ SATISFIED | `_fetch_resolved_issues()` + `_fetch_inprogress_issues()` → `this_week` 리스트 |
| COLL-04 | 03-01 | 차주 본인 담당의 Jira 이슈(업무등록/개발중) 수집 | ✓ SATISFIED | `_fetch_next_week_issues()`, `next_week_statuses = ["업무등록", "개발중"]` (line 395) |
| CLASS-02 | 03-01 | Jira 이슈 상태를 config.toml 매핑에 따라 변환 | ✓ SATISFIED | `_build_status_map(config["jira_status_map"])` → `status_map.get(raw_status, "기타")` in `_issue_to_dict()` |

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `src/jira_client.py` | 7 | `startOfWeek` 문자열 | ℹ️ Info | 주석 내 금지 패턴 언급 — 실제 JQL 사용 없음, 설명용 텍스트 |
| `src/jira_client.py` | - | `from __future__ import annotations` 누락 | ℹ️ Info | Python 3.14 환경 — `str \| None` 등 union 타입 문법 네이티브 지원, 런타임 영향 없음 |
| `main.py` | 98 | 변수명 `jira_result` (계획은 `jira_items`) | ℹ️ Info | 코스메틱 차이. Phase 4 미구현 상태이므로 Phase 4에서 소비 시 맞춰 정정 가능 |
| `src/jira_client.py` | 440 | `get_week_boundaries_kst` import가 `__main__` 블록에만 존재 | ℹ️ Info | `collect_jira_items()` 공개 API는 주차 경계를 파라미터로 받으므로 모듈 수준 import 불필요 — 설계상 올바름 |

블로커 없음. 모든 안티패턴은 정보성(Info) 수준.

### Human Verification Required

#### 1. 단독 실행 — 금주/차주 이슈 출력 확인

**테스트:** `.venv/Scripts/python -m src.jira_client` 실행  
(또는 `cd C:\Users\hi\git\weekly-report && .venv\Scripts\python -m src.jira_client`)

**Expected:**
```
KST window: 2026-04-20T00:00:00+09:00 ~ 2026-04-23T23:59:59+09:00
... [INFO] Jira 계정 timezone 확인: Asia/Seoul (KST — 정상)
... [INFO] Jira accountId 확인: <accountId>
... [INFO] 금주 완료 JQL: assignee = "<accountId>" AND project IN (...)...
... [INFO] Jira 수집 완료: 금주 N건 (완료 X건 + 진행중 Y건), 차주 M건

=== 금주 이슈: N건 ===
  [완료] STONE-123 | 4월 21일 | 이슈 제목
  [진행중] STONE-456 | 날짜없음 | 이슈 제목

=== 차주 이슈: M건 ===
  [진행중] STONE-789 | 이슈 제목
```
(이슈가 없으면 N/M이 0이어도 오류 없이 위 형식으로 출력)

**Why human:** 실제 Jira Cloud API 호출 + keyring에 저장된 자격증명 필요. CI/CD 또는 자동 검증으로 수행 불가.

---

## Deviations Summary

아래 3가지 사항은 PLAN 명세와 다르지만 기능적으로 동등하거나 올바른 설계 결정이다:

1. **`from __future__ import annotations` 누락**: Python 3.14는 `X | Y` union 타입 문법을 네이티브 지원. 런타임 영향 없음.
2. **`get_week_boundaries_kst` import 위치**: PLAN key_link는 모듈 수준 import를 기술했으나, `collect_jira_items()`의 API 설계상 주차 경계를 파라미터로 받으므로 모듈 수준 import가 불필요. `__main__` 블록에서 단독 실행용으로만 import — 올바른 설계.
3. **변수명 `jira_result` vs `jira_items`**: PLAN Task 2 예시 코드는 `jira_items` 사용, 실제 구현은 `jira_result`. Phase 4 미구현 상태에서 소비 시 일치시키면 됨.

---

## Gaps Summary

자동 검증 가능한 범위 내에서 **블로킹 갭 없음**.

Truth 1 (단독 실행 이슈 목록 출력)은 실제 Jira API 연결이 필요해 인간 검증으로 위임. 코드 구현 자체(\_\_main\_\_ 블록, collect_jira_items 호출, 출력 포맷)는 완전히 구현되어 있음.

---

_Verified: 2026-04-21T14:41:00+09:00_
_Verifier: Claude (gsd-verifier)_
