# Domain Pitfalls

**Domain:** Weekly report automation — GitLab + Jira + Slack API integration, Windows Task Scheduler
**Researched:** 2026-04-20
**Confidence:** HIGH (all major pitfalls verified against official docs or confirmed issues)

---

## Critical Pitfalls

These cause silent data loss, wrong report content, or complete execution failure.

---

### Pitfall 1: GitLab Commit Author Matching Fails for Multi-Email Users

**What goes wrong:** The GitLab Commits API `author` parameter matches against the commit's embedded author name/email string. If a user has committed using different email addresses over time (e.g., personal vs. work email, or changed their GitLab primary email), the filter returns only commits matching the *current* primary email. Commits made with any secondary verified email are silently omitted.

**Why it happens:** Git embeds author name and email at commit time from the local `.gitconfig`. The GitLab API filter (`?author=`) does a string match against that embedded value, not against the full set of verified emails on the user's account. This is a confirmed open bug (GitLab issue #435108, December 2023).

**Consequences:** Commits appear missing from the weekly report even though they are clearly visible in the GitLab UI under that user's activity.

**Prevention:**
- Collect *all* email addresses the user has ever committed with (check `git log --format='%ae' | sort -u` across repos).
- Do *not* rely solely on the `author` API filter. Fetch all commits with `per_page=100` and filter client-side by checking `commit.author_email in known_emails`.
- Store the user's known email list in config (e.g., `GITLAB_AUTHOR_EMAILS = ["work@co.kr", "personal@gmail.com"]`).

**Detection:** Run a manual `git log --author="your.email"` vs the API result for the same time window. Any gap reveals the problem.

**Phase:** Address in Phase 1 (GitLab data collection).

---

### Pitfall 2: Timezone Mismatch Makes "This Week" Wrong

**What goes wrong:** All three APIs (GitLab, Jira, Slack) deal with UTC internally. The report is triggered at 4 PM KST (07:00 UTC). If the week boundary is computed in local wall-clock time without explicit timezone awareness, the Monday 00:00 cutoff shifts by 9 hours — meaning the report either includes ~9 hours of the *previous* week or excludes ~9 hours of the *current* week.

**Why it happens:** Python's `datetime.datetime.now()` returns naive local time. If that naive value is passed directly as a string to an API `since`/`after` parameter, the API interprets it as UTC. A naive Monday 00:00:00 KST is actually Sunday 15:00:00 UTC — meaning you accidentally look 9 hours into the previous week.

**Consequences:** The report includes items from Sunday afternoon of the previous week, or misses items from Monday morning of the current week. The error is exactly 9 hours (KST = UTC+9) and reproducible every week.

**Prevention:**
```python
from zoneinfo import ZoneInfo
from datetime import datetime, timedelta

KST = ZoneInfo("Asia/Seoul")

def get_week_boundaries() -> tuple[datetime, datetime]:
    """Return Monday 00:00 KST and Sunday 23:59:59 KST for the current week,
    as UTC-aware datetime objects suitable for API calls."""
    now_kst = datetime.now(tz=KST)
    monday_kst = now_kst - timedelta(days=now_kst.weekday())
    week_start = monday_kst.replace(hour=0, minute=0, second=0, microsecond=0)
    week_end = week_start + timedelta(days=7) - timedelta(seconds=1)
    # Convert to UTC for API calls
    return week_start.astimezone(ZoneInfo("UTC")), week_end.astimezone(ZoneInfo("UTC"))
```
- Always pass ISO 8601 strings with explicit `Z` or `+00:00` suffix to API parameters.
- Log the computed UTC window on every run so it can be verified.

**Detection:** On Monday morning, check whether the report includes items from Sunday. If it does, the boundary is wrong.

**Phase:** Address in Phase 1 (shared utilities / time helpers), used by all subsequent phases.

---

### Pitfall 3: Jira JQL Date Functions Use Account Timezone, Not UTC

