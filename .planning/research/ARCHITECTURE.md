# Architecture Patterns

**Domain:** Scheduled API aggregation + report formatting + Slack delivery
**Researched:** 2026-04-20
**Confidence:** HIGH (Windows scheduling, credential storage, Slack SDK); MEDIUM (GitLab/Jira query patterns)

---

## Recommended Architecture

Single-user, single-machine, weekly batch job. No server, no queue, no database.
The system is a **triggered pipeline**: schedule fires -> data collected in parallel -> mapped and formatted -> delivered.

```
[Windows Task Scheduler]
        |
        v
  run_report.bat          <-- launcher script (sets working dir, calls python)
        |
        v
  main.py                 <-- orchestrator: calls each module in order
   |    |    |
   v    v    v
gitlab  jira  (config)
  |     |
  +--+--+
     |
     v
  mapper.py               <-- repo/branch -> category (StoneFM / 날씨정보 / 관리자 / 2.0)
     |
     v
  formatter.py            <-- builds Korean weekly report table (fixed schema)
     |
     v
  slack_sender.py         <-- posts DM to self via Slack Bot Token
     |
     v
  run.log                 <-- appended on every run (success + errors)
```

---

## Component Boundaries

| Component | File | Responsibility | Input | Output |
|-----------|------|----------------|-------|--------|
| Launcher | `run_report.bat` | Set cwd, invoke python with correct interpreter | (none) | exits 0/1 |
| Orchestrator | `main.py` | Call modules in sequence, catch top-level errors, write log | (none) | exits 0/1 |
| GitLab client | `src/gitlab_client.py` | Fetch commits + MRs for Mon-Thu of current week | config, credentials | list of dicts |
| Jira client | `src/jira_client.py` | Fetch this-week done/in-progress + next-week upcoming | config, credentials | list of dicts |
| Mapper | `src/mapper.py` | Apply repo/branch -> category rules from config | raw items | categorized items |
| Formatter | `src/formatter.py` | Render Korean report table (fixed columns) | categorized items | string |
| Slack sender | `src/slack_sender.py` | Open DM channel, post message | formatted string, credentials | (none) |
| Config | `config.toml` | Repo mapping rules, Slack user ID, Jira project keys | (none) | loaded dict |
| Credentials | Windows Credential Manager | API tokens (GitLab PAT, Jira token, Slack bot token) | (none) | retrieved at runtime |

---

## Data Flow

```
Step 1: COLLECT (parallel-friendly, but single-threaded is fine for weekly batch)
  gitlab_client  ->  raw_commits[]     (since=Monday 00:00 KST, until=Thursday 23:59 KST)
  gitlab_client  ->  raw_mrs[]         (merged_after=Monday, merged_before=Thursday)
  jira_client    ->  this_week[]       (JQL: assignee=currentUser() AND updated >= -7d AND status in (Done, "In Progress"))
  jira_client    ->  next_week[]       (JQL: assignee=currentUser() AND status in ("업무등록","개발중") ORDER BY priority)

Step 2: MAP
  for each item in raw_commits + raw_mrs:
    category = mapper.resolve(item.project_path, item.branch)
    # Falls back to "기타" if no rule matches

Step 3: FORMAT
  formatter.build_table(this_week_items, next_week_items)
  -> Korean markdown/text table with columns: 구분 | 업무내용 | 상태 | 완료일자 | 담당자

Step 4: DELIVER
  slack_sender.send_dm(user_id=SELF_USER_ID, text=formatted_report)

Step 5: LOG
  append to run.log: timestamp, item counts, success/error
```

---

## Scheduling: Windows Task Scheduler (Recommended)

**Decision:** Windows Task Scheduler over APScheduler or the `schedule` library.

**Rationale:**
- Single user, single machine. The script does not need to run continuously.
- Task Scheduler survives reboots and requires no persistent Python process.
- APScheduler and `schedule` both require the process to stay alive — unnecessary complexity for a once-a-week job.
- Task Scheduler has a "Run task as soon as possible after a scheduled start is missed" option, which covers the case where the machine is off at 4 PM Thursday.

**Setup pattern:**

```
Program:    C:\Users\hi\AppData\Local\Programs\Python\Python312\python.exe
Arguments:  C:\Users\hi\git\weekly-report\main.py
Start in:   C:\Users\hi\git\weekly-report
Trigger:    Weekly, Thursday, 16:00
Settings:   [x] Run task as soon as possible after a scheduled start is missed
            [x] If the task fails, restart every: 5 minutes, up to 2 attempts
```

**Launcher batch file** (`run_report.bat`) is required to ensure the working directory and interpreter path are always correct, regardless of which user context Task Scheduler runs under. The .bat file also captures stdout/stderr to a log file.

