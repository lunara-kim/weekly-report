---
phase: "03"
plan: "01"
subsystem: jira-collection
tags: [jira, collection, classification, kst, pagination]
dependency_graph:
  requires:
    - "01-02"  # credentials.py ensure_credentials (jira_token, jira_email)
    - "02-01"  # gitlab_client.get_week_boundaries_kst()
  provides:
    - collect_jira_items  # src/jira_client.py public API
  affects:
    - main.py  # Phase 3 TODO 제거, collect_jira_items 호출 추가
tech_stack:
  added: []
  patterns:
    - jira 3.10.5 enhanced_search_issues(maxResults=0) nextPageToken 자동 처리
    - search_users(query=email) accountId 조회 (Cloud JQL 필수)
    - jira_status_map 역방향 조회로 상태 정규화
    - KST datetime strftime('%Y-%m-%d %H:%M') JQL 직접 주입
    - 클라이언트 사이드 resolutiondate 날짜 재확인 (Pitfall C 방어)
key_files:
  created:
    - src/jira_client.py
  modified:
    - main.py
decisions:
  - "accountId 조회: search_users(query=email) — display name JQL 직접 사용 불가 (Jira Cloud 2019-04-29 deprecated)"
  - "project_keys 필터 포함: config.toml project_keys가 있으면 JQL에 AND project IN (...) 추가"
  - "차주 이슈 JQL: status IN (업무등록, 개발중) — D-04 그대로, jira_status_map과 별도로 명시"
  - "계정 timezone 런타임 확인: jira_client.myself()['timeZone'] 로 KST 검증 + 경고 로그"
  - "클라이언트 사이드 날짜 재확인: JQL resolutiondate 필터 후 Python에서 week_start/end 재비교 (Pitfall C 방어)"
metrics:
  duration: "3m 28s"
  completed_date: "2026-04-21"
  tasks_completed: 2
  files_changed: 2
---

# Phase 3 Plan 01: Jira Collection & Classification Summary

## One-liner

`jira` 3.10.5 `enhanced_search_issues(maxResults=0)` 기반 Jira Cloud 이슈 수집 모듈 — accountId JQL 필터 + jira_status_map 역방향 상태 정규화 + KST datetime JQL 주입.

## What Was Built

### `src/jira_client.py` (신규 467줄)

Phase 4 포맷터가 소비할 `collect_jira_items()` 공개 API 구현:

| 함수 | 역할 |
|------|------|
| `collect_jira_items(config, jira_email, jira_token, week_start_kst, week_end_kst)` | 공개 진입점 — 금주/차주 이슈 반환 |
| `_get_account_id(jira_client, email)` | search_users(query=email)로 accountId 조회 |
| `_check_account_timezone(jira_client)` | myself()["timeZone"] 로 KST 확인 + 경고 |
| `_build_status_map(jira_status_map)` | config.toml jira_status_map 역방향 dict 구성 |
| `_build_project_clause(config)` | project_keys → JQL AND project IN (...) 절 |
| `_fetch_resolved_issues(...)` | 금주 완료 이슈 (resolutiondate 필터 + 클라이언트 재확인) |
| `_fetch_inprogress_issues(...)` | 현재 진행중 이슈 (날짜 필터 없음) |
| `_fetch_next_week_issues(...)` | 차주 예정 이슈 (업무등록/개발중 상태) |
| `_parse_resolutiondate(raw)` | Jira Cloud "+0900" 형식 → KST aware datetime |
| `_issue_to_dict(issue, status_map)` | Issue Resource → Phase 4 소비 dict |

**반환 스키마 (this_week / next_week 각 항목):**

```python
{
    "type":       "jira",
    "key":        str,          # "STONE-123"
    "title":      str,          # summary 그대로 (D-03)
    "status":     str,          # "진행중" | "완료" | "기타" (CLASS-02)
    "date_kst":   datetime | None,  # KST aware (완료일자 또는 None)
    "raw_status": str,          # Jira 원본 상태명
}
```

### `main.py` (수정 +14줄)

- `from src.jira_client import collect_jira_items` 추가
- Phase 3 TODO를 `collect_jira_items()` 실제 호출로 대체
- `creds["jira_email"]`, `creds["jira_token"]` 전달
- 금주/차주 건수 로그

## Verification Results

| 검증 항목 | 결과 |
|-----------|------|
| `src/jira_client.py` 구문 검사 | PASS |
| `main.py` 구문 검사 | PASS |
| `_build_status_map` 역방향 매핑 | PASS (pytest 없이 inline assert) |
| `_parse_resolutiondate("2026-04-20T09:00:00.000+0900")` | PASS — KST aware datetime 반환 |
| `_parse_resolutiondate(None)` | PASS — None 반환 |
| `_build_project_clause` (keys 있음/없음) | PASS |
| 모든 임포트 | PASS |

## Deviations from Plan

### Auto-fixed Issues

없음.

### Design Decisions Made During Execution

**1. `_check_account_timezone` 추가 (RESEARCH Open Question 1 대응)**
- RESEARCH.md의 Open Question 1: "Jira 계정 timezone 확인 권고"
- 구현: `jira_client.myself()["timeZone"]` 로 런타임 확인, KST가 아니면 경고 로그
- 실행 중단 없음 — 경고만 출력 (사용자가 Jira 설정 변경 가능)

**2. 클라이언트 사이드 resolutiondate 날짜 재확인**
- RESEARCH.md Pitfall C 대응: JQL timezone 불확실성
- `_fetch_resolved_issues` 에서 JQL 필터 후 Python 단에서 `week_start_kst <= d["date_kst"] <= week_end_kst` 재확인
- 범위 외 이슈는 debug 로그 후 제외

**3. `_parse_resolutiondate`에서 "+0900" → "+09:00" 정규화**
- RESEARCH.md Pitfall E: Python 3.12에서는 문제없지만 방어적으로 처리

## Known Stubs

없음. collect_jira_items()는 실제 Jira API를 호출하며 모든 반환값이 Phase 4 포맷터에 직접 전달된다.

## Threat Flags

없음. 새로운 네트워크 엔드포인트 없음 (기존 keyring 패턴 계속 사용, 자격증명 파일 저장 없음).

## Commits

| Hash | Message |
|------|---------|
| 4b8d6b3 | feat(03-01): add src/jira_client.py — Jira Cloud 이슈 수집 + 상태 정규화 |
| ab8c067 | feat(03-01): wire collect_jira_items into main.py orchestrator |

## Self-Check: PASSED

- [x] `src/jira_client.py` 존재: FOUND
- [x] `main.py` collect_jira_items 호출: FOUND
- [x] 커밋 4b8d6b3 존재: FOUND
- [x] 커밋 ab8c067 존재: FOUND
