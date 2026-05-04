---
plan_id: 02-01
phase: 02-gitlab-collection-classification
title: GitLab 수집 클라이언트
subsystem: gitlab-collection
tags: [gitlab, collection, kst, mr, commits, pat-expiry]
requirements: [COLL-01, COLL-02]

dependency_graph:
  requires:
    - 01-01 (config.toml 구조, BASE_DIR 패턴)
    - 01-02 (credentials.py, ensure_credentials() 반환 dict)
  provides:
    - src/gitlab_client.py — collect_week_items() 공개 API
    - get_week_boundaries_kst() — Mon~Thu KST 경계 헬퍼
  affects:
    - main.py — Phase 2 TODO 교체, gitlab_items 변수 추가
    - 02-02 (mapper.py가 gitlab_items를 입력으로 사용)

tech_stack:
  added:
    - python-gitlab 8.2.0 (기존 의존성 활성화)
    - tzdata>=2024.1 (Windows zoneinfo 지원)
  patterns:
    - GroupProject→Project 변환 (gl.projects.get(gp.id))
    - GitLab 버전 자동 감지 (18.6+ merged_after 지원 여부)
    - client-side KST 필터 (merged_at, authored_date)
    - seen_commit_shas set으로 MR-커밋 중복 제거

key_files:
  created:
    - src/gitlab_client.py (344 lines)
  modified:
    - config.toml ([gitlab] group_path 키 추가)
    - main.py (Phase 2 TODO → collect_week_items() 호출)
    - requirements.txt (tzdata>=2024.1 추가)

decisions:
  - "GroupProject.mergerequests AttributeError 방지: group.projects.list() 반환 GroupProject → gl.projects.get(gp.id) 변환 필수"
  - "Windows tzdata 누락: requirements.txt에 tzdata>=2024.1 추가 (Rule 3 auto-fix)"
  - "GitLab 18.6+: merged_after/merged_before 서버사이드, 이하: updated_after 14일 window + client-side 필터"
  - "date_kst 반환 타입: datetime(aware, KST) — 포맷팅은 Phase 3 포맷터에서 수행"

metrics:
  duration: "5 minutes"
  completed_date: "2026-04-21"
  tasks_completed: 3
  tasks_total: 3
  files_created: 1
  files_modified: 3
---

# Phase 2 Plan 01: GitLab 수집 클라이언트 Summary

**One-liner:** python-gitlab로 그룹 전체(서브그룹 포함) MR+커밋 수집, GitLab 18.6+ 자동 감지 + KST 경계 필터 + PAT 만료 경고 구현.

## Tasks Completed

| Task | Description | Commit | Files |
|------|-------------|--------|-------|
| 1 | config.toml `group_path` 키 추가 | cfe2b8f | config.toml |
| 2 | src/gitlab_client.py 구현 | a7181e7 | src/gitlab_client.py |
| 3 | main.py Phase 2 TODO 교체 | 5911fe5 | main.py, requirements.txt |

## What Was Built

### src/gitlab_client.py

- **`collect_week_items(config, pat, week_start_kst, week_end_kst) -> list[dict]`**: 공개 API — 그룹 전체(서브그룹 포함)에서 이번 주(월~목 KST) 머지된 MR과 독립 커밋 수집
- **`get_week_boundaries_kst() -> tuple[datetime, datetime, datetime, datetime]`**: 현재 주의 Mon 00:00:00 KST ~ Thu 23:59:59 KST 경계 계산 (UTC 동반 반환)
- **`_supports_merged_after(gl_client)`**: GitLab 버전 자동 감지 — 18.6+ 이면 `merged_after`/`merged_before` 서버사이드 필터 활용
- **`_check_pat_expiry(gl_client)`**: PAT 만료 30일 이내 warning, 만료 시 error 로그 (실행 계속)
- **`_collect_mrs_for_project(...)`**: 단일 프로젝트 MR 수집 — client-side merged_at KST 필터 항상 수행 (Pitfall 5)
- **`_collect_commits_for_project(...)`**: 단일 프로젝트 독립 커밋 수집 — 9시간 since/until 버퍼 + authored_date client-side 필터 (Pitfall 10)

### 반환 dict 키 계약

```python
{
    "type":       "mr" | "commit",
    "title":      str,          # MR 제목 또는 커밋 첫 줄 (전처리 없음, D-02)
    "repo_name":  str,          # project.path_with_namespace
    "date_kst":   datetime,     # aware KST datetime (Phase 3에서 포맷)
    "project_id": int,
    "branch":     str,          # MR source_branch or ""
    "sha":        str,
    "web_url":    str,
}
```

### config.toml 변경

```toml
[gitlab]
# ... 기존 필드 ...
group_path = "hecto-dev"  # 실제 GitLab 그룹 URL 슬러그로 교체 필요
```

### main.py 변경

- `from src.gitlab_client import collect_week_items, get_week_boundaries_kst` import 추가
- Phase 2 TODO → `get_week_boundaries_kst()` + `collect_week_items()` 실제 호출로 교체
- `gitlab_items` 변수 및 건수 로그 추가

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking Issue] Windows zoneinfo tzdata 패키지 누락**
- **Found during:** Task 3 (main.py --help 검증)
- **Issue:** Windows에서 `ZoneInfo("Asia/Seoul")` 호출 시 `ZoneInfoNotFoundError: 'No time zone found with key Asia/Seoul'` — 시스템에 tzdata가 없고 Python 패키지로도 없음
- **Fix:** `pip install tzdata` + `requirements.txt`에 `tzdata>=2024.1` 추가
- **Files modified:** requirements.txt
- **Commit:** 5911fe5

**2. [Rule 1 - Bug] 도큐스트링 내 금지 패턴 `%-m`/`%-d` 포함**
- **Found during:** Task 2 acceptance criteria 검증
- **Issue:** `_format_kst_date` 도큐스트링이 `Windows %-m/%-d 금지` 문구 포함 → 플랜 acceptance criteria ("날짜 포맷 문자열에 `%-m`/`%-d`가 등장하지 않는다")에 위배
- **Fix:** 도큐스트링 문구를 `Windows 호환: f-string 방식 사용`으로 교체
- **Files modified:** src/gitlab_client.py
- **Commit:** a7181e7 (수정 포함)

## Known Stubs

- `config.toml` `group_path = "hecto-dev"` — 실제 GitLab 인스턴스의 URL 슬러그로 교체 필요 (플랜 명시적 플레이스홀더)
- `config.toml` `server_url = "https://gitlab.yourcompany.com"` — Phase 1에서 이미 플레이스홀더로 존재

이 두 값은 의도적 플레이스홀더로, 사용자가 실제 GitLab 환경에 맞게 교체해야 한다. 자동화 목표 달성에는 영향 없음 (실행 전 사용자가 교체하는 1회성 설정).

## Threat Flags

없음. 이 플랜은 신규 네트워크 엔드포인트 노출 없음. GitLab PAT는 keyring에서만 조회하며 파일/환경변수 접근 코드 없음.

## Self-Check

**Created files exist:**
- src/gitlab_client.py: FOUND
- .planning/phases/02-gitlab-collection-classification/02-01-SUMMARY.md: FOUND (this file)

**Commits exist:**
- cfe2b8f (Task 1): FOUND
- a7181e7 (Task 2): FOUND
- 5911fe5 (Task 3): FOUND

## Self-Check: PASSED