```batch
@echo off
cd /d C:\Users\hi\git\weekly-report
C:\Users\hi\AppData\Local\Programs\Python\Python312\python.exe main.py >> run.log 2>&1
```

---

## Credential Storage: Windows Credential Manager via `keyring`

**Decision:** `keyring` library backed by Windows Credential Manager.

**Rationale:**
- Credentials never appear in source files or environment variables visible to other processes.
- Windows Credential Manager is the native OS keystore — no extra daemon or encryption setup.
- `keyring` abstracts this with a two-line API: `keyring.set_password(service, username, secret)` and `keyring.get_password(service, username)`.
- Retrieval latency is ~0.7 ms on modern hardware (HIGH confidence — confirmed benchmark source).
- `.env` files are a common alternative but expose secrets to any process that reads the file, and risk accidental git commits.

**Service naming convention:**

```
service="weekly-report-gitlab",   username="pat"       -> GitLab Personal Access Token
service="weekly-report-jira",     username="token"     -> Jira API Token
service="weekly-report-jira",     username="email"     -> Jira account email (for Basic Auth)
service="weekly-report-slack",    username="bot-token" -> Slack Bot Token
```

**One-time setup script** (`scripts/setup_credentials.py`): prompts for each secret via `getpass` and stores via `keyring.set_password()`. Run once per machine. Never run as part of the scheduled job.

---

## Repo-to-Category Mapping: `config.toml`

**Decision:** TOML config file with explicit mapping rules. Read-only at runtime.

**Rationale:**
- TOML is Python's native config format (stdlib `tomllib` since Python 3.11, no dependency).
- Human-editable without touching Python code.
- Mapping rules belong in config, not in code.

**Schema:**

```toml
[slack]
self_user_id = "U0XXXXXXX"    # Slack user ID for DM target

[jira]
project_keys = ["STONE", "WX", "ADM"]   # projects to query
server_url = "https://yourcompany.atlassian.net"

[gitlab]
server_url = "https://gitlab.yourcompany.com"
# Only commits/MRs where author email matches this are included
author_email = "mark117@hecto.co.kr"

[category_mapping]
# Rules evaluated in order. First match wins.
# Pattern matches against "<project_path>/<branch_name>"
rules = [
  { pattern = "stonefm",  category = "StoneFM" },
  { pattern = "weather",  category = "날씨정보(한줄날씨)" },
  { pattern = "admin",    category = "관리자" },
  { pattern = "2\\.0",    category = "2.0" },
  { pattern = ".*",       category = "기타" },   # catch-all
]
```

**`mapper.py` logic:**

```python
import re, tomllib

def resolve(project_path: str, branch: str, rules: list[dict]) -> str:
    target = f"{project_path}/{branch}".lower()
    for rule in rules:
        if re.search(rule["pattern"], target, re.IGNORECASE):
            return rule["category"]
    return "기타"
```

This keeps all category decisions in the config file, with no hardcoding in Python.

---

## Report Format (Fixed Schema)

The formatter must produce output matching the company template exactly. Column order is fixed.

**This-week table:**

```
| 구분 | 업무내용 | 상태 | 완료일자 | 담당자 |
|------|--------|------|---------|------|
| StoneFM | ... | 완료 | 2026-04-17 | 김은혜 |
```

**Next-week table:**

```
| 구분 | 업무내용 | 상태 | 완료일자 | 담당자 |
|------|--------|------|---------|------|
| 날씨정보 | ... | 업무등록 | — | 김은혜 |
```

**`formatter.py` responsibilities:**
- Deduplicate: multiple commits touching the same Jira issue -> one row
- Sort: by category (fixed order: StoneFM > 날씨정보 > 관리자 > 2.0 > 기타)
- Status normalization: GitLab MR "merged" -> "완료", commit-only -> "완료", Jira "In Progress" -> "진행중"
- Completion date: MR merge date or last commit date for this-week rows; "—" for next-week rows
-담당자: always hardcoded "김은혜"

---

## Directory Structure

```
weekly-report/
├── main.py                    # orchestrator
├── run_report.bat             # Task Scheduler launcher
├── config.toml                # repo mapping + project config (committed)
├── run.log                    # appended each run (gitignored)
├── requirements.txt
├── src/
│   ├── __init__.py
│   ├── gitlab_client.py
│   ├── jira_client.py
│   ├── mapper.py
│   ├── formatter.py
│   └── slack_sender.py
└── scripts/
    └── setup_credentials.py  # one-time credential setup (NOT scheduled)
```

`.gitignore` must include: `run.log`, `.env`, `*.pyc`, `__pycache__/`