**What goes wrong:** Jira's JQL relative functions `startOfWeek()`, `startOfDay()` etc. use the *account's configured timezone*, not UTC. If your Jira user profile timezone is set to KST but the API request is unauthenticated, it falls back to server time (often UTC). Mixing authenticated and unauthenticated calls, or changing the account timezone, produces inconsistent results.

**Why it happens:** Jira Cloud has no native UTC enforcement for JQL dates. The `startOfWeek()` function is evaluated server-side using the authenticated user's profile timezone. This is a longstanding limitation documented in Jira issue JRACLOUD-74279.

**Consequences:** `startOfWeek()` in JQL returns a different date depending on whether the account timezone is set, making results non-deterministic across environments.

**Prevention:**
- Never use `startOfWeek()`, `startOfDay()`, or other relative JQL functions. Always pass explicit UTC timestamps as ISO 8601 strings:
  ```
  assignee = currentUser() AND updated >= "2025-04-14T00:00:00+09:00" AND updated <= "2025-04-20T23:59:59+09:00"
  ```
- Verify the account timezone in Jira profile settings matches KST before any JQL testing.
- Compute all date boundaries in Python using the timezone-aware helper (see Pitfall 2) and inject them as string literals into the JQL template.

**Detection:** Compare the JQL result of `updated >= startOfWeek()` vs the explicit UTC string version for the same Monday. Any discrepancy confirms the issue.

**Phase:** Address in Phase 2 (Jira data collection).

---

### Pitfall 4: Jira API Pagination — Old `startAt`/`total` Pattern is Being Deprecated

**What goes wrong:** The classic Jira search pagination (`startAt`, `maxResults`, `total` fields) is being replaced by `nextPageToken`-based pagination in Jira Cloud. Code written against the old pattern will silently stop fetching beyond the first page once Atlassian disables the old endpoint (announced for August 2025).

**Why it happens:** Atlassian is deprecating the `/rest/api/2/search` endpoint and replacing it with a new paginated version. The old `total` field (which told you how many results exist) is gone in the new API. Hard-coding `maxResults=50` or `maxResults=100` without a loop will silently truncate results.

**Consequences:** If you have more than 100 Jira issues in the week matching your filter, only the first page is returned. The report is silently incomplete.

**Prevention:**
- Use a pagination loop that follows `nextPageToken` if present, or falls back to `startAt` incrementing if using the older API version.
- Set `maxResults=100` (the hard cap) on every request.
- Treat any response where `len(issues) == maxResults` as a signal that there may be more pages.
- Write a test that verifies paginated fetching works with a mock returning exactly 100 items.

**Detection:** Add a log line: `Fetched {len(issues)} issues (page {page})`. If it only logs once and the count equals your limit, pagination may not be working.

**Phase:** Address in Phase 2 (Jira data collection).

---

### Pitfall 5: GitLab MR Date Filter Has No `merged_after` Until Recently

**What goes wrong:** For a weekly report, you want MRs that were *merged* this week — not created or last updated this week. The GitLab MR API historically only supported `created_after`/`updated_after` as filter parameters. Using `updated_after` picks up MRs touched (commented on, rebased) during the week even if they were created months ago and are still open.

**Why it happens:** `merged_after` was introduced much later (noted as added in GitLab 18.6 in current docs). Older GitLab instances (self-managed) will not support it. Even with `updated_after`, an MR can be "updated" without being merged (review comments trigger an update).

**Consequences:** The MR section of the report contains open/in-progress MRs and excludes MRs that were merged but not otherwise updated during the window. Using `created_after` similarly misses MRs created earlier but merged this week.

**Prevention:**
- Use `state=merged` filter combined with `updated_after` as a broad pre-filter, then client-side filter the response objects by `merged_at >= week_start AND merged_at <= week_end`.
- If the GitLab instance supports `merged_after` (check version), prefer that parameter.
- Always filter client-side on `item.merged_at` as the authoritative truth, regardless of which server-side filter is used for efficiency.

**Detection:** Spot-check the report output against the GitLab UI's "Merged" MR list filtered to the same week. Any discrepancy reveals the filter error.

**Phase:** Address in Phase 1 (GitLab data collection).

---

