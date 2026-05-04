# Technology Stack

**Project:** Weekly Report Automation (주간보고 자동화)
**Researched:** 2026-04-20
**Platform:** Windows 11

---

## Recommended Stack

### Core Language

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| Python | 3.12.x | Runtime | Latest stable, required by all libraries below (min 3.10). 3.12 has noticeable speed gains over 3.10/3.11 and is widely supported. Avoid 3.13 — too new, libraries lag. |

### API Client Libraries

| Library | Version | Purpose | Why |
|---------|---------|---------|-----|
| `python-gitlab` | 8.2.0 | GitLab commits + MR collection | The de-facto standard GitLab API wrapper. Maintained by the community with active releases monthly (8.2.0 released March 28, 2026). Handles pagination, rate limiting, and retry logic automatically — writing this by hand with `requests` adds 200+ lines of boilerplate for nothing. |
| `jira` (pycontribs) | 3.10.5 | Jira issue collection | Better documentation and more community examples than `atlassian-python-api`. Pure Jira focus is the right fit when not integrating with Confluence/Bitbucket. Released July 28, 2025. Production stable. Supports Jira Cloud's new `enhanced_search_issues` endpoint. |
| `slack-sdk` | 3.41.0 | Send Slack DM | Official Slack SDK. `slackclient` (the old package) is deprecated. `slack-sdk` is the current official library from Slack, released March 12, 2026. `slack_bolt` is NOT needed — that's for interactive apps. Plain `WebClient` from `slack-sdk` is sufficient for fire-and-forget DM sending. |

### Configuration & Secrets

| Library | Version | Purpose | Why |
|---------|---------|---------|-----|
| `python-dotenv` | 1.2.2 | Load `.env` file into environment | Standard for single-machine automation scripts. Released March 1, 2026. Keeps secrets out of source code. Simple — no config server needed for a single-user script. |

### Scheduling

| Approach | Tool | Why |
|----------|------|-----|
| **Windows Task Scheduler** | OS built-in (`schtasks`) | Best choice for this use case. See rationale below. |

---

## Detailed Rationale

### Why `jira` (pycontribs) over `atlassian-python-api`

`atlassian-python-api` 4.0.7 is a broad Atlassian umbrella library (Jira + Confluence + Bitbucket + StatusPage). For a script that only needs Jira, the `jira` library (pycontribs) is sharper:
- Documentation is cleaner and has more real-world examples
- Smaller dependency surface
- `atlassian-python-api`'s last release (4.0.7, August 2025) is 8 months older than `jira` (3.10.5, July 2025) — comparable activity
- Both handle Jira Cloud's pagination API changes; `jira` has a dedicated `enhanced_search_issues` method

Do NOT use raw `requests` for Jira. You would need to implement pagination, auth headers, error handling, and JQL URL encoding by hand. The `jira` library eliminates all of this.

### Why Windows Task Scheduler over APScheduler / `schedule` library

Three scheduling options exist for Windows:

| Option | Fit | Verdict |
|--------|-----|---------|
| **Windows Task Scheduler** | OS-native, survives reboots/crashes, zero Python process to keep alive, exact weekly trigger support, GUI + `schtasks` CLI | **BEST for this project** |
| APScheduler | Embeds scheduler in Python process — requires the process to always be running | Overkill and fragile for a once-weekly trigger |
| `schedule` library | Simple interval-based, no cron syntax, dies if process restarts | Wrong tool — requires a persistent process with no upside |

The script runs once per week. Windows Task Scheduler is the correct architecture: the OS wakes the script at 4 PM Thursday KST, the script runs and exits. No long-lived daemon needed.

**KST handling:** Set Windows system clock timezone to `Asia/Seoul (UTC+9)`. Task Scheduler uses local time, so scheduling at `16:00` with system in KST is correct by definition. No additional timezone library needed.

**Setup command:**
```bat
schtasks /Create /SC WEEKLY /D THU /ST 16:00 /TN "WeeklyReport" /TR "\"C:\path\to\.venv\Scripts\python.exe\" \"C:\path\to\weekly-report\main.py\"" /F
```

### Auth: Personal Access Tokens, Not OAuth

All three APIs support PAT/API token auth. For a single-user automation script, OAuth is wrong:

