---
phase: 02-gitlab-collection-classification
verified: 2026-04-21T04:30:00+09:00
status: human_needed
score: 10/10
overrides_applied: 0
human_verification:
  - test: "python main.py --dry-run 실행 후 실제 GitLab 서버에서 MR/커밋이 수집되는지 확인"
    expected: "GitLab 항목 수집: N건 로그가 출력되고 카테고리 분류 완료: N건이 뒤따름. 오류 없이 === 주간보고 자동화 완료 === 로 종료."
    why_human: "실제 GitLab 서버(server_url, group_path 교체 필요)와 keyring PAT 없이는 프로그래밍으로 검증 불가. 네트워크 의존성."
  - test: "python -m src.gitlab_client 단독 실행 후 KST window 출력과 수집 결과 확인"
    expected: "KST window: 2026-04-20T00:00:00+09:00 ~ 2026-04-23T23:59:59+09:00, 수집 결과 N건, 날짜 형식이 M월 D일 로 출력됨"
    why_human: "실제 GitLab 서버 연결 필요. 날짜 형식(%-m/%-d 미사용)은 정적으로 검증됐으나 실제 출력은 런타임에만 확인 가능."
  - test: "config.toml의 server_url과 group_path를 실제 회사 GitLab 값으로 교체 후 실행"
    expected: "현재 플레이스홀더('https://gitlab.yourcompany.com', 'hecto-dev')를 실제 값으로 교체해야 정상 동작"
    why_human: "플레이스홀더는 플랜에서 명시적으로 사용자 교체 필요로 지정됨. 사용자가 직접 확인해야 하는 1회성 설정."
---

# Phase 2: GitLab 수집 + 카테고리 분류 검증 보고서