### Pitfall 6: Windows Task Scheduler Silently Fails When Python/venv Path is Wrong

**What goes wrong:** A task that runs perfectly from the terminal fails silently when run by Task Scheduler. The task shows "Last Run Result: 0x1" (generic error) with no output, no logs, and no error message.

**Why it happens:** Task Scheduler runs in a non-interactive session. It does not inherit the user's `PATH`, activated virtual environment, or `PYTHONPATH`. A bare `python script.py` resolves to the system Python (if it exists at all) rather than the venv Python. The working directory defaults to `C:\Windows\System32` unless explicitly set.

**Consequences:** The script never runs. The Task Scheduler history shows "task completed" with exit code 0x1 and no further information unless logging is explicitly added.

**Prevention:**
- In the Task Scheduler action, set "Program/script" to the *full absolute path* of the venv Python: `C:\Users\hi\git\weekly-report\.venv\Scripts\python.exe`
- Set "Add arguments" to the *full absolute path* of the script: `C:\Users\hi\git\weekly-report\main.py`
- Set "Start in" to the project root: `C:\Users\hi\git\weekly-report`
- Alternatively, use a `.bat` launcher that activates the venv and then calls the script. The `.bat` file is more debuggable.
- Add file-based logging (`logging` to a `.log` file) from the very first line of `main.py` so failures are captured even before any imports.

**Detection:** After creating the task, manually trigger it from Task Scheduler and check the Last Run Result. Then open the task's History tab and look for the return code. A non-zero code means the script did not start cleanly.

**Phase:** Address in Phase 4 (scheduling / deployment).

---

### Pitfall 7: Task Scheduler Missed Execution — Computer Was Asleep at 4 PM

**What goes wrong:** The task is scheduled for 16:00 KST (07:00 UTC) every Friday. If the laptop lid is closed (sleep) at that time, the task is missed. By default, Task Scheduler does NOT run the missed task when the computer wakes up later.

**Why it happens:** Task Scheduler's "Run task as soon as possible after a scheduled start is missed" option must be explicitly enabled. Even then, wake timers ("Allow wake timers" in Power Options) must be enabled in Windows for the OS to wake the machine. On Windows 11, wake timer support has known reliability issues.

**Consequences:** No report is sent that week. The user does not know the report was missed unless they check manually.

**Prevention:**
- Enable "Run task as soon as possible after a scheduled start is missed" in the task's Settings tab.
- Set a "Stop the task if it runs longer than" limit of 30 minutes to prevent zombie processes.
- Consider scheduling the task for 16:00 with a catch-up window: if the script detects it is running more than 2 hours late (e.g., `datetime.now(KST).hour >= 18`), it logs a warning and sends the report anyway with a note that it ran late.
- Document that the user must keep the computer powered on (not sleeping) around 4 PM KST on Fridays.
- Alternative: use a `schedule` Python library with the script running as a persistent background process, which gives more control over missed-run handling.

**Detection:** Check Task Scheduler history weekly. A "Task was not started" or "The task missed its trigger" entry confirms the problem.

**Phase:** Address in Phase 4 (scheduling / deployment).

---

## Moderate Pitfalls

These cause degraded output quality or operational friction but do not cause complete failure.

---

### Pitfall 8: GitLab API Pagination — `per_page=100` Max, Offset Limit at 50,000

**What goes wrong:** The default `per_page` for GitLab API endpoints is 20. Fetching commit history for a busy repo with default settings returns only the 20 most recent commits, silently truncating the week's data.

**Why it happens:** Developers test against small repos and never hit pagination. In production with active repos, a week may have dozens of commits across multiple projects.

**Prevention:**
- Always set `per_page=100` (the maximum) on all list endpoints.
- Implement a pagination loop that checks the `X-Next-Page` response header; continue fetching until it is empty.
- For the commits endpoint specifically, the `since` and `until` parameters reduce the result set, making exhaustive pagination less likely to be needed — but still implement the loop defensively.

**Detection:** Add a log line: `Fetched {n} commits for project {id}`. If `n == 100` exactly on any call, the loop is probably needed.

