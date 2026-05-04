---
phase: 01-project-skeleton-credentials
plan: "01"
subsystem: infra
tags: [python, toml, keyring, gitignore, requirements, config]

# Dependency graph
requires: []
provides:
  - ".gitignore with run.log, .env, .venv/, __pycache__ exclusions"
  - "requirements.txt with 4 pinned dependencies (python-gitlab==8.2.0, jira==3.10.5, slack-sdk==3.41.0, keyring==25.6.0)"
  - "config.toml with complete schema: [gitlab], [jira], [slack], [category_map], [jira_status_map]"
  - "src/__init__.py enabling src package imports"
affects:
  - 01-02-credentials
  - 02-gitlab-client
  - 03-jira-client
  - 04-mapper-formatter
  - 05-slack-orchestrator

# Tech tracking
tech-stack:
  added:
    - "python-gitlab==8.2.0 (GitLab API client)"
    - "jira==3.10.5 (Jira Server API client)"
    - "slack-sdk==3.41.0 (Slack Bot messaging)"
    - "keyring==25.6.0 (Windows Credential Manager integration)"
  patterns:
    - "TOML config as single source of truth for all modules (tomllib stdlib, no extra dependency)"
    - "Korean TOML keys must be quoted strings (not bare keys) for tomllib compliance"
    - "category_map.rules as ordered array — first-match wins, catch-all last"
    - "keyring service naming: service='weekly-report-{service}', username='{key-type}'"

key-files:
  created:
    - ".gitignore"
    - "requirements.txt"
    - "config.toml"
    - "src/__init__.py"
  modified: []

key-decisions:
  - "keyring==25.6.0 replaces python-dotenv — credentials go to Windows Credential Manager, not .env files (per CONTEXT.md D-03)"
  - "Korean keys in [jira_status_map] must be quoted in TOML (TOML bare keys are ASCII-only)"
  - "config.toml commits to git (no secrets); all API tokens stored exclusively in keyring"
  - "author_emails is a list type to support secondary email addresses (CLAUDE.md critical rule)"

patterns-established:
  - "config.toml read pattern: tomllib.load(open('config.toml','rb')) — used by all downstream src/ modules"
  - "category_map.rules iteration: for rule in cfg['category_map']['rules']: re.search(rule['pattern'], target, re.IGNORECASE)"
  - "jira_status_map lookup: cfg['jira_status_map']['진행중'] and cfg['jira_status_map']['완료']"
  - "keyring retrieval: keyring.get_password('weekly-report-gitlab', 'pat') etc."

requirements-completed: [CONF-02, CONF-03]

# Metrics
duration: 2min
completed: "2026-04-21"
---

# Phase 01 Plan 01: Project Skeleton Summary

**Python project scaffold with tomllib-parseable config.toml (5-rule category_map + jira_status_map), pinned requirements for python-gitlab/jira/slack-sdk/keyring, and gitignore protecting credentials and logs**

## Performance

- **Duration:** 2 min
- **Started:** 2026-04-21T00:40:21Z
- **Completed:** 2026-04-21T00:42:09Z
- **Tasks:** 2 completed
- **Files modified:** 4 created

## Accomplishments

- `.gitignore` established with all critical exclusions: `run.log`, `.env`, `*.env`, `.venv/`, `__pycache__/`, `*.py[cod]`
- `requirements.txt` pins 4 dependencies replacing python-dotenv with keyring (per D-03 decision)
- `config.toml` complete runtime schema: [gitlab] with author_emails list, [jira] with assignee/project_keys, [slack] user_id, [category_map] with 5 ordered regex rules, [jira_status_map] with Korean quoted keys
- `src/__init__.py` package marker enabling `import src` and all future sub-module imports

## Task Commits

Each task was committed atomically:

1. **Task 1: .gitignore와 requirements.txt 생성** - `e8eca6a` (chore)
2. **Task 2: config.toml 스키마 생성 및 src/__init__.py 패키지 초기화** - `0582e34` (feat)

## Files Created/Modified

- `.gitignore` - Python/venv/secrets/log exclusion rules; prevents credential and log git tracking
- `requirements.txt` - Pinned 4 dependencies for reproducible install via `pip install -r requirements.txt`
- `config.toml` - Complete runtime config schema (no secrets); shared by all Phase 2-5 modules via tomllib
- `src/__init__.py` - Package marker; enables `from src.gitlab_client import ...` imports

