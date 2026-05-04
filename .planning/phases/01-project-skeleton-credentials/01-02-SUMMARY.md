---
phase: 01-project-skeleton-credentials
plan: "02"
subsystem: infra
tags: [python, keyring, credentials, windows-credential-manager, logging, argparse]

# Dependency graph
requires:
  - "01-01: src/__init__.py package, config.toml schema, requirements.txt with keyring==25.6.0"
provides:
  - "src/credentials.py: ensure_credentials() returning {gitlab_pat, jira_token, jira_email, slack_bot_token}"
  - "src/credentials.py: get_credential(service, username) for individual lookups"
  - "src/credentials.py: CREDENTIAL_KEYS constant with 4 (service, username, display_name) tuples"
  - "main.py: orchestrator entry point with logging (run.log append), config.toml load, credential load, --dry-run flag"
affects:
  - 02-gitlab-client
  - 03-jira-client
  - 04-mapper-formatter
  - 05-slack-orchestrator

# Tech tracking
tech-stack:
  added:
    - "keyring (Windows Credential Manager integration — retrieve/store API tokens)"
    - "getpass (secure terminal input without echo)"
    - "tomllib (Python 3.11+ stdlib — config.toml parsing)"
    - "pathlib.Path (absolute path resolution via Path(__file__).parent)"
    - "logging (FileHandler append + StreamHandler stdout)"
    - "argparse (--dry-run flag parsing)"
  patterns:
    - "ensure_credentials() pattern: check keyring -> getpass prompt if missing -> set_password -> return dict"
    - "BASE_DIR = Path(__file__).parent for absolute path resolution (Anti-Pattern 3 prevention)"
    - "FileHandler(LOG_PATH, mode='a', encoding='utf-8') for append-mode run.log (D-08)"
    - "setup_logging() initializes both file and console handlers before any other work"

key-files:
  created:
    - "src/credentials.py"
    - "main.py"
  modified: []

key-decisions:
  - "ensure_credentials() returns flat dict (not tuple list) for ergonomic access by downstream callers"
  - "ValueError on empty input enforces non-empty token constraint without retry loop (T-02-04 mitigation)"
  - "creds variable never passed to logger — credentials not logged (T-02-01 mitigation)"
  - "getpass() used for all token input — no echo in terminal (T-02-05 mitigation)"

# Metrics
duration: 2min
completed: "2026-04-21"
---

# Phase 01 Plan 02: Credentials Setup Summary

**Keyring-backed credential helper (src/credentials.py) and main.py orchestrator skeleton with append-mode run.log logging, config.toml load, and --dry-run flag**

## Performance

- **Duration:** 2 min
- **Started:** 2026-04-21T00:44:48Z
- **Completed:** 2026-04-21T00:46:53Z
- **Tasks:** 2 completed (Task 3 is checkpoint:human-verify)
- **Files created:** 2

## Accomplishments

- `src/credentials.py` implements `ensure_credentials()` for first-run token prompting via getpass and keyring storage; `get_credential()` for individual downstream lookups
- `main.py` skeleton wires logging initialization, config.toml parsing, credential loading, and --dry-run support; placeholder TODOs mark Phase 2-4 extension points
- All API tokens stored exclusively in Windows Credential Manager — no tokens in files, logs, or environment variables

## Task Commits

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | src/credentials.py — keyring 저장/조회 헬퍼 구현 | e04437c | src/credentials.py |
| 2 | main.py — 오케스트레이터 뼈대, 로깅, 자격증명 로드 | da8f59b | main.py |

## Files Created/Modified

- `src/credentials.py` — Keyring credential helper; 4-token ensure flow + individual get_credential lookup
- `main.py` — Orchestrator entry point; run.log append logging, config.toml load, credential load, --dry-run argparse

## API Reference for Downstream Phases

### ensure_credentials() signature

```python
from src.credentials import ensure_credentials

creds = ensure_credentials()
# Returns dict[str, str]:
# {
#     "gitlab_pat":       str,   # GitLab Personal Access Token
#     "jira_token":       str,   # Jira API Token
#     "jira_email":       str,   # Jira account email (Basic Auth)
#     "slack_bot_token":  str,   # Slack Bot Token (xoxb-...)
# }
# Raises ValueError if user enters empty string at prompt
```

### Keyring service naming (for individual lookups in Phase 2-4)

```python
from src.credentials import get_credential

# GitLab Personal Access Token
get_credential("weekly-report-gitlab", "pat")

# Jira API Token
get_credential("weekly-report-jira", "token")

# Jira account email (for Basic Auth)
get_credential("weekly-report-jira", "email")

# Slack Bot Token
get_credential("weekly-report-slack", "bot-token")
```

### main.py path pattern (for Phase 2-5 file additions)