| Auth Type | Fit for This Project |
|-----------|---------------------|
| **Personal Access Token (GitLab)** | Correct. PAT scoped to `read_api` is sufficient to read commits and MRs. No token exchange flow needed. |
| **Atlassian API Token (Jira Cloud)** | Correct. Generated from `id.atlassian.com`, used as password in basic auth. Note: Atlassian now sets 1-year expiry on API tokens (policy change effective March 2025). Set a calendar reminder to rotate annually. |
| **Slack Bot Token (`xoxb-`)** | Correct. Bot tokens are stable, not user-tied. Requires `chat:write` scope. For DMs, use `conversations.open` to get the DM channel ID for the bot, then `chat.postMessage`. Do NOT use user tokens (`xoxp-`): they expire and are tied to user OAuth sessions. |
| OAuth 2.0 (3LO) | Wrong for this use case. Requires browser redirect flow, refresh token management, and a web server callback. Built for multi-user apps, not personal scripts. |

---

## Complete Dependency File

```
# requirements.txt
python-gitlab==8.2.0
jira==3.10.5
slack-sdk==3.41.0
python-dotenv==1.2.2
```

No additional dependencies required. All four libraries carry their own transitive dependencies (`requests`, `urllib3`, `certifi`).

---

## Alternatives Explicitly Rejected

| Category | Rejected | Reason |
|----------|----------|--------|
| GitLab client | Raw `requests` | 200+ lines of manual pagination/retry/auth boilerplate for no benefit |
| Jira client | `atlassian-python-api` | Broad umbrella library; `jira` is more focused for Jira-only use cases |
| Jira client | Raw `requests` | Same as above: JQL pagination alone adds significant complexity |
| Slack client | `slack_bolt` | Framework for interactive Slack apps (slash commands, events). Unnecessary for fire-and-forget DM sending. |
| Slack client | `slackclient` | Deprecated. Do not use. |
| Scheduling | APScheduler | Requires persistent Python process for a once-weekly job — wrong architecture |
| Scheduling | `schedule` lib | No cron syntax, no persistence, requires always-on process |
| Scheduling | GitHub Actions / cloud cron | Adds external dependency and credential exposure for a local personal script |
| Secrets | `pydantic-settings` | Correct for production services; overkill for a single `.env` file in a personal automation script |
| Auth | OAuth 2.0 (any API) | Browser redirect flow, web server callback, refresh token rotation — wrong pattern for unattended script |

---

## Project Layout (Recommended)

```
weekly-report/
├── main.py               # entrypoint, orchestrates all steps
├── collectors/
│   ├── gitlab_collector.py   # python-gitlab calls
│   ├── jira_collector.py     # jira lib calls
├── formatters/
│   └── report_formatter.py   # Korean table assembly
├── senders/
│   └── slack_sender.py       # slack-sdk DM send
├── .env                  # secrets (gitignored)
├── .env.example          # template committed to repo
├── requirements.txt
└── .planning/
```

---

## Installation

```bash
# Create virtual environment
python -m venv .venv

# Activate (Windows)
.venv\Scripts\activate

# Install dependencies
pip install python-gitlab==8.2.0 jira==3.10.5 slack-sdk==3.41.0 python-dotenv==1.2.2
```

---

## Confidence Assessment

| Area | Confidence | Basis |
|------|------------|-------|
| `python-gitlab` version | HIGH | PyPI page confirmed 8.2.0, March 28, 2026 |
| `jira` version | HIGH | PyPI page confirmed 3.10.5, July 28, 2025 |
| `slack-sdk` version | HIGH | PyPI page confirmed 3.41.0, March 12, 2026 |
| `python-dotenv` version | HIGH | PyPI search results confirmed 1.2.2, March 1, 2026 |
| Scheduling recommendation | HIGH | Windows Task Scheduler is OS-native, well-documented for this exact pattern |
| PAT auth pattern | HIGH | Confirmed against official GitLab docs, Atlassian docs, and Slack docs |
| Jira token expiry policy | MEDIUM | Atlassian policy confirmed (March 2025 change), but enterprise Jira self-hosted may differ |

---

## Sources

- [python-gitlab PyPI](https://pypi.org/project/python-gitlab/)
- [python-gitlab GitHub releases](https://github.com/python-gitlab/python-gitlab/releases)
- [jira PyPI](https://pypi.org/project/jira/)
- [atlassian-python-api PyPI](https://pypi.org/project/atlassian-python-api/)
- [slack-sdk PyPI](https://pypi.org/project/slack-sdk/)
- [python-dotenv GitHub releases](https://github.com/theskumar/python-dotenv/releases)
- [GitLab REST API authentication docs](https://docs.gitlab.com/api/rest/authentication/)
- [Atlassian API tokens management](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/)
- [Slack token types docs](https://docs.slack.dev/authentication/tokens/)
- [Windows schtasks create reference](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/schtasks-create)
- [APScheduler PyPI](https://pypi.org/project/APScheduler/)
