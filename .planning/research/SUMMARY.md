# Project Research Summary

**Project:** Weekly Report Automation (주간보고 자동화)
**Domain:** Scheduled API aggregation + report formatting + Slack delivery (single-user, single-machine)
**Researched:** 2026-04-20
**Confidence:** HIGH

## Executive Summary

This is a personal automation script, not a service and not a platform. The canonical pattern for this domain is a triggered pipeline: an OS scheduler fires the script once per week, the script pulls data from APIs, formats it into a fixed template, and delivers it via Slack DM. Experts in this space consistently recommend keeping the architecture flat (no server, no queue, no database), using official API client libraries to eliminate boilerplate pagination and auth code, and using the OS scheduler (Windows Task Scheduler) rather than an embedded Python scheduler so the script can be stateless and exit cleanly.

The recommended approach is four dedicated modules (GitLab client, Jira client, formatter, Slack sender) orchestrated by a thin `main.py`. Configuration lives in `config.toml`; credentials live in Windows Credential Manager via `keyring`. The fixed Korean table format is a hard constraint from the company and must not be made configurable. The MVP delivers a working end-to-end pipeline (collect, format, send) before adding any enhancements like LLM summarization or commit deduplication.

The three most important risks are: (1) timezone handling -- every date boundary must be explicitly KST-aware and converted to UTC before being passed to any API, or the "this week" window will be silently wrong by 9 hours; (2) Windows Task Scheduler path resolution -- the scheduler does not inherit PATH or the virtual environment, so absolute paths to the venv Python interpreter are mandatory; and (3) Atlassian deprecation of the old Jira search pagination API, which means `nextPageToken`-based pagination must be used from day one rather than the `startAt`/`total` pattern. All three risks have clear, well-documented mitigations.

---

## Key Findings

### Recommended Stack

Four dependencies cover the full problem. No additional libraries are required. All version choices are the latest stable releases as of April 2026 and are mutually compatible on Python 3.12.

**Core technologies:**

| Library | Version | Purpose | Why |
|---------|---------|---------|-----|
| Python | 3.12.x | Runtime | Latest stable; 3.13 too new for library ecosystem |
| python-gitlab | 8.2.0 | GitLab commits + MR collection | De-facto standard; handles pagination, rate limiting, retry automatically |
| jira (pycontribs) | 3.10.5 | Jira issue collection | Cleaner docs and Jira-only focus vs broad atlassian-python-api; supports new enhanced_search_issues endpoint |
| slack-sdk | 3.41.0 | Slack DM delivery | Official Slack SDK; slackclient is deprecated, slack_bolt is overkill for fire-and-forget DM |
| python-dotenv | 1.2.2 | .env loading (fallback) | Simple; keeps secrets out of source code |

Scheduling is handled by **Windows Task Scheduler** (OS-native), not by APScheduler or the `schedule` library. Both embedded schedulers require a persistent Python process for a once-weekly job -- wrong architecture. Credentials are stored in **Windows Credential Manager** via the `keyring` library, not in plaintext `.env` files. Config (non-secret) lives in `config.toml` using Python stdlib `tomllib`.

See `.planning/research/STACK.md` for full rationale and rejected alternatives.

### Expected Features

**Must have (table stakes) -- MVP blockers:**
- GitLab commit fetch by author + date range (Mon-Sun KST)
- GitLab MR fetch: open + merged this week
- Jira issue fetch: assigned to user, active sprint, done/in-progress split
- Jira status classification: 완료 / 진행중 / 미착수 mapped from Jira workflow statuses
- Fixed Korean table format: 구분 | 업무내용 | 상태 | 완료일자 | 담당자
- Thursday 4 PM KST scheduled execution via Windows Task Scheduler
- Slack DM delivery to a specific user (conversations.open + chat.postMessage)
- Date range scoping: Mon 00:00 to Sun 23:59 KST, computed fresh on every run

**Should have (differentiators) -- second iteration:**
- Dry-run / preview mode (--dry-run flag): required from day one for testing without sending
- Next-week plan prefill from open Jira sprint issues
- Commit-to-issue deduplication by Jira key extracted from commit messages
- Issue-key anchored grouping: one report row per logical task, not per commit

**Defer to v2+:**
- LLM-based commit summarization (Korean): useful but adds external API dependency and cost; make optional/fallback if added
- Configurable Jira status mapping (YAML override)
- 이번 주 특이사항 rule-based anomaly detection (stale MRs, blocked issues)

