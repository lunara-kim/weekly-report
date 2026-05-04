# Feature Landscape: Weekly Report Automation

**Domain:** Personal developer report automation (single user, fixed format, scheduled delivery)
**Researched:** 2026-04-20
**Context:** Collects GitLab commits/MRs + Jira issues, formats into Korean weekly report table, sends via Slack DM every Thursday 4PM KST to 김은혜

---

## Table Stakes

Features that must exist or the tool is useless. Absence = broken product.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| GitLab commit fetch (by author + date range) | Core data source; without it there's nothing to report | Low | Use `git log --author` or GitLab REST API `/projects/:id/repository/commits` with `since`/`until` params |
| GitLab MR fetch (open + merged within week) | MRs are the delivery unit; commits alone miss the story | Low | Filter by `state=opened` and `state=merged` with `updated_after` |
| Jira issue fetch (assigned to user, active sprint) | The other half of the data; status lives in Jira | Low | JQL: `assignee = currentUser() AND sprint in openSprints()` |
| Jira status classification: in-progress vs completed | Report format requires this split explicitly | Medium | Map Jira workflow statuses to two buckets: "In Progress" = {In Progress, Review, Testing}; "Completed" = {Done, Closed, Resolved} |
| Fixed Korean table format output | Company mandates this exact format; deviation = rejection | Low | Template is non-negotiable; tool adapts to it, not the reverse |
| Thursday 4PM KST scheduled execution | Core value proposition of automation | Low | Cron `0 7 * * 4` (UTC) — KST is UTC+9 |
| Slack DM delivery to specific user | The delivery mechanism; email would not be accepted | Low | Use Slack Web API `chat.postMessage` with `channel = user_id` |
| Date range scoping: Mon-Sun of current week | Report must cover exactly the work week | Low | Derive Monday 00:00:00 to Sunday 23:59:59 from execution timestamp |

---

## Differentiators

Features that are not expected but add meaningful value for this specific use case. Build after table stakes are solid.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Dry-run / preview mode | Run on demand without sending; validates output before Thursday | Low | `--dry-run` flag prints formatted report to stdout instead of posting to Slack |
| Commit-to-task deduplication | Same work appears in both commits and Jira; naive tools double-count it | Medium | Match Jira issue keys in commit messages (e.g., `PROJ-123`) and MR titles; collapse into single row |
| LLM-based commit summarization | Raw commit messages like "fix: resolve NPE in auth" are not report-appropriate; need human-readable Korean summary | Medium | Pass commit list + Jira title to LLM (Claude/GPT), generate one-line Korean description per logical task group. Category buckets: 기능개발, 버그수정, 리팩토링, 문서/설정 |
| Next-week plan prefill from open Jira issues | "다음주 계획" row is always a pain; open sprint issues + unstarted items are a reasonable proxy | Low | Query Jira for issues in sprint with status To Do or Backlog; list titles |
| Configurable Jira project + GitLab project scope | Even for single-user tool, multiple repos/projects are common | Low | YAML config file listing project IDs; avoids hardcoding |
| Manual trigger via Slack command or script flag | Sometimes the report is needed on a non-Thursday | Low | `python main.py --send-now` or a Slack slash command. Much lower complexity than a full bot framework |
| "이번 주 특이사항" section auto-detection | Flags items like: blocked issues, PRs open > 3 days with no review, issues with 0 commits this week | Medium | Simple rule-based checks against fetched data; no AI needed |

---

## Anti-Features

Deliberately do not build these. Each one has a plausible justification but the cost exceeds the value for a single-user personal tool.

| Anti-Feature | Why Avoid | What to Do Instead |
|--------------|-----------|-------------------|
| Multi-user / team mode | Adds auth, per-user config, access control, admin UI. This is 김은혜's personal tool. | Hard-code user config in env vars or a single YAML file |
| Interactive Slack bot (slash commands, button UIs) | Block Kit, event subscriptions, ngrok/tunnel for local dev, OAuth — all complexity with no return for scheduled push delivery | Use `chat.postMessage` only; one-way push, no interactivity |
| Web dashboard / report history UI | A database, a server, auth — the report is already in Slack. Slack IS the history. | Let Slack message history be the archive |
| LLM summarization as a hard requirement | If the API is down or token budget is exceeded, the whole report fails | Make LLM summarization optional/fallback; if unavailable, use raw Jira title as the row text |
| Real-time / webhook-driven triggers | Webhooks from GitLab/Jira require a public endpoint, TLS, retry logic, event dedup — none of this is needed for a weekly scheduled push | Cron job fetches data at delivery time; pull not push |
| Email delivery as an alternative channel | Adds SMTP config, template rendering, second code path to maintain | Slack only; if Slack is down, that's an acceptable failure for a personal tool |
| Configurable report format / custom templates | The format is fixed by the company. Flexibility here is complexity with no use case. | Hard-code the format in a single template function |
| Test coverage for all edge cases | This is a personal automation script, not a production service. Over-testing delays useful output. | Integration test against real APIs in dev; unit test only the status-classification logic |
| Retry with exponential backoff on all API calls | Adds 100+ lines of infra code. For a Thursday-only delivery, a simple retry-once on failure is sufficient. | Wrap each API call in try/except; log the error; fail loudly |

