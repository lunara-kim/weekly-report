---
phase: 01-project-skeleton-credentials
reviewed: 2026-04-21T00:00:00Z
depth: standard
files_reviewed: 6
files_reviewed_list:
  - .gitignore
  - config.toml
  - main.py
  - requirements.txt
  - src/__init__.py
  - src/credentials.py
findings:
  critical: 0
  warning: 3
  info: 3
  total: 6
status: issues_found
---

# Phase 01: Code Review Report

**Reviewed:** 2026-04-21
**Depth:** standard
**Files Reviewed:** 6
**Status:** issues_found

## Summary

6개 파일을 표준 깊이로 검토했다. 보안 측면은 양호하다 — 자격증명이 keyring에 올바르게 위임되어 있고, `.gitignore`에 `.env` 및 `run.log`가 포함되어 있다. 그러나 cp949 인코딩 하드코딩, 저장된 토큰 갱신 불가 문제, `CREDENTIAL_KEYS`와 `_KEY_MAP` 병렬 자료구조 간 동기화 위험이 Warning 수준으로 식별됐다.

---

## Warnings

### WR-01: cp949 로그 인코딩으로 인한 UnicodeEncodeError 위험

**File:** `main.py:31`
**Issue:** `FileHandler`의 `encoding="cp949"`는 cp949 코드페이지에 포함되지 않는 문자(일부 특수문자, 특정 한자 등)가 로그 메시지에 포함될 경우 `UnicodeEncodeError`를 일으켜 프로그램 전체가 종료된다. 또한 GitLab 프로젝트명, Jira 이슈 제목 등 외부 데이터를 로그에 쓰는 Phase 2-4에서 이 위험이 현실화될 수 있다.

**Fix:**
```python
# cp949 대신 UTF-8 사용. errors="replace"로 인코딩 불가 문자를 '?'로 대체해 크래시 방지
fh = logging.FileHandler(LOG_PATH, mode="a", encoding="utf-8", errors="replace")
```

---

### WR-02: 만료/폐기된 토큰 갱신 불가 — 업데이트 경로 없음

**File:** `src/credentials.py:46`
**Issue:** `if not value:` 조건은 keyring에 값이 없을 때만 재입력을 유도한다. 이미 저장된 토큰이 만료되거나 폐기된 경우, 사용자는 keyring에서 직접 삭제하지 않는 한 새 토큰을 입력할 방법이 없다. 실제 운영 상황(GitLab PAT 만료, Jira API 토큰 재발급)에서 자동화가 자격증명 오류로 침묵하며 실패할 수 있다.

**Fix:** `--reset-credentials` 플래그를 추가하거나, `ensure_credentials()`에 `force_reset: bool = False` 파라미터를 추가해 갱신 경로를 제공한다.

```python
def ensure_credentials(force_reset: bool = False) -> dict[str, str]:
    result: dict[str, str] = {}
    for service, username, display_name in CREDENTIAL_KEYS:
        value = None if force_reset else keyring.get_password(service, username)
        if not value:
            value = getpass(f"{display_name}을 입력하세요: ").strip()
            if not value:
                raise ValueError(f"{display_name} 값이 비어 있습니다.")
            keyring.set_password(service, username, value)
            print(f"  ✓ {display_name} 저장 완료 (Windows Credential Manager)")
        dict_key = _KEY_MAP[(service, username)]
        result[dict_key] = value
    return result
```

`main.py`에서 `--reset-credentials` 인수를 파싱해 `ensure_credentials(force_reset=args.reset_credentials)`로 전달한다.

---

### WR-03: CREDENTIAL_KEYS와 _KEY_MAP 병렬 자료구조 동기화 위험

**File:** `src/credentials.py:15-28`
**Issue:** `CREDENTIAL_KEYS`(라인 15)와 `_KEY_MAP`(라인 23)은 동일한 (service, username) 쌍을 각각 별도로 정의한다. 새 자격증명 항목을 추가할 때 두 곳 모두 수정해야 하며, 하나만 수정할 경우 라인 53에서 `KeyError`가 발생한다. 이 에러는 "KeyError: ('weekly-report-xxx', 'yyy')" 형태로 출력돼 원인 파악이 어렵다.

