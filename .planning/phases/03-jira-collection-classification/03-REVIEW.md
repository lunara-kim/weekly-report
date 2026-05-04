---
phase: 03-jira-collection-classification
reviewed: 2026-04-21T00:00:00+09:00
depth: standard
files_reviewed: 2
files_reviewed_list:
  - src/jira_client.py
  - main.py
findings:
  critical: 0
  warning: 3
  info: 4
  total: 7
status: issues_found
---

# Phase 03: Code Review Report

**Reviewed:** 2026-04-21
**Depth:** standard
**Files Reviewed:** 2
**Status:** issues_found

## Summary

`src/jira_client.py`는 Jira Cloud 이슈 수집 로직을 구현하며, 전반적으로 설계 의도(KST 직접 주입, accountId 기반 필터, nextPageToken 루프)를 잘 따르고 있습니다. 단, `_parse_resolutiondate`의 날짜 문자열 정규화 로직이 `-` 오프셋 timezone을 잘못 처리하며, 차주 상태 목록이 config가 아닌 코드에 하드코딩되어 있는 구조적 문제가 있습니다. `main.py`는 간결하고 안전하나 로그 파일 인코딩 관련 잠재적 문제가 있습니다.

---

## Warnings

### WR-01: `_parse_resolutiondate` — 음수 오프셋 timezone 처리 버그

**File:** `src/jira_client.py:67`

**Issue:** 밀리초 제거 후 timezone suffix를 추출할 때 `rfind("+")` 만 사용합니다. Jira 서버가 UTC-offset 형식(예: `"2026-04-20T09:00:00.000-0500"`)을 반환하면 `rfind("+")` 가 `-1`을 반환하여 `normalized[normalized.rfind("+"):]` 가 `normalized[-1:]` — 즉 마지막 문자 1개만 추출됩니다. 결과 문자열은 `fromisoformat` 파싱에 실패하고 fallback으로 날짜만 추출되어 timezone 정보가 소실됩니다.

현재 운영 환경이 KST(+09:00) 전용이므로 즉시 충돌이 발생하지는 않지만, Jira 계정 timezone이 변경되거나 타 계정 데이터를 처리할 경우 조용히 잘못된 날짜를 반환합니다.

**Fix:**
```python
# 기존 코드 (line 67):
normalized = normalized.split(".")[0] + normalized[normalized.rfind("+"):]

# 수정: + 와 - 모두 처리
date_part, _, ms_and_tz = normalized.partition(".")
# ms_and_tz 예: "000+0900" or "000-0500"
# timezone 부호 위치를 ms 이후에서 찾아야 함
tz_plus = ms_and_tz.rfind("+")
tz_minus = ms_and_tz.rfind("-")
tz_idx = max(tz_plus, tz_minus)
if tz_idx != -1:
    normalized = date_part + ms_and_tz[tz_idx:]
else:
    normalized = date_part
```

---

### WR-02: 차주 상태 목록 하드코딩 — config.toml 변경 반영 불가

**File:** `src/jira_client.py:395`

**Issue:** `next_week_statuses = ["업무등록", "개발중"]`이 `collect_jira_items` 함수 본문에 하드코딩되어 있습니다. 프로젝트는 `config.toml`의 `[jira_status_map]`을 통해 Jira 상태를 외부에서 관리하도록 설계되었으나, 차주 상태만 config를 우회합니다. config.toml에서 상태명을 변경해도 차주 쿼리에는 반영되지 않아 조용한 기능 오작동이 발생합니다.

**Fix:**
```toml
# config.toml에 추가:
[jira_status_map]
"완료" = ["완료", "Done", "Resolved", "Closed"]
"진행중" = ["진행중", "개발중", "In Progress", "업무등록"]
"차주" = ["업무등록", "개발중"]   # ← 차주 전용 항목 추가
```

```python
# jira_client.py collect_jira_items() 내 line 395 수정:
# next_week_statuses = ["업무등록", "개발중"]  # 하드코딩 제거
next_week_statuses: list[str] = config["jira_status_map"].get("차주", ["업무등록", "개발중"])
```

config에 `"차주"` 키가 없으면 기존 기본값으로 폴백하도록 작성하면 하위 호환성도 유지됩니다.

---

### WR-03: 완료 이슈 중 `date_kst=None`인 항목이 조용히 포함됨

**File:** `src/jira_client.py:220-227`

**Issue:** `_fetch_resolved_issues`의 클라이언트 사이드 필터(line 220)는 `date_kst is not None`인 경우만 날짜 범위를 검사합니다. `date_kst`가 `None`인 이슈(resolutiondate가 없거나 파싱 실패)는 `if` 블록을 통과하지 않아 그냥 `items`에 추가됩니다(line 227). 즉, resolutiondate가 없는 "완료" 이슈도 금주 완료 목록에 포함되며 후속 포맷터가 `date_kst=None`인 완료 이슈를 받게 됩니다.