**Explicitly do not build:**
- Multi-user / team mode, interactive Slack bot, web dashboard, email delivery, configurable report format, real-time webhooks

See `.planning/research/FEATURES.md` for full feature analysis and commit-to-report-row mapping approaches.

### Architecture Approach

The system is a **triggered pipeline** with no persistent state. Windows Task Scheduler fires `run_report.bat` -> `main.py` once per week. `main.py` is a thin orchestrator that calls five modules in sequence: GitLab client, Jira client, mapper, formatter, Slack sender. Each module is independently runnable and testable. Configuration is read from `config.toml` at startup; credentials are retrieved from Windows Credential Manager. The script appends a structured log entry to `run.log` on every run. No database, no web server, no queue.

**Major components:**

| Component | File | Responsibility |
|-----------|------|----------------|
| Launcher | run_report.bat | Sets working directory, invokes venv Python, captures stdout/stderr to log |
| Orchestrator | main.py | Calls modules in sequence; catches top-level errors; writes log |
| GitLab client | src/gitlab_client.py | Commits + MRs by date range; client-side author filter; pagination loop |
| Jira client | src/jira_client.py | This-week done/in-progress + next-week upcoming via explicit UTC JQL |
| Mapper | src/mapper.py | Regex rules from config.toml: project_path/branch to category |
| Formatter | src/formatter.py | Renders fixed Korean table; deduplication; status normalization |
| Slack sender | src/slack_sender.py | conversations.open to DM channel ID, then chat.postMessage |
| Credential setup | scripts/setup_credentials.py | One-time interactive credential store; never scheduled |

**Data flow:** COLLECT (GitLab + Jira) -> MAP (project/branch to category) -> FORMAT (Korean table) -> DELIVER (Slack DM) -> LOG.

See `.planning/research/ARCHITECTURE.md` for full component spec, config.toml schema, and directory structure.

### Critical Pitfalls

**Top 5 -- all have HIGH-confidence mitigations:**

1. **Timezone mismatch silently corrupts the week window** -- datetime.now() is naive local time; APIs interpret it as UTC, shifting the window 9 hours. Fix: use a single shared get_week_boundaries() utility (Python zoneinfo, ZoneInfo("Asia/Seoul")) that always returns UTC-aware datetimes. Apply to all API calls from day one.