**Phase:** Address in Phase 1 (GitLab data collection).

---

### Pitfall 9: Duplicate Entries — Same Work Appears as Both Commit and MR

**What goes wrong:** A feature branch produces 5 commits that are all visible individually, plus 1 merged MR that contains all of them. The report naively lists all 5 commits AND the MR, making it look like 6 separate work items when it is really 1 feature.

**Why it happens:** Commits and MRs are separate API entities. There is no automatic deduplication in the report template.

**Prevention:**
- Design the report template to present MRs and commits as separate sections with clear headers ("Merged MRs this week" / "Notable commits outside MRs"). This is clearer than trying to deduplicate.
- Optionally: when fetching commits, filter out commits that are part of a merged MR's SHA list (`mr.commits()` API call). This requires one extra API call per MR but prevents double-counting.
- At minimum, document in the report format that commits within merged MRs are expected to appear in both sections.

**Detection:** Manually compare the report for a week where you merged a feature branch. Count whether the branch commits appear in both sections.

**Phase:** Address in Phase 3 (report formatting).

---

### Pitfall 10: GitLab `authored_date` vs `committed_date` — Commits Can Have Wrong Timestamps

**What goes wrong:** If a developer amends a commit, rebases, or cherry-picks, the `committed_date` is set to the time of the rebase while `authored_date` remains the original time. Filtering by `since`/`until` on the commits API uses `committed_date` by default. A commit authored on Monday but rebased on Sunday may be included or excluded incorrectly.

**Why it happens:** Git tracks author date and committer date separately. GitLab's API `since`/`until` filters apply to committed date, not authored date.

**Consequences:** Rebased commits may appear in the wrong week's report. This is a minor issue for most workflows but can confuse if rebasing is common.

**Prevention:**
- Accept this as expected Git behavior. Document it in the report as a known limitation.
- For the use case of "what did I work on this week," authored_date is arguably more correct (it reflects when the work was done). Consider client-side filtering by `authored_date` after fetching with a slightly wider `since`/`until` window.

**Detection:** Check if any commit's `authored_date` and `committed_date` differ by more than 1 hour. If so, note it.

**Phase:** Address in Phase 1 (GitLab data collection, date filtering logic).

---

### Pitfall 11: Slack Message Exceeds 4,000-Character Block Limit

**What goes wrong:** A busy week with many commits, MRs, and Jira issues produces a report text that exceeds Slack's 4,000-character recommended limit per text block, causing message truncation or a `msg_blocks_too_long` error.

**Why it happens:** Slack recommends keeping text fields under 4,000 characters and will truncate messages at 40,000 characters total. Block Kit blocks each have their own limits.

**Prevention:**
- Set a hard cap per section (e.g., max 10 items per section; remainder shown as count: "...and 3 more").
- For very active weeks, split the report into summary (Slack DM) + detailed attachment (uploaded as a file snippet via `files.upload`).
- Test with a large synthetic dataset to trigger the truncation condition in development.

**Detection:** Check Slack response for `ok: false` with `error: msg_blocks_too_long`. Add response validation after every `chat.postMessage` call.

**Phase:** Address in Phase 3 (Slack formatting).

---

### Pitfall 12: Slack `chat.postMessage` to DM Requires `conversations.open` First

**What goes wrong:** Passing a user ID (e.g., `U123ABC`) as the `channel` parameter to `chat.postMessage` does NOT always open a DM. It only works if a DM channel already exists. In a new Slack workspace or with a bot that has never messaged the user, this returns `channel_not_found`.

**Why it happens:** The Slack API distinguishes between user IDs (`U...`) and DM channel IDs (`D...`). A DM channel is a separate entity that must be opened first.

**Prevention:**
- Always call `conversations.open(users=[user_id])` first to get the DM channel ID, then use that `D...` channel ID for `chat.postMessage`.
- Cache the DM channel ID in config after the first successful open.
- Required scopes: `chat:write`, `im:write` (to open DMs), `im:read`.

**Detection:** If `postMessage` returns `channel_not_found`, it means a DM channel ID was not resolved first.