**Fix:** 단일 자료구조로 통합해 동기화 문제를 구조적으로 제거한다.

```python
# (service, username, display_name, dict_key) 4-튜플로 통합
CREDENTIAL_DEFS: list[tuple[str, str, str, str]] = [
    ("weekly-report-gitlab",  "pat",       "GitLab Personal Access Token",   "gitlab_pat"),
    ("weekly-report-jira",    "token",     "Jira API Token",                 "jira_token"),
    ("weekly-report-jira",    "email",     "Jira 계정 이메일",               "jira_email"),
    ("weekly-report-slack",   "bot-token", "Slack Bot Token (xoxb-...)",     "slack_bot_token"),
]

def ensure_credentials() -> dict[str, str]:
    result: dict[str, str] = {}
    for service, username, display_name, dict_key in CREDENTIAL_DEFS:
        value = keyring.get_password(service, username)
        if not value:
            value = getpass(f"{display_name}을 입력하세요: ").strip()
            if not value:
                raise ValueError(f"{display_name} 값이 비어 있습니다.")
            keyring.set_password(service, username, value)
            print(f"  ✓ {display_name} 저장 완료 (Windows Credential Manager)")
        result[dict_key] = value
    return result
```

---

## Info

### IN-01: credentials.py의 print()가 로그 파일에 기록되지 않음

**File:** `src/credentials.py:51`
**Issue:** `print(f"  ✓ {display_name} 저장 완료 ...")` 는 표준 출력에만 쓰이고 `run.log`에는 기록되지 않는다. `main.py`에서 logger가 이미 초기화된 후 `ensure_credentials()`가 호출되므로, logger를 주입하거나 모듈 레벨 logger를 사용하면 일관된 로그를 얻을 수 있다.

**Fix:**
```python
import logging
_logger = logging.getLogger("weekly_report")

# print() 대신:
_logger.info("  ✓ %s 저장 완료 (Windows Credential Manager)", display_name)
```

---

### IN-02: CLAUDE.md의 python-dotenv 의존성이 requirements.txt에 없음

**File:** `requirements.txt` (전체), `CLAUDE.md:24`
**Issue:** `CLAUDE.md`의 Stack 섹션에 `python-dotenv 1.2.2`가 명시되어 있지만 `requirements.txt`에는 없다. 현재 코드에서 `.env` 파일을 로드하는 코드가 없으므로 기능상 문제는 없으나, 문서가 실제 의존성과 다르면 향후 기여자에게 혼란을 준다.

**Fix:** `python-dotenv`를 실제로 사용하지 않는다면 `CLAUDE.md`의 Stack 섹션에서 해당 항목을 제거한다. 사용할 계획이라면 `requirements.txt`에 추가한다.

---

### IN-03: config.toml의 플레이스홀더 URL에 대한 시작 시 검증 없음

**File:** `config.toml:6,11`, `main.py:65-67`
**Issue:** `server_url` 값이 `"https://gitlab.yourcompany.com"` 또는 `"https://jira.yourcompany.com"`처럼 플레이스홀더인 상태로 Phase 2-3의 API 클라이언트가 초기화되면, SSL 오류나 DNS 실패 같은 불명확한 오류로 실패한다. 설정 파일은 git에 커밋되므로 실수로 플레이스홀더가 그대로 유지될 위험이 있다.

**Fix:** `main.py`의 설정 로드 직후 플레이스홀더 검증을 추가한다.

```python
PLACEHOLDER_HOSTS = {"gitlab.yourcompany.com", "jira.yourcompany.com"}

def validate_config(config: dict) -> None:
    from urllib.parse import urlparse
    for section, key in [("gitlab", "server_url"), ("jira", "server_url")]:
        url = config.get(section, {}).get(key, "")
        host = urlparse(url).hostname or ""
        if host in PLACEHOLDER_HOSTS or not host:
            raise ValueError(
                f"config.toml [{section}].server_url이 플레이스홀더입니다. "
                f"실제 URL로 교체 후 다시 실행하세요: {url!r}"
            )
```

---

_Reviewed: 2026-04-21_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