---

## Anti-Patterns to Avoid

### Anti-Pattern 1: Hardcoding credentials in `config.toml` or any committed file
**Why bad:** Tokens in git history are a permanent secret leak even after removal.
**Instead:** `keyring` for all secrets. `config.toml` holds only non-secret config.

### Anti-Pattern 2: Using `schedule` or `APScheduler` inside `main.py`
**Why bad:** Requires the Python process to stay alive 24/7 to fire once a week. Process will die on reboot or crash and silently miss the Thursday run.
**Instead:** Windows Task Scheduler handles the trigger externally. `main.py` is stateless — it runs, does work, exits.

### Anti-Pattern 3: Relative paths in the scheduled script
**Why bad:** Task Scheduler's working directory defaults to `C:\Windows\system32` unless explicitly set. Relative file references (`./config.toml`, `./run.log`) will silently fail.
**Instead:** All file references use absolute paths derived from `Path(__file__).parent`, or the .bat file sets `cd /d <project_dir>` before invoking python.

### Anti-Pattern 4: Single monolithic script
**Why bad:** API client logic mixed with formatting logic makes it impossible to test or change one without touching the other. Adding a new data source (e.g., a second GitLab server) requires editing the whole file.
**Instead:** Module per concern. `main.py` is thin — it imports and calls. Each `src/` module is independently testable.

### Anti-Pattern 5: Fetching all commits and filtering client-side
**Why bad:** Large repos generate hundreds of commits; fetching all pages is slow and wastes API quota.
**Instead:** Use `since`/`until` parameters on the GitLab commits API (ISO 8601 format). Compute Monday 00:00:00 KST and Thursday 23:59:59 KST in `main.py` and pass to the client.

---

## Build Order (Suggested Phase Sequence)

Build in dependency order so each phase is independently runnable and testable before the next:

1. **Credential + config skeleton** — `setup_credentials.py`, `config.toml` schema, `keyring` integration. Validates that secrets are retrievable before any real API calls.
2. **GitLab client** — commits + MRs query by date range. Can be tested standalone with `python -m src.gitlab_client` printing raw results.
3. **Jira client** — this-week + next-week issue query via JQL. Same standalone test pattern.
4. **Mapper** — pattern matching on project_path/branch. Pure Python, fully unit-testable without API.
5. **Formatter** — table rendering. Pure Python, testable with hardcoded fixture data.
6. **Slack sender** — DM delivery. Test by sending to self with a dummy message first.
7. **Orchestrator + Task Scheduler** — wire everything in `main.py`, write .bat, configure Task Scheduler, verify end-to-end.

Each phase produces a working, verifiable artifact. No phase requires a later phase to be complete before it can be validated.

---

## Scalability Considerations

This is a single-user local automation. Scale is not a concern. The only relevant operational questions are:

| Concern | Approach |
|---------|----------|
| API rate limits | GitLab and Jira default rate limits are generous for a once-a-week, single-user query. No throttling needed. |
| Machine off at 4 PM Thursday | Task Scheduler "run missed task" option fires on next boot. Report still arrives Thursday evening in most cases. |
| Token expiry | Tokens stored in Credential Manager must be manually rotated. `setup_credentials.py` makes this a one-command operation. |
| Report content review | By design: DM is a draft. User reviews and pastes manually. No auto-submit. |

---

## Sources

- [python-gitlab commits API (since/until filters)](https://python-gitlab.readthedocs.io/en/stable/gl_objects/commits.html) — HIGH confidence
- [python-gitlab merge requests API](https://python-gitlab.readthedocs.io/en/stable/gl_objects/merge_requests.html) — HIGH confidence
- [Jira Python library (jira)](https://jira.readthedocs.io/) — HIGH confidence
- [Slack Python SDK — chat.postMessage / conversations.open](https://docs.slack.dev/tools/python-slack-sdk/web/) — HIGH confidence
- [keyring on Windows Credential Manager](https://johal.in/python-keyring-backends-secretservice-windows-credential-manager-support-2025/) — HIGH confidence
- [Windows Task Scheduler scheduling Python scripts](https://www.getgalaxy.io/learn/glossary/scheduling-python-scripts-with-windows-task-scheduler) — HIGH confidence
- [APScheduler vs schedule vs Task Scheduler comparison](https://leapcell.io/blog/scheduling-tasks-in-python-apscheduler-versus-schedule) — MEDIUM confidence
- [TOML in Python (stdlib tomllib)](https://realpython.com/python-toml/) — HIGH confidence
- [Task Scheduler "run missed task" setting](https://df.tips/t/topic/1463) — MEDIUM confidence