---

## How Similar Tools Handle Commit-to-Report-Row Mapping

Research across git-weekly-report, Kestra's AI commit summarizer, and the DEV.to AI report generator reveals three approaches:

### Approach 1: Raw commit dump (naive, avoid)
Group commits by day. Print message verbatim. Output is unreadable by non-developers.
Defect: commit messages like `fix typo` or `wip` are meaningless in a report.

### Approach 2: Issue-key anchored grouping (recommended baseline)
Scan commit messages and MR titles for Jira issue keys (`[A-Z]+-[0-9]+`). Group all commits belonging to the same issue under that issue's title. Fall back to the commit message if no key is found.
Result: one report row per logical task, not per commit. Dramatically reduces noise.

### Approach 3: LLM-assisted summarization (recommended enhancement)
Pass groups of commits (by issue key or by proximity in time) to an LLM with the prompt: "Summarize what was accomplished in plain Korean in one sentence, suitable for a management weekly report." The DEV.to tool does this with Gemini; Kestra's blueprint does it with OpenAI.
Result: human-readable, appropriately abstracted rows. Covers the case where commit messages are in English but the report must be in Korean.

**Recommended implementation order:** Approach 2 first (no external dependency, deterministic), then layer Approach 3 on top as an optional enhancement. Never use Approach 1 as the primary output.

---

## How Similar Tools Handle Status Classification

### Jira-native classification (recommended)
Jira workflow statuses map to two report categories cleanly:

| Report Category | Jira Status Examples |
|----------------|---------------------|
| 완료 (Completed) | Done, Closed, Resolved, Released |
| 진행중 (In Progress) | In Progress, In Review, Testing, QA, Blocked |
| 미착수 (Not started — for next-week section) | To Do, Open, Backlog, Planned |

The mapping should be a config-level list, not a hard-coded string comparison, because Jira workflow status names are customizable per instance. Provide a default mapping but allow override via config.

### GitLab MR-based classification
MR state is binary (opened / merged), but the meaningful classification is:
- merged this week → contributes to "완료"
- opened this week, still open → contributes to "진행중"
- opened before this week, still open → contribute to "진행중" with a staleness flag

Commits without associated MRs or issue keys → group under a catch-all "기타 작업" entry rather than silently dropping them.

---

## Feature Dependencies

```
GitLab commit fetch
    → Issue-key extraction from commit messages
        → Issue-key grouping (deduplicate with Jira data)
            → LLM summarization (optional, enhances grouped output)
                → Korean table format rendering
                    → Slack DM delivery

Jira issue fetch
    → Status classification (done / in-progress / todo)
        → Issue-key grouping (merge with commit data)
            → Korean table format rendering
                → Slack DM delivery

Date range scoping
    → Drives both GitLab and Jira fetch date filters

Dry-run flag
    → Short-circuits Slack DM delivery; prints to stdout instead
```

---

## MVP Recommendation

**Build in this order:**

1. Jira issue fetch + status classification (the most reliable data source; Jira statuses are explicit)
2. GitLab MR fetch (merged this week = completed; open = in progress)
3. Date range scoping (Mon-Sun of current week)
4. Fixed Korean table format rendering
5. Slack DM delivery
6. Cron scheduling (Thursday 4PM KST)
7. Dry-run / preview mode (needed from day one for testing)

**Defer:**
- LLM summarization: useful but introduces an external API dependency and cost. Add after MVP is verified working end-to-end.
- Commit-to-issue deduplication: implement after basic flow works; prevents double-counting but not a blocker for first delivery.
- Next-week prefill: low effort once Jira fetch exists; add in the second iteration.

---

## Sources

- [Kestra: Summarize Weekly Git Commits with AI and Send to Slack](https://kestra.io/blueprints/ai-summarize-weekly-git-commits)
- [DEV.to: Building an AI-Powered Git Commit Report Generator](https://dev.to/stormsidali2001/building-an-ai-powered-git-commit-report-generator-dev-log-1-3a2g)
- [Atlassian: Automate Jira Project Weekly Status Reports (ARNR)](https://amoeboids.com/blog/automate-jira-weekly-status-reports/)
- [Atlassian Community: Weekly reports on issue updates in Jira](https://community.atlassian.com/forums/App-Central-articles/Weekly-reports-on-issue-updates-in-Jira/ba-p/2784014)
- [GitLab Merge Requests API](https://docs.gitlab.com/api/merge_requests/)
- [Atlassian: What are work item statuses](https://support.atlassian.com/jira-cloud-administration/docs/what-are-issue-statuses-priorities-and-resolutions/)
- [Geekbot: Slack Standup Bot features](https://geekbot.com/blog/slack-standup-bot/)
- [Infograb: 슬랙봇 활용 자동화](https://insight.infograb.net/blog/2024/01/10/slack-bot/)