**Fix:**
```python
# line 220-227 수정
for issue in issues:
    d = _issue_to_dict(issue, status_map)
    if d["date_kst"] is None:
        logger.warning(
            f"  완료 이슈 {issue.key} resolutiondate 없음 — 금주 완료 목록에서 제외"
        )
        continue
    if not (week_start_kst <= d["date_kst"] <= week_end_kst):
        logger.debug(
            f"  완료 이슈 {issue.key} resolutiondate={d['date_kst'].isoformat()} "
            f"이 주 범위 외 — 클라이언트 사이드 필터로 제외"
        )
        continue
    items.append(d)
```

---

## Info

### IN-01: 로그 파일 인코딩 cp949 — UnicodeEncodeError 위험

**File:** `main.py:34`

**Issue:** `FileHandler`의 `encoding="cp949"`는 cp949(EUC-KR) 범위에 없는 문자(일부 특수문자, 이모지, cp949 미포함 한자 등)가 로그 메시지에 포함될 경우 `UnicodeEncodeError`를 발생시킵니다. Jira summary나 GitLab 커밋 메시지에 이러한 문자가 포함되면 로깅 자체가 예외를 일으킵니다.

**Fix:**
```python
fh = logging.FileHandler(LOG_PATH, mode="a", encoding="utf-8")
```
Windows 메모장도 BOM 없는 UTF-8을 기본 지원하며, Windows 10 1903 이후 콘솔도 UTF-8 코드페이지(chcp 65001)를 지원합니다. UTF-8로 변경해도 한글 가독성에 문제가 없습니다.

---

### IN-02: `enhanced_search_issues` None 반환 방어코드 — 실제로 동작하지 않을 가능성

**File:** `src/jira_client.py:209, 267, 313`

**Issue:** `if issues is None` 체크가 세 쿼리 함수에 모두 있습니다. `jira` 3.10.5 라이브러리에서 `enhanced_search_issues`는 실패 시 `JIRAError`를 발생시키거나 빈 리스트(`[]`)를 반환하며 `None`을 반환하지 않습니다. 이 체크는 결코 참이 되지 않아 dead code입니다. `@cloud_api` 데코레이터 동작이 변경될 경우를 대비한 방어 코드라면 주석으로 의도를 명시하는 것이 낫습니다.

**Fix:**
```python
# 현재:
if issues is None:
    logger.error("enhanced_search_issues가 None을 반환했습니다...")
    return []

# 개선안: 타입 가드로 명시적으로 처리하거나 주석 보강
# jira 3.10.5에서 enhanced_search_issues는 None을 반환하지 않으나,
# 향후 라이브러리 버전 변경 시를 위한 방어 코드
if not isinstance(issues, list):
    logger.error(f"enhanced_search_issues 예상치 못한 반환 타입: {type(issues)}")
    return []
```

---

### IN-03: `map_items` 반환값 무시 — 암묵적 in-place 변경

**File:** `main.py:94`

**Issue:** `map_items(gitlab_items, config["category_map"]["rules"])` 호출에서 반환값을 무시합니다. `map_items`가 `gitlab_items`를 in-place로 변경한다면 이 패턴은 동작하지만, Python 관례상 in-place 변경 함수는 `None`을 반환하거나 명시적으로 문서화되어야 합니다. `map_items`의 실제 동작이 in-place인지 새 리스트 반환인지 불분명하면 버그 탐지가 어려워집니다.

**Fix:** `map_items`가 in-place 변경이 맞다면 반환값 없이(또는 `None` 반환) 설계를 명확히 하고 main.py 호출부에 주석 추가:
```python
map_items(gitlab_items, config["category_map"]["rules"])  # in-place 상태 분류
```
또는 새 리스트 반환 방식으로 일관성을 유지:
```python
gitlab_items = map_items(gitlab_items, config["category_map"]["rules"])
```

---

### IN-04: `_get_account_id` — 여러 계정 일치 시 첫 번째 사용자 무조건 선택

**File:** `src/jira_client.py:127`

**Issue:** `search_users(query=email, maxResults=5)` 결과가 여러 건일 때 `users[0].accountId`를 조용히 사용합니다. 동일 이메일 접두사를 공유하는 계정이 여럿 존재할 경우(예: `kim@company.com`, `kim@subsidiary.com`) 의도하지 않은 계정 ID가 사용될 수 있습니다.

**Fix:**
```python
users = jira_client.search_users(query=email, maxResults=5)
# 정확한 이메일 일치 계정 필터링
exact = [u for u in users if getattr(u, "emailAddress", "") == email]
if not exact:
    raise RuntimeError(
        f"Jira 사용자를 찾을 수 없습니다 (정확한 이메일 일치 없음): {email}"
    )
if len(exact) > 1:
    logger.warning(f"동일 이메일로 복수 계정 발견 — 첫 번째 사용: {[u.accountId for u in exact]}")
account_id = exact[0].accountId
```

---

_Reviewed: 2026-04-21_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