## Config.toml Key Structure (for downstream phases)

```
cfg = tomllib.load(open('config.toml', 'rb'))

cfg['gitlab']['server_url']          # GitLab instance URL
cfg['gitlab']['author_emails']       # list[str] — all author emails to filter by

cfg['jira']['server_url']            # Jira instance URL
cfg['jira']['assignee_name']         # "김은혜"
cfg['jira']['project_keys']          # list[str] — Jira project keys to query

cfg['slack']['self_user_id']         # Slack user ID for DM target

cfg['category_map']['rules']         # list[dict] — ordered regex rules
  # Each rule: {'pattern': str, 'category': str}
  # Apply: re.search(rule['pattern'], f"{project_path}/{branch}", re.IGNORECASE)

cfg['jira_status_map']['진행중']      # list[str] — Jira status names mapping to "진행중"
cfg['jira_status_map']['완료']        # list[str] — Jira status names mapping to "완료"
```

## Keyring Service Naming Convention (for 01-02 Plan)

```python
# GitLab Personal Access Token
keyring.get_password("weekly-report-gitlab", "pat")

# Jira API Token
keyring.get_password("weekly-report-jira", "token")

# Jira account email (for Basic Auth)
keyring.get_password("weekly-report-jira", "email")

# Slack Bot Token
keyring.get_password("weekly-report-slack", "bot-token")
```

## Decisions Made

- **keyring over python-dotenv**: CONTEXT.md D-03 mandates Windows Credential Manager for tokens; `.env` files risk accidental git commit (Pitfall 16)
- **Korean TOML keys quoted**: `"진행중"` and `"완료"` must be quoted strings because TOML bare keys accept only ASCII letters, digits, underscores, and dashes
- **author_emails as list**: CLAUDE.md critical rule — filter by list of known emails to catch secondary-email commits
- **config.toml committed to git**: Contains only non-secret config (URLs, project keys, mapping rules); all tokens remain in keyring

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed Korean bare keys in TOML jira_status_map**
- **Found during:** Task 2 (config.toml creation)
- **Issue:** TOML bare keys must be ASCII; `진행중 = [...]` and `완료 = [...]` caused `TOMLDecodeError: Invalid statement` at line 37
- **Fix:** Wrapped Korean keys in double quotes: `"진행중" = [...]` and `"완료" = [...]`
- **Files modified:** `config.toml`
- **Verification:** `python3 -c "import tomllib; tomllib.load(open('config.toml','rb'))"` passes without error
- **Committed in:** `0582e34` (Task 2 commit)

---

**Total deviations:** 1 auto-fixed (Rule 1 - Bug)
**Impact on plan:** Essential fix for TOML spec compliance. No scope creep. Downstream phases using `cfg['jira_status_map']['진행중']` work correctly.

## Issues Encountered

- TOML parser (tomllib) rejected Korean bare keys — fixed immediately per Rule 1. TOML spec: bare keys are restricted to `A-Za-z0-9_-` only.

## Threat Surface

No new network endpoints, auth paths, or trust boundary crossings introduced. config.toml verified to contain no API tokens (`grep "xox\|glpat\|eyJ" config.toml` returns 0 matches). T-01-01 and T-01-02 mitigations confirmed.

## Next Phase Readiness

- **01-02 (Credentials setup)**: Ready. keyring service naming convention documented above. `src/` package importable. config.toml parseable.
- **Phase 2+ modules**: All can `import tomllib; cfg = tomllib.load(open('config.toml','rb'))` and access category_map / jira_status_map immediately.
- **Blocker**: config.toml placeholder values (server URLs, Slack user ID) must be replaced by user before any API calls succeed. Documented in 01-02 Plan's credential setup flow.

## Self-Check

- [x] `.gitignore` exists: confirmed
- [x] `requirements.txt` exists: confirmed
- [x] `config.toml` exists and parses: confirmed (ALL CONFIG CHECKS PASSED)
- [x] `src/__init__.py` exists: confirmed
- [x] `import src` works: confirmed
- [x] Task 1 commit e8eca6a exists: confirmed
- [x] Task 2 commit 0582e34 exists: confirmed

## Self-Check: PASSED

---
*Phase: 01-project-skeleton-credentials*
*Completed: 2026-04-21*