2. **GitLab author filter misses multi-email commits** -- The ?author= API parameter matches only the primary email; commits made with secondary emails are silently dropped (GitLab issue #435108). Fix: store all known author emails in config; always filter client-side on commit.author_email in known_emails.

3. **Windows Task Scheduler fails silently with wrong Python path** -- Scheduler does not inherit PATH or the virtual environment; bare `python script.py` resolves to system Python or nothing. Fix: set Program/script to the full absolute venv path; use .bat launcher with explicit `cd /d <project_dir>`.

4. **Jira JQL relative functions (startOfWeek()) are timezone-dependent and non-deterministic** -- Evaluated using the Jira account timezone, not UTC; breaks across environments. Fix: never use relative JQL functions; always inject explicit ISO 8601 UTC timestamps computed by get_week_boundaries().

5. **Jira startAt/total pagination is being deprecated (Atlassian, August 2025)** -- Old pattern silently truncates beyond the first page once Atlassian disables the old endpoint. Fix: use nextPageToken-based loop from the start; treat any response where len(issues) == maxResults as a signal that more pages exist.

**Also address early:**
- Slack DM requires conversations.open before chat.postMessage -- passing user ID directly as channel returns channel_not_found
- GitLab PAT expires silently -- add startup check against /personal_access_tokens/self; warn if expiry is within 30 days
- GitLab MR merged_after param not available on older self-managed instances -- always client-side filter on merged_at

See `.planning/research/PITFALLS.md` for all 17 pitfalls with detection and prevention steps per phase.

---

## Implications for Roadmap

Based on combined research, 5 phases are recommended. Each phase produces a standalone testable artifact before the next begins.

### Phase 0: Project Skeleton + Credential Setup

**Rationale:** All subsequent phases require secrets to be retrievable; without this, no API call can be tested. `.gitignore` must be committed before any credential file is created. The `config.toml` schema must exist before the GitLab/Jira clients can be written against it.

**Delivers:** Repo structure, requirements.txt, config.toml schema, .gitignore, scripts/setup_credentials.py, keyring integration verified with a test retrieval, .env.example.

**Avoids:** Credentials committed to git (Pitfall 16), missing venv isolation.

**Research flag:** Standard patterns -- no additional research needed.

---

### Phase 1: GitLab Data Collection

**Rationale:** GitLab is the most complex data source due to author-email edge cases, MR date filter limitations, pagination duplicates, and PAT expiry. Stabilizing this before building on top of it prevents cascading rework. The KST timezone utility built here is used by every subsequent phase.

**Delivers:** src/gitlab_client.py returning typed lists of commits and MRs for the current week; PAT expiry startup check; client-side author email filter; pagination loop with deduplication by id; get_week_boundaries() KST-to-UTC shared utility; standalone runnable for manual testing.

**Avoids:** Author email mismatch (Pitfall 1), GitLab MR date filter gap (Pitfall 5), pagination duplicates (Pitfall 15), PAT expiry silent failure (Pitfall 13), timezone mismatch (Pitfall 2).

**Research flag:** Standard patterns for python-gitlab. Validate `merged_after` param availability against the actual GitLab instance version before choosing between server-side and client-side MR date filtering.

---

### Phase 2: Jira Data Collection

**Rationale:** Jira is independent of GitLab; builds on the KST utility from Phase 1. The deprecated pagination API is a known breaking change -- implementing the correct nextPageToken pattern now costs the same effort as startAt and avoids future breakage.

**Delivers:** src/jira_client.py -- this-week done/in-progress issues + next-week upcoming; explicit UTC JQL timestamps; nextPageToken-based pagination loop; standalone runnable for manual testing.

**Avoids:** JQL relative functions (Pitfall 3), Jira pagination deprecation (Pitfall 4), updated vs actual work limitation (Pitfall 14 -- document in output).

**Research flag:** Standard patterns. Validate nextPageToken support against the actual Jira Cloud instance with a test call; confirm account timezone is set to KST in the Jira user profile.

---

### Phase 3: Mapper + Formatter + Slack Delivery

**Rationale:** Mapper and formatter are pure Python and can be built and unit-tested with fixture data before any live API calls are needed. Slack sender is the final integration point; testing with a dummy message first isolates any scope or channel resolution issues before the full pipeline runs.

**Delivers:** src/mapper.py (regex rules from config.toml), src/formatter.py (Korean table rendering, deduplication, status normalization, 4000-char guard), src/slack_sender.py (conversations.open + chat.postMessage + response validation).

**Features addressed:** Fixed Korean table format, Jira status classification (완료/진행중/미착수), commit-to-MR deduplication (separate sections), Slack message length guard.

**Avoids:** Slack DM conversations.open requirement (Pitfall 12), Slack message truncation (Pitfall 11), duplicate commit+MR rows (Pitfall 9).

**Research flag:** Standard patterns -- no additional research needed.

---

### Phase 4: Orchestration, Scheduling, and Dry-Run

**Rationale:** Wire all modules in main.py and validate end-to-end before configuring Task Scheduler. The .bat launcher and Task Scheduler setup are the highest-friction operational step; doing this last means the pipeline is already verified correct and failures can be isolated to the scheduling layer.

**Delivers:** main.py (thin orchestrator, structured logging to run.log), run_report.bat (launcher with absolute paths), Task Scheduler task configured for Thursday 16:00 KST with run-missed-task enabled, --dry-run flag (prints report to stdout, does not send), --send-now flag (manual trigger outside of schedule).

**Avoids:** Task Scheduler silent failures due to wrong paths (Pitfall 6), missed execution on sleep (Pitfall 7), relative path failures (anti-pattern from ARCHITECTURE.md).

**Research flag:** Standard patterns for Windows Task Scheduler. The run-missed-task + wake timer reliability on Windows 11 is MEDIUM confidence -- test manually after setup and document the limitation.

---

### Phase 5: Enhancements (Post-MVP)

**Rationale:** Only after the base pipeline is running reliably end-to-end for at least two consecutive Thursdays.

**Candidates in priority order:**
1. Next-week plan prefill from open Jira sprint issues (low effort, high value -- Jira fetch infrastructure already exists)
2. Issue-key anchored grouping -- one row per Jira issue, not per commit (medium effort, high quality improvement)
3. LLM-based Korean commit summarization (optional/fallback -- must not block delivery if API is unavailable)
4. 이번 주 특이사항 rule-based anomaly detection (stale MRs, blocked issues)

**Research flag:** LLM integration (candidate 3) needs a dedicated research phase when the time comes -- API choice (Claude vs OpenAI vs local), prompt design for Korean output, cost estimation, and fallback behavior.

---

### Phase Ordering Rationale

- Phase 0 before Phase 1/2: credentials must be retrievable and config schema must exist before any API client is written
- Phase 1 before Phase 3: GitLab data shapes (commit/MR field names) must be known before the formatter deduplication and status normalization logic is written
- Phase 2 before Phase 3: Jira status values from the actual instance must be known before the status normalization map is hardened
- Phase 3 before Phase 4: all modules must be individually verified before wiring in the orchestrator
- Phase 5 after two confirmed successful runs: enhancements that introduce external dependencies must not block the MVP

---

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | All library versions verified on PyPI; auth patterns confirmed against official docs |
| Features | HIGH | Domain is well-understood; format is fixed by company constraint; no ambiguity |
| Architecture | HIGH | Windows Task Scheduler + modular pipeline is a standard, well-documented pattern for this use case |
| Pitfalls | HIGH | Most pitfalls verified against official docs or confirmed bug reports; two items MEDIUM (Task Scheduler wake timer reliability on Windows 11; Jira pagination deprecation exact timeline) |

**Overall confidence: HIGH**

### Gaps to Address

- **GitLab instance version:** merged_after API parameter requires GitLab 18.6+. Confirm the actual self-managed instance version before Phase 1 to decide between server-side and client-side MR date filtering.
- **Jira Cloud pagination status:** The nextPageToken endpoint replaced the old API in August 2025. Confirm with a test call against the actual Jira Cloud instance at the start of Phase 2.
- **Jira account timezone:** Must be set to KST in the Jira user profile. Confirm before JQL testing or results will be inconsistent.
- **Slack bot token scopes:** Confirm the bot token has chat:write, im:write, and im:read before Phase 3. Missing scopes produce cryptic missing_scope errors.
- **Atlassian API token expiry:** Research confirmed 1-year expiry for Jira Cloud (March 2025 policy). Self-managed Jira may differ -- verify at setup time.

---

## Sources

### Primary (HIGH confidence)
- https://pypi.org/project/python-gitlab/ -- version 8.2.0 confirmed
- https://pypi.org/project/jira/ -- version 3.10.5 confirmed
- https://pypi.org/project/slack-sdk/ -- version 3.41.0 confirmed
- https://github.com/theskumar/python-dotenv/releases -- version 1.2.2 confirmed
- https://docs.gitlab.com/api/rest/authentication/ -- PAT auth pattern
- https://docs.gitlab.com/api/commits/ -- since/until, author filter
- https://docs.gitlab.com/api/merge_requests/ -- date filters, merged_after
- https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/ -- 1-year expiry policy
- https://docs.slack.dev/authentication/tokens/ -- bot token vs user token
- https://api.slack.com/methods/conversations.open -- DM channel resolution
- https://docs.slack.dev/reference/methods/chat.postMessage/ -- limits
- https://johal.in/python-keyring-backends-secretservice-windows-credential-manager-support-2025/ -- credential storage
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/schtasks-create -- Task Scheduler setup
- https://github.com/python-gitlab/python-gitlab/issues/2979 -- pagination duplicate objects (confirmed bug)
- https://gitlab.com/gitlab-org/gitlab/-/issues/435108 -- author email multi-email bug (confirmed open)
- https://jira.atlassian.com/browse/JRACLOUD-74279 -- JQL timezone limitation (confirmed)

### Secondary (MEDIUM confidence)
- https://docs.adaptavist.com/sr4jc/latest/release-notes/breaking-changes/atlassian-rest-api-search-endpoints-deprecation -- August 2025 deprecation timeline
- https://leapcell.io/blog/scheduling-tasks-in-python-apscheduler-versus-schedule -- scheduling approach comparison
- https://learn.microsoft.com/en-us/answers/questions/4072772/scheduled-daily-task-start-missed-every-day -- wake timer reliability on Windows 11
- https://kestra.io/blueprints/ai-summarize-weekly-git-commits -- LLM summarization pattern
- https://dev.to/stormsidali2001/building-an-ai-powered-git-commit-report-generator-dev-log-1-3a2g -- commit grouping approaches

---

*Research completed: 2026-04-20*
*Ready for roadmap: yes*