**Phase:** Address in Phase 3 (Slack integration).

---

### Pitfall 13: GitLab Personal Access Token Expires Silently Mid-Operation

**What goes wrong:** GitLab mandates expiry dates on all personal access tokens created in GitLab 16.0+. A token created for the automation expires at midnight UTC on the expiry date. If the report runs after that moment, all API calls return 401 and the script fails with no report sent.

**Why it happens:** GitLab sends an email 7 days before expiry (and in GitLab 17.6+, also 30 and 60 days before). If the notification email is missed or ignored, the token expires without replacement.

**Consequences:** The script fails with 401 errors. No report is sent, and no alerting is in place.

**Prevention:**
- Set the token expiry to the maximum allowed (1 year).
- Add a startup check: call `GET /api/v4/personal_access_tokens/self` and inspect the `expires_at` field. If expiry is within 30 days, log a warning and optionally include it in the Slack report.
- Store the token expiry date in a config file and check it on each run.

**Detection:** HTTP 401 response from any GitLab API call. The error message will state "401 Unauthorized".

**Phase:** Address in Phase 1 (credential management / startup validation).

---

### Pitfall 14: Jira Issue Count — `updated` Date vs Actual Work Done This Week

**What goes wrong:** A JQL query `assignee = currentUser() AND updated >= <week_start>` returns issues that were *touched* this week (commented on, linked, transitioned by someone else), not necessarily issues where the assignee actually did work. Conversely, issues the assignee worked on but did not update (e.g., they logged a comment but left the ticket to a teammate to close) may appear or not appear unexpectedly.

**Why it happens:** Jira's `updated` field reflects the last modification by any user, not necessarily the assignee. There is no `worked_on_by` or `assignee_updated_at` JQL field.

**Consequences:** The report includes noise (tickets others updated while you were assigned) and may miss tickets you worked on but did not touch in Jira.

**Prevention:**
- Use `assignee = currentUser() AND updated >= <week_start> AND status changed DURING (<week_start>, <week_end>)` to catch tickets with status transitions.
- Alternatively, use `assignee = currentUser() AND updated >= <week_start>` as a pragmatic approximation and accept some noise.
- Document this limitation clearly in the report output.

**Detection:** Review the Jira section and spot tickets where you did no work but appear listed, or tickets where you did significant work but are missing.

**Phase:** Address in Phase 2 (Jira data collection, JQL design).

---

## Minor Pitfalls

These are small annoyances or edge cases unlikely to cause major issues but worth handling.

---

### Pitfall 15: `python-gitlab` Library Pagination Returns Duplicate Objects

**What goes wrong:** When using `python-gitlab`'s `list(get_all=True, iterator=True)` and a new object (e.g., project) is created while pagination is in progress, the same object can appear twice in the results because offset-based pagination shifts pages as new items are inserted.

**Why it happens:** Offset pagination is not stable under concurrent writes. Confirmed as python-gitlab issue #2979 (September 2024).

**Prevention:**
- After collecting all items, deduplicate by `id` before processing.
- Use keyset pagination (`pagination="keyset"`) where the endpoint supports it, as keyset pagination is stable under concurrent writes.

**Phase:** Address in Phase 1 (GitLab data collection utility layer).

---

### Pitfall 16: `.env` File Credentials Committed to Git

**What goes wrong:** API tokens, Jira credentials, and Slack bot tokens are stored in a `.env` file and accidentally committed to a git repository.

**Why it happens:** Developers add `.env` files for convenience and forget to add them to `.gitignore` before the first commit.

**Prevention:**
- Add `.env` to `.gitignore` in the very first commit, before any credentials are written to the file.
- Provide a `.env.example` file with placeholder values to document required variables.
- For a single-user personal tool on Windows, Windows Credential Manager or environment variables set in the user profile are safer alternatives to a plaintext `.env` file.

**Detection:** Run `git log --all -- .env` to check if `.env` has ever been committed. If it has, rotate all credentials immediately.

**Phase:** Address in Phase 0 (project setup).

---