```python
# All new file paths should follow this pattern:
BASE_DIR = Path(__file__).parent   # project root (absolute)
CONFIG_PATH = BASE_DIR / "config.toml"
LOG_PATH    = BASE_DIR / "run.log"
# Add new paths as: BASE_DIR / "some_output.txt"
```

### main.py logging configuration

```python
# Logger name: "weekly_report"
logger = logging.getLogger("weekly_report")
# Format: "%(asctime)s [%(levelname)s] %(message)s"
# Handlers:
#   FileHandler(run.log, mode="a", encoding="utf-8")  — append (D-08)
#   StreamHandler(sys.stdout)                          — console echo
```

## Decisions Made

- **ValueError on empty input**: Enforces non-empty token constraint without retry loop; caller sees immediate failure on blank input (T-02-04 mitigation per threat register)
- **Flat dict return from ensure_credentials()**: `{"gitlab_pat": ..., "jira_token": ..., "jira_email": ..., "slack_bot_token": ...}` is ergonomic for downstream callers — no tuple indexing
- **creds never logged**: `logger.info("자격증명 준비 완료")` logs completion only; `creds` dict value never format-stringed into log messages (T-02-01 mitigation)
- **getpass() for all token input**: Terminal echo suppressed; `xoxb-...` prompt label is descriptive text only, not an actual token (T-02-05 mitigation)

## Deviations from Plan

### Auto-fixed Issues

None — plan executed exactly as written.

## Checkpoint Required

**Type:** checkpoint:human-verify  
**Gate:** blocking

This plan ends with a human verification checkpoint that must be completed before Phase 1 can be marked complete.

### What was built

`src/credentials.py` and `main.py` implement the credential prompt-and-store flow. First run prompts for 4 tokens via getpass; subsequent runs load from Windows Credential Manager silently.

### How to verify

1. Create virtual environment and install dependencies:
   ```
   cd C:\Users\hi\git\weekly-report
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. Run `python main.py --help` — verify `--dry-run` option is listed

3. Run `python main.py --dry-run`:
   - Should show "자격증명 확인 중..." in console
   - For each of 4 tokens not in keyring, should prompt (e.g., "GitLab Personal Access Token을 입력하세요: ")
   - Enter dummy values like "test-token-123"
   - Should print "✓ ... 저장 완료 (Windows Credential Manager)" for each
   - `run.log` should be created with execution records

4. Run `python main.py --dry-run` again:
   - Should NOT prompt for tokens — loads from keyring
   - Should print "자격증명 준비 완료" and complete

5. Verify `run.log` contents: `type run.log` (or `cat run.log`)

6. Optionally verify Windows Credential Manager:
   - Control Panel → Credential Manager → Windows Credentials
   - Look for "weekly-report-gitlab", "weekly-report-jira", "weekly-report-slack" entries

### Resume signal
Reply "approved" or describe issues found.

## Known Stubs

None. `main.py` contains intentional TODO comments for Phase 2-4 implementation, but the plan's goal (credential prompt/store/load flow + run.log append) is fully implemented and not stubbed.

## Threat Surface

| Flag | File | Description |
|------|------|-------------|
| (none) | — | No new network endpoints introduced. Trust boundaries match plan's threat register (T-02-01 through T-02-05). |

T-02-01 (credentials in run.log) mitigated: `creds` dict value never passed to any logger call.
T-02-04 (empty input DoS) mitigated: ValueError raised immediately on blank getpass input.
T-02-05 (token echo) mitigated: getpass() suppresses terminal echo for all token prompts.

## Self-Check

- [x] `src/credentials.py` exists: confirmed
- [x] `main.py` exists: confirmed
- [x] credentials.py syntax OK: `python3 -c "import ast; ast.parse(...)"` passes
- [x] main.py syntax OK: `python3 -c "import ast; ast.parse(...)"` passes
- [x] ensure_credentials() defined: grep confirms
- [x] get_credential() defined: grep confirms
- [x] CREDENTIAL_KEYS defined: grep confirms
- [x] weekly-report-{gitlab,jira,slack} service names: grep confirms all 3
- [x] keyring.set_password in credentials.py: grep confirms
- [x] keyring.get_password in credentials.py: grep confirms
- [x] Path(__file__).parent in main.py: grep confirms
- [x] mode="a" (append) in main.py: grep confirms
- [x] ensure_credentials() called in main.py: grep confirms
- [x] --dry-run flag in main.py: grep confirms
- [x] logging.FileHandler in main.py: grep confirms
- [x] __name__ == "__main__" in main.py: grep confirms
- [x] python3 main.py --help exits 0: confirmed
- [x] No hardcoded tokens: "xoxb-..." in display_name label is descriptive text only
- [x] Task 1 commit e04437c exists: confirmed
- [x] Task 2 commit da8f59b exists: confirmed

## Self-Check: PASSED

---
*Phase: 01-project-skeleton-credentials*
*Completed: 2026-04-21*