**Phase Goal:** 해당 주 월~목 본인의 GitLab 커밋과 머지된 MR을 KST 경계로 수집하고, 구분 컬럼을 자동 판단한다. 산출물: src/gitlab_client.py (수집 + PAT 만료 체크), src/mapper.py (구분 분류)
**Verified:** 2026-04-21T04:30:00+09:00
**Status:** human_needed (자동 검증 10/10 통과, 실제 GitLab 서버 연결 확인 필요)
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|---------|
| 1 | src/gitlab_client.py 파일이 존재한다 | VERIFIED | 파일 345줄, AST 문법 오류 없음 |
| 2 | collect_week_items() 공개 API가 존재하고 올바른 시그니처를 가진다 | VERIFIED | line 229: `def collect_week_items(config, pat, week_start_kst, week_end_kst) -> list[dict]` |
| 3 | PAT 만료 30일 이내 경고 구현됨 | VERIFIED | line 54-76: `_check_pat_expiry()`, warn_days=30, logger.warning + logger.error 분기 |
| 4 | GitLab 버전 감지 (gl.version(), 18.6+ 분기)가 구현됨 | VERIFIED | line 40-51: `_supports_merged_after()`, `gl_client.version()` 호출, `(major, minor) >= (18, 6)` 비교 |
| 5 | GroupProject → Project 변환이 구현됨 (raw group.projects 직접 사용 금지) | VERIFIED | line 284, 299: `gl_client.projects.get(gp.id, lazy=False)` 패턴 확인 |
| 6 | MR SHA 중복 제거(seen_commit_shas set)가 구현됨 | VERIFIED | line 279: `seen_commit_shas: set[str] = set()` 초기화, line 146: MR 커밋 추가, line 199: 독립 커밋 제외 |
| 7 | KST 경계 계산이 ZoneInfo("Asia/Seoul")를 사용한다 (naive datetime.now() 금지) | VERIFIED | line 14: `from zoneinfo import ZoneInfo`, line 21: `KST = ZoneInfo("Asia/Seoul")`, line 33: `datetime.now(tz=KST)` |
| 8 | Windows 안전 날짜 포맷 사용 (%-m/%-d//%#m/%#d 금지) | VERIFIED | 소스 전체 스캔: 금지 패턴 없음. line 83: `f"{dt_kst.month}월 {dt_kst.day}일"` f-string 방식 사용 |
| 9 | src/mapper.py 파일이 존재하고 classify_item() + map_items() 공개 API를 가진다 | VERIFIED | 파일 105줄, AST 오류 없음. line 21: `classify_item()`, line 44: `map_items()` |
| 10 | main.py가 collect_week_items와 map_items를 모두 와이어링한다 | VERIFIED | line 16-17: import 확인. line 76-90: get_week_boundaries_kst() → collect_week_items() → map_items() 순서대로 호출 |

**Score:** 10/10 truths verified

---

## Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `src/gitlab_client.py` | GitLab 수집 모듈 (수집 + PAT 체크) | VERIFIED | 345줄, 공개 API: collect_week_items(), get_week_boundaries_kst() |
| `src/mapper.py` | 카테고리 분류 모듈 | VERIFIED | 105줄, 공개 API: classify_item(), map_items() |
| `main.py` | 오케스트레이터 (Phase 2 와이어링) | VERIFIED | Phase 2 TODO 교체됨, Phase 3/4 TODO 남아 있음 |
| `config.toml` | group_path 키 추가 | VERIFIED | line 13: `group_path = "hecto-dev"` (플레이스홀더) |
| `requirements.txt` | tzdata>=2024.1 추가 | VERIFIED | line 5: `tzdata>=2024.1` 확인 |

---

## Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `main.py` | `src/gitlab_client.py` | `from src.gitlab_client import collect_week_items, get_week_boundaries_kst` | WIRED | line 16 import + line 76, 81 호출 |
| `main.py` | `src/mapper.py` | `from src.mapper import map_items` | WIRED | line 17 import + line 90 호출 |
| `collect_week_items` | `config["category_map"]["rules"]` | `map_items(gitlab_items, config["category_map"]["rules"])` | WIRED | main.py line 90 |
| `collect_week_items` | `_check_pat_expiry` | 내부 호출 | WIRED | gitlab_client.py line 270 |
| `collect_week_items` | `_supports_merged_after` | 내부 호출 | WIRED | gitlab_client.py line 271 |
| `_collect_mrs_for_project` | `seen_commit_shas` | in-place set 뮤테이션 | WIRED | line 146: `seen_commit_shas.add(c.id)` |
| `_collect_commits_for_project` | `seen_commit_shas` | 제외 필터 | WIRED | line 199: `if c.id in seen_commit_shas: continue` |

---

## Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|--------------|--------|--------------------|--------|
| `collect_week_items` | `all_items` | `project.mergerequests.list()`, `project.commits.list()` | GitLab API 실제 쿼리 (런타임 의존) | WIRED — 실제 API 호출 코드 확인됨 |
| `map_items` | `item["category"]` | `classify_item(item["repo_name"], rules)` → `re.search()` | rules는 config.toml에서 로드 | FLOWING — 정적 검증으로 6개 테스트 케이스 전부 통과 |
| `main.py` | `gitlab_items` | `collect_week_items()` 반환값 | GitLab 서버 연결 필요 | WIRED — 코드 경로 완전함, 런타임 확인은 인간 검증 필요 |

---

## Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| mapper 분류 로직 정확성 | Python 인라인: `re.search(rules, repo_names)` | StoneFM/날씨정보/관리자/2.0/기타 모두 정확 매핑 | PASS |
| 금지 날짜 포맷 없음 | `grep "%-m\|%-d\|%#m\|%#d" src/gitlab_client.py` | 매칭 없음 | PASS |
| pytz/naive datetime 없음 | `grep "pytz\|datetime\.now()\b\|os\.environ"` | 매칭 없음 | PASS |
| Python 문법 유효성 | `ast.parse()` 3개 파일 | 모두 오류 없음 | PASS |
| GitLab 실제 수집 | `python main.py --dry-run` | 실행 불가 (서버 연결 필요) | SKIP |

---

## Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|---------|
| COLL-01 | 02-01 | 해당 주 월~목 본인의 GitLab 커밋을 수집 (이메일 다중 매핑) | SATISFIED | `_collect_commits_for_project()`: author_email client-side 필터, KST authored_date 필터, 9시간 버퍼 |
| COLL-02 | 02-01 | 해당 주 월~목 본인의 GitLab MR(머지된 것)을 수집 | SATISFIED | `_collect_mrs_for_project()`: state="merged", KST merged_at 필터, seen_commit_shas 중복 제거 |
| CLASS-01 | 02-02 | 레포명/브랜치명 패턴으로 구분 컬럼 자동 판단 (regex, 미매핑 시 기타) | SATISFIED | `classify_item()`: re.search() first-match-wins, 방어 경로 "기타", `map_items()`: in-place 배치 처리 |

---

## Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `config.toml` | 6 | `server_url = "https://gitlab.yourcompany.com"` (플레이스홀더) | Info | 사용자가 실제 값으로 교체 필요 — 플랜에서 명시적으로 허용된 플레이스홀더 |
| `config.toml` | 13 | `group_path = "hecto-dev"` (플레이스홀더) | Info | 사용자가 실제 GitLab 그룹 슬러그로 교체 필요 — 플랜에서 명시적으로 허용된 플레이스홀더 |

두 플레이스홀더 모두 플랜(02-01-PLAN.md, 02-01-SUMMARY.md)에서 "의도적 플레이스홀더"로 명시 문서화됨. 자동화 목표 달성에는 영향 없음 (실행 전 사용자가 교체하는 1회성 설정).

---

## Human Verification Required

### 1. 실제 GitLab 서버 연결 통합 테스트

**Test:** config.toml의 `server_url`과 `group_path`를 실제 회사 GitLab 값으로 교체한 후 `python main.py --dry-run` 실행
**Expected:** 아래 로그 순서대로 출력되고 오류 없이 종료:
1. `주차 범위(KST): 2026-04-20T00:00:00+09:00 ~ 2026-04-23T23:59:59+09:00`
2. `GitLab 버전 감지: X.Y.Z (merged_after 지원=True/False)`
3. `GitLab PAT 유효: N일 남음 ...` (또는 만료 경고)
4. `그룹 'your-group' 하위 프로젝트 수 (서브그룹 포함): N`
5. `GitLab 항목 수집: N건`
6. `카테고리 분류 완료: N건`
7. `=== 주간보고 자동화 완료 ===`
**Why human:** 실제 GitLab 서버(회사 인트라넷), keyring에 저장된 PAT 없이는 프로그래밍으로 네트워크 응답 검증 불가

### 2. 날짜 형식 실제 출력 확인

**Test:** `python -m src.gitlab_client` 실행 후 수집 결과 출력 확인
**Expected:** 날짜가 `4월 21일` 형식(M월 D일)으로 출력됨. `04월 21일` 형식(제로패딩)이 아닌지 확인.
**Why human:** f-string 사용은 정적으로 확인했으나 실제 런타임 출력은 GitLab 서버 연결 필요

### 3. 카테고리 분류 실제 레포명 매핑 확인

**Test:** 수집된 gitlab_items 출력에서 각 항목의 category 값이 config.toml 규칙대로 분류되는지 확인
**Expected:** stonefm 관련 레포 → "StoneFM", 날씨 관련 → "날씨정보(한줄날씨)", admin/관리 → "관리자", 2.0 관련 → "2.0", 나머지 → "기타"
**Why human:** 실제 회사 GitLab 레포명 패턴이 config.toml 규칙과 맞는지는 런타임에만 확인 가능

---

## Gaps Summary

자동 검증 범위 내 갭 없음. 10개 must-have 항목 전부 정적 검증 통과.

플레이스홀더(server_url, group_path)는 플랜에서 명시적으로 허용된 것이며 실제 갭이 아님.

유일한 미결 사항은 실제 GitLab 서버 연결이 필요한 런타임 동작 검증으로, 인간 검증 섹션에 구조화됨.

---

_Verified: 2026-04-21T04:30:00+09:00_
_Verifier: Claude (gsd-verifier)_