### Pitfall 17: GitLab `author` Filter is Case-Sensitive and Accent-Sensitive

**What goes wrong:** If the user's commit author name contains non-ASCII characters or accents, the `?author=Name` API filter may return no results even though commits exist. This is a documented, partially unresolved issue in GitLab.

**Why it happens:** GitLab's author search does string matching that does not normalize Unicode characters. Email-based filtering works better but also has edge cases in newer versions.

**Prevention:**
- Use email-based filtering (`?author=email@domain.com`) rather than name-based.
- Then apply client-side filtering as described in Pitfall 1.

**Phase:** Address in Phase 1 (GitLab data collection).

---

## Phase-Specific Warnings Summary

| Phase Topic | Likely Pitfall | Mitigation |
|-------------|---------------|------------|
| Phase 0: Project setup | Credentials in git | Add `.gitignore` before first commit |
| Phase 1: GitLab integration | Author email multi-match | Client-side filter on all known emails |
| Phase 1: GitLab integration | authored_date vs committed_date | Client-side re-filter if needed |
| Phase 1: GitLab integration | MR date field (merged_at) | Server-filter + client-side confirm on `merged_at` |
| Phase 1: GitLab integration | PAT expiry | Startup check against `/personal_access_tokens/self` |
| Phase 1: GitLab integration | python-gitlab pagination duplicates | Deduplicate by `id` after collection |
| Phase 2: Jira integration | JQL timezone via `startOfWeek()` | Always use explicit UTC timestamps |
| Phase 2: Jira integration | Pagination deprecation | Use `nextPageToken` pattern, avoid relying on `total` |
| Phase 2: Jira integration | `updated` vs actual work | Document limitation; consider status-change filter |
| Phase 3: Report formatting | Duplicate commit+MR entries | Separate sections or explicit SHA deduplication |
| Phase 3: Report formatting | Slack 4,000 char block limit | Cap items per section; overflow to file upload |
| Phase 3: Slack integration | DM needs `conversations.open` first | Resolve user ID to DM channel ID before posting |
| Phase 4: Scheduling | Task Scheduler venv path | Use full absolute venv Python path in task action |
| Phase 4: Scheduling | Missed execution (sleep) | Enable "run as soon as possible"; add late-run detection |
| All phases | Timezone (KST vs UTC) | Single shared `get_week_boundaries()` utility returning UTC-aware datetimes |

---

## Sources

- GitLab Commits API — author filtering: https://docs.gitlab.com/api/commits/
- GitLab MR API — date filters: https://docs.gitlab.com/api/merge_requests/
- GitLab rate limits (GitLab.com): https://docs.gitlab.com/user/gitlab_com/
- GitLab issue #435108 — author email multi-email bug: https://gitlab.com/gitlab-org/gitlab/-/issues/435108
- GitLab PAT expiry policy: https://docs.gitlab.com/user/profile/personal_access_tokens/
- python-gitlab issue #2979 — duplicate pagination objects: https://github.com/python-gitlab/python-gitlab/issues/2979
- Jira timezone in JQL (JRACLOUD-74279): https://jira.atlassian.com/browse/JRACLOUD-74279
- Jira REST API pagination deprecation (Adaptavist): https://docs.adaptavist.com/sr4jc/latest/release-notes/breaking-changes/atlassian-rest-api-search-endpoints-deprecation
- Jira `maxResults` hard limit: https://support.atlassian.com/jira/kb/how-to-use-the-maxresults-api-parameter-for-jira-issue-search-rest-api/
- Slack rate limits: https://docs.slack.dev/apis/web-api/rate-limits/
- Slack `chat.postMessage` limits: https://docs.slack.dev/reference/methods/chat.postMessage/
- Slack `conversations.open`: https://api.slack.com/methods/conversations.open
- Windows Task Scheduler Python failures: https://support.esri.com/en-us/knowledge-base/windows-task-scheduler-will-not-run-a-python-script-146-000012657
- Windows Task Scheduler missed tasks: https://learn.microsoft.com/en-us/answers/questions/4072772/scheduled-daily-task-start-missed-every-day
