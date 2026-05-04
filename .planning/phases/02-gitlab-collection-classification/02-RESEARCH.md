# Phase 2 Research: GitLab Collection & Classification

**Researched:** 2026-04-21
**Domain:** python-gitlab 8.2.0 — MR/commit collection, KST date boundaries, PAT expiry, category mapping
**Confidence:** HIGH (API patterns verified via official GitLab docs + python-gitlab docs search; code patterns
cross-verified with confirmed community examples)

---

<user_constraints>
## User Constraints (from 02-CONTEXT.md)

### Locked Decisions

- **D-01:** `group_path` in config.toml → `gl.groups.get(group_path)` → `group.projects.list(include_subgroups=True, get_all=True)`
- **D-02:** 1 merged MR = 1 row (title as-is). Standalone commits (not in any MR) = extra rows (first line of message). No preprocessing.
- **D-03:** Call `GET /projects/:id/merge_requests/:mr_iid/commits` per MR → collect SHA set → exclude those SHAs from standalone commits.
- **D-04:** MR → `merged_at` (UTC→KST, `MM월 DD일`). Standalone commit → `committed_date` (UTC→KST, `MM월 DD일`).
- **D-05:** `author_emails` list from config, `category_map.rules` regex list, `keyring.get_password("weekly-report-gitlab", "pat")`.
- **D-06:** Auto-detect GitLab version via `gl.version()`. 18.6+ → use `merged_after`/`merged_before`. Older → wide window + client-side filter on `merged_at`.

### Claude's Discretion

- Pagination strategy: `get_all=True` vs iterator — planner decides.
- Commit date filter: `authored_date` vs `committed_date` — Pitfall 10 applies; use wide `since`/`until` + client-side `authored_date` filter recommended.

### Deferred Ideas (OUT OF SCOPE)

- GitLab version auto-detect logic detail — direction set in D-06, executor implements.
- Commit message Jira issue number prefix removal — Phase 4 or v2.
</user_constraints>

---

## 1. python-gitlab 8.2.0 MR Collection

### 1.1 Group → Projects → MRs Pattern

```python
import gitlab

gl = gitlab.Gitlab(cfg["gitlab"]["server_url"], private_token=pat)
gl.auth()

group = gl.groups.get(cfg["gitlab"]["group_path"])
projects = group.projects.list(include_subgroups=True, get_all=True)

# Projects from group.projects.list() are GroupProject objects (lightweight).
# To call project.mergerequests, convert to full Project object:
for gp in projects:
    project = gl.projects.get(gp.id, lazy=False)
    mrs = project.mergerequests.list(
        state="merged",
        # Use merged_after/merged_before on GitLab 18.6+; omit on older (see §2)
        per_page=100,
        get_all=True,
    )
```

**Important:** `group.projects.list()` returns `GroupProject` objects, not `Project` objects. `GroupProject` does NOT have a `.mergerequests` manager. You must call `gl.projects.get(gp.id)` to get a full `Project` object before accessing `.mergerequests`.

[VERIFIED: GitLab API docs + confirmed python-gitlab pattern]

### 1.2 Author Filtering for MRs

The MR list endpoint supports:
- `author_id` (integer) — GitLab user database ID
- `author_username` (string) — GitLab username (login handle)

**Problem:** Neither `author_id` nor `author_username` maps reliably to email addresses. A user can commit with multiple emails (Pitfall 1) and their GitLab username is not the same as their email.

**Decision for this project (D-05):** Filter MRs by email client-side:

```python
# After fetching MRs with state="merged":
author_emails = set(cfg["gitlab"]["author_emails"])  # e.g. {"mark117@hecto.co.kr"}

def mr_belongs_to_author(mr, author_emails: set[str]) -> bool:
    """MR author field contains 'email' on some GitLab versions but not all.
    Fall back to checking author username against known authors if email absent."""
    mr_author = mr.author or {}
    # author.email is available if the authenticated user has sufficient scope
    if "email" in mr_author:
        return mr_author["email"] in author_emails
    # Fallback: trust server-side author_username filter applied at list() time
    return True  # caller must pre-filter via author_username if email absent
```

**Recommended approach for this project:** Since `config.toml` already has `author_emails`, use `author_username` as a server-side pre-filter, then confirm client-side. The author's GitLab username should be added to config if it differs from the email prefix.

[ASSUMED] The MR `author.email` field may not be present unless the token has `read_user` scope or admin access. Verify at runtime. If absent, rely on `author_username` pre-filter.

### 1.3 MR Object Fields (Available in python-gitlab 8.2.0)

[VERIFIED: docs.gitlab.com/api/merge_requests]

| Field | Type | Description |
|-------|------|-------------|
| `iid` | int | Internal MR ID within the project |
| `title` | str | MR title (use as-is per D-02) |
| `state` | str | `"merged"`, `"opened"`, `"closed"` |
| `merged_at` | str | UTC ISO 8601 timestamp — `"2026-04-17T07:23:11.000Z"` |
| `author` | dict | `{"id": int, "username": str, "name": str, "email": str (may be absent)}` |
| `source_branch` | str | Branch name used for category mapping |
| `web_url` | str | Full URL to the MR |
| `sha` | str | HEAD commit SHA of the MR's source branch |
| `target_project_id` | int | Project database ID |
| `project_id` | int | Same as target_project_id in most cases |

Access pattern in python-gitlab: `mr.merged_at`, `mr.title`, `mr.iid`, `mr.source_branch` (all direct attribute access, no dict lookup needed).

### 1.4 Getting Commits for a Specific MR (D-03 Dedup)

```python
# python-gitlab 8.2.0 — get all commits that belong to an MR
mr_obj = project.mergerequests.get(mr.iid)
mr_commits = mr_obj.commits()   # returns a list of commit objects

# Collect SHAs for dedup set
for c in mr_commits:
    seen_shas.add(c.id)   # c.id is the full commit SHA
```

Alternatively, pass the MR object directly:

```python
mr_commits = project.mergerequests.get(mr.iid, lazy=True).commits()
```

`lazy=True` avoids a redundant GET for the MR object if you already have its `iid`. Each call makes one API request: `GET /projects/:id/merge_requests/:iid/commits`.

[VERIFIED: GitLab API docs — endpoint `GET /projects/:id/merge_requests/:merge_request_iid/commits`]

---

## 2. GitLab Version Detection

### 2.1 `gl.version()` Return Format

`gl.version()` returns a **tuple of two strings**: `(version_string, revision_string)`.

```python
version_str, revision = gl.version()
# version_str examples: "18.6.0-ee", "17.11.3", "16.4.0-ce"
# revision: commit hash like "ceb07b24cb0"
```

### 2.2 Parsing for 18.6+ Comparison

```python
def gitlab_supports_merged_after(gl: gitlab.Gitlab) -> bool:
    """Return True if GitLab instance is 18.6 or newer."""
    try:
        version_str, _ = gl.version()
        # Strip edition suffix: "18.6.0-ee" -> "18.6.0"
        clean = version_str.split("-")[0]
        parts = clean.split(".")
        major, minor = int(parts[0]), int(parts[1])
        return (major, minor) >= (18, 6)
    except Exception:
        # If version check fails, fall back to safe wide-window approach
        return False
```

[VERIFIED: GitLab Metadata API + python-gitlab API reference — `gl.version()` returns `tuple[str, str]`]
[CITED: https://docs.gitlab.com/api/metadata/]

### 2.3 Using `merged_after`/`merged_before` (GitLab 18.6+)

When the instance supports it:

```python
mrs = project.mergerequests.list(
    state="merged",
    merged_after=week_start_utc.isoformat(),   # "2026-04-13T15:00:00+00:00"
    merged_before=week_end_utc.isoformat(),    # "2026-04-17T14:59:59+00:00"
    per_page=100,
    get_all=True,
)
```

### 2.4 Fallback for GitLab < 18.6

Fetch MRs with a wider `updated_after` window, then filter client-side on `merged_at`:

```python
# Wide window: fetch all MRs updated in the last 14 days to catch any merged this week
import dateutil.parser  # or use datetime.fromisoformat (Python 3.11+)

mrs = project.mergerequests.list(
    state="merged",
    updated_after=(week_start_utc - timedelta(days=14)).isoformat(),
    per_page=100,
    get_all=True,
)

# Client-side filter on actual merged_at
filtered_mrs = []
for mr in mrs:
    if not mr.merged_at:
        continue
    merged_kst = datetime.fromisoformat(mr.merged_at.replace("Z", "+00:00")).astimezone(KST)
    if week_start_kst <= merged_kst <= week_end_kst:
        filtered_mrs.append(mr)
```

**Always apply client-side `merged_at` filter regardless of server-side parameter support** (Pitfall 5 mitigation).

---

## 3. Commit Collection & Date Filtering

### 3.1 `project.commits.list()` Parameters (python-gitlab 8.2.0)

[VERIFIED: docs.gitlab.com/api/commits]

| Parameter | Type | Notes |
|-----------|------|-------|
| `since` | str | ISO 8601. Filters by `committed_date >= since` |
| `until` | str | ISO 8601. Filters by `committed_date <= until` |
| `ref_name` | str | Branch/tag name. Omit to search all branches |
| `author` | str | Match against embedded author name or email string |
| `per_page` | int | Max 100 |
| `get_all` | bool | Fetch all pages |

**Critical:** The `since`/`until` parameters filter on `committed_date` (the committer timestamp), NOT `authored_date`. This is a documented GitLab behavior.

### 3.2 `authored_date` vs `committed_date` — Recommendation (Pitfall 10)

| Field | Set When | Problem |
|-------|----------|---------|
| `authored_date` | Developer makes the original commit | Correct for "when work was done" |
| `committed_date` | Commit enters the repo (amend/rebase changes this) | May be wrong after rebases |

**D-05 context and recommendation:**

Use a **wider `since`/`until` window** for the API call (Mon 00:00 UTC − 1 day to Thu 23:59 UTC + 1 day as safety buffer), then apply **client-side filter on `authored_date`** to stay within the true KST week boundary.

```python
# Fetch with slightly wider committed_date window (catches rebased commits)
commits_raw = project.commits.list(
    since=(week_start_utc - timedelta(hours=9)).isoformat(),  # extra 9h buffer
    until=(week_end_utc + timedelta(hours=9)).isoformat(),
    per_page=100,
    get_all=True,
    all=True,  # search all branches (not just default)
)

# Client-side filter on authored_date (more semantically correct)
KST = ZoneInfo("Asia/Seoul")
commits_in_week = []
for c in commits_raw:
    authored = datetime.fromisoformat(c.authored_date.replace("Z", "+00:00")).astimezone(KST)
    if week_start_kst <= authored <= week_end_kst:
        commits_in_week.append(c)
```

### 3.3 Author Email Filtering for Commits (Pitfall 1)

Do NOT rely solely on the `author` API parameter (it does string matching against the embedded Git author string, not the full set of verified emails — GitLab issue #435108).

```python
# Fetch all commits in window, then filter client-side
author_emails = set(e.lower() for e in cfg["gitlab"]["author_emails"])

commits_by_author = [
    c for c in commits_in_week
    if (c.author_email or "").lower() in author_emails
]
```

### 3.4 Commit Object Fields

[VERIFIED: docs.gitlab.com/api/commits]

| Field | Description |
|-------|-------------|
| `id` | Full commit SHA (40-char hex) |
| `short_id` | First 8 chars of SHA |
| `title` | First line of commit message |
| `message` | Full commit message |
| `author_name` | Embedded author name |
| `author_email` | Embedded author email |
| `authored_date` | ISO 8601 UTC when work was authored |
| `committed_date` | ISO 8601 UTC when commit entered repo |
| `created_at` | Same as `committed_date` |

Use `c.title` for D-02's "first line of commit message" — it is pre-split at the first newline by GitLab.

---

## 4. Pagination

### 4.1 `get_all=True` vs `iterator=True` Trade-offs

[VERIFIED: python-gitlab docs + issue tracker research]

| Parameter | Behavior | Memory | Use When |
|-----------|----------|--------|----------|
| `get_all=True` | Fetches all pages, returns a Python list | All results in RAM at once | Result set is bounded and manageable (<1000 items) |
| `iterator=True` | Returns a generator; fetches pages lazily | One page in RAM at a time | Very large result sets (10,000+), streaming processing |

**For this project:** Use `get_all=True` throughout.

Rationale:
- Weekly MR and commit counts for a single developer across a group are typically in the range of 5–50 items per project.
- Total across all projects in a group: still bounded (hundreds at most).
- `get_all=True` returns a simple list, making downstream deduplication and SHA set building straightforward.
- The 10,000-item offset limit (where GitLab drops pagination headers) is not a concern for a developer's own weekly data.

**Always set `per_page=100`** to minimize the number of round trips.

### 4.2 Deduplication After Pagination (Pitfall 15)

Even with `get_all=True`, offset pagination can return duplicates if new items are created during the fetch. Deduplicate by `id` after collecting:

```python
# For MRs: deduplicate by iid within each project
seen_mr_iids = set()
unique_mrs = []
for mr in mrs_raw:
    key = (project.id, mr.iid)
    if key not in seen_mr_iids:
        seen_mr_iids.add(key)
        unique_mrs.append(mr)

# For commits: deduplicate by SHA
seen_shas = set()
unique_commits = []
for c in commits_raw:
    if c.id not in seen_shas:
        seen_shas.add(c.id)
        unique_commits.append(c)
```

---

## 5. KST Date Boundaries

### 5.1 Canonical Pattern (Mon 00:00 KST → Thu 23:59:59 KST)

The report covers Mon–Thu of the current week (run on Thursday at 4 PM KST).

```python
from zoneinfo import ZoneInfo
from datetime import datetime, timedelta

KST = ZoneInfo("Asia/Seoul")
UTC = ZoneInfo("UTC")

def get_week_boundaries_kst() -> tuple[datetime, datetime, datetime, datetime]:
    """
    Returns (week_start_kst, week_end_kst, week_start_utc, week_end_utc).
    week_start = Monday 00:00:00 KST
    week_end   = Thursday 23:59:59 KST
    """
    now_kst = datetime.now(tz=KST)
    # Monday of this week
    monday_kst = now_kst - timedelta(days=now_kst.weekday())
    week_start_kst = monday_kst.replace(hour=0, minute=0, second=0, microsecond=0)
    # Thursday = Monday + 3 days, end of day
    week_end_kst = week_start_kst + timedelta(days=3, hours=23, minutes=59, seconds=59)

    week_start_utc = week_start_kst.astimezone(UTC)
    week_end_utc = week_end_kst.astimezone(UTC)

    return week_start_kst, week_end_kst, week_start_utc, week_end_utc
```

### 5.2 UTC ISO Strings for API Calls

```python
week_start_kst, week_end_kst, week_start_utc, week_end_utc = get_week_boundaries_kst()

# For GitLab API parameters — must be explicit UTC ISO 8601
api_since = week_start_utc.isoformat()   # "2026-04-13T15:00:00+00:00"
api_until = week_end_utc.isoformat()     # "2026-04-16T14:59:59+00:00"
```

Monday 00:00 KST = Sunday 15:00 UTC. Thursday 23:59:59 KST = Thursday 14:59:59 UTC. Both are correct — do not omit the timezone suffix or GitLab will interpret as UTC and shift by 9 hours (Pitfall 2).

### 5.3 KST Formatting for Report Output (D-04)

```python
def to_kst_date_str(utc_iso: str) -> str:
    """Convert UTC ISO 8601 string to 'MM월 DD일' in KST."""
    dt_utc = datetime.fromisoformat(utc_iso.replace("Z", "+00:00"))
    dt_kst = dt_utc.astimezone(KST)
    return dt_kst.strftime("%-m월 %-d일")   # Linux: %-m, %-d (no zero-pad)
    # Windows note: use dt_kst.strftime("%m월 %d일").lstrip("0") or:
    # f"{dt_kst.month}월 {dt_kst.day}일"
```

**Windows strftime warning:** `%-m` and `%-d` (no-padding) are Linux-specific. On Windows, use:

```python
f"{dt_kst.month}월 {dt_kst.day}일"   # "4월 17일" — correct
```

[VERIFIED: Python datetime docs — strftime platform behavior]

---

## 6. PAT Expiry Check

### 6.1 API Endpoint

`GET /api/v4/personal_access_tokens/self` — returns details about the token used to authenticate the current request.

[VERIFIED: docs.gitlab.com/api/personal_access_tokens]

### 6.2 python-gitlab Call

```python
def check_pat_expiry(gl: gitlab.Gitlab, warn_days: int = 30) -> None:
    """
    Check GitLab PAT expiry. Log warning if expiry is within warn_days.
    Called immediately after gl.auth() at startup.
    """
    import logging
    from datetime import date

    logger = logging.getLogger("weekly_report")

    try:
        token_info = gl.personal_access_tokens.get("self")
        expires_at = token_info.expires_at  # e.g. "2026-12-31" (date string, not datetime)

        if not expires_at:
            logger.info("GitLab PAT: 만료일 없음 (무기한)")
            return

        expiry_date = date.fromisoformat(expires_at)
        days_remaining = (expiry_date - date.today()).days

        if days_remaining <= 0:
            logger.error(f"GitLab PAT 만료됨 ({expires_at}). 토큰을 갱신하세요.")
        elif days_remaining <= warn_days:
            logger.warning(
                f"GitLab PAT 만료 {warn_days}일 이내 경고: {days_remaining}일 남음 (만료일: {expires_at})"
            )
        else:
            logger.info(f"GitLab PAT 유효: {days_remaining}일 남음 (만료일: {expires_at})")

    except gitlab.exceptions.GitlabAuthenticationError:
        logger.error("GitLab PAT 인증 실패 — 토큰이 유효한지 확인하세요.")
        raise
    except Exception as e:
        logger.warning(f"PAT 만료 확인 실패 (무시): {e}")
```

### 6.3 `expires_at` Field Format

The field is a **date string** (not datetime): `"2026-12-31"`. Parse with `date.fromisoformat()`, not `datetime.fromisoformat()`.

[VERIFIED: GitLab Personal Access Tokens API docs — `expires_at` type is `date`]

### 6.4 Integration Point in main.py

```python
# In main.py, after gl.auth() — before any data collection:
gl = gitlab.Gitlab(cfg["gitlab"]["server_url"], private_token=creds["gitlab_pat"])
gl.auth()
check_pat_expiry(gl)  # logs warning; does not abort unless token is expired
```

---

## 7. Category Mapping

### 7.1 Pattern Application

`config.toml` `category_map.rules` is an ordered array of `{pattern, category}` dicts. First match wins, with a catch-all `".*"` last.

**What to match against:** The ARCHITECTURE.md specifies `f"{project_path}/{branch}"`. For commits without a specific branch context, use `project_path` alone (commits don't carry branch info in the API response). For MRs, use `f"{project.path_with_namespace}/{mr.source_branch}"`.

```python
# src/mapper.py
import re
import tomllib
from pathlib import Path

def classify(project_path: str, branch: str, rules: list[dict]) -> str:
    """
    Apply category_map.rules to project_path + branch.
    Returns category string. Never returns None (catch-all rule in config guarantees a match).

    Args:
        project_path: e.g. "hecto-dev/stonefm-backend"
        branch: e.g. "feature/STONE-123-add-player" or "" for commit-only
        rules: list of {"pattern": str, "category": str} from config.toml
    """
    target = f"{project_path}/{branch}".lower() if branch else project_path.lower()
    for rule in rules:
        if re.search(rule["pattern"], target, re.IGNORECASE):
            return rule["category"]
    return "기타"  # safety fallback (config should always have .* catch-all)
```

### 7.2 Matching Input for MRs vs Standalone Commits

| Item Type | `project_path` | `branch` | Target String |
|-----------|---------------|----------|---------------|
| Merged MR | `project.path_with_namespace` | `mr.source_branch` | `"hecto-dev/stonefm/feature/STONE-123"` |
| Standalone commit | `project.path_with_namespace` | `""` | `"hecto-dev/stonefm"` |

For standalone commits, matching only on `project_path` is sufficient since commits don't carry branch context from the API.

### 7.3 Current Rules in config.toml

```toml
rules = [
  { pattern = "stonefm.*",        category = "StoneFM" },
  { pattern = "weather.*|날씨.*", category = "날씨정보(한줄날씨)" },
  { pattern = "admin.*|관리.*",   category = "관리자" },
  { pattern = "2\\.0.*",          category = "2.0" },
  { pattern = ".*",               category = "기타" }
]
```

The catch-all `".*"` guarantees every item gets a category.

### 7.4 Standalone Test

`src/mapper.py` must support `if __name__ == "__main__":` for manual validation:

```python
if __name__ == "__main__":
    import sys
    BASE_DIR = Path(__file__).parent.parent
    with open(BASE_DIR / "config.toml", "rb") as f:
        cfg = tomllib.load(f)
    rules = cfg["category_map"]["rules"]
    test_cases = [
        ("hecto-dev/stonefm-backend", "feature/STONE-123"),
        ("hecto-dev/weather-service", "main"),
        ("hecto-dev/admin-portal", ""),
        ("hecto-dev/platform-2.0", "develop"),
        ("hecto-dev/other-repo", "main"),
    ]
    for path, branch in test_cases:
        cat = classify(path, branch, rules)
        print(f"  {path}/{branch} -> {cat}")
```

---

## 8. Output Data Structure

### 8.1 Recommended Return Schema from `gitlab_client.py`

`collect_gitlab_data()` should return a list of dicts. Each dict represents one reportable row.

```python
from dataclasses import dataclass, field
from typing import Literal

@dataclass
class GitLabItem:
    kind: Literal["mr", "commit"]      # "mr" or "commit"
    project_path: str                  # e.g. "hecto-dev/stonefm-backend"
    project_name: str                  # e.g. "stonefm-backend" (for display)
    title: str                         # MR title or commit first-line (as-is, D-02)
    date_kst: str                      # "4월 17일" format (D-04)
    branch: str                        # source_branch for MR, "" for commit
    sha: str                           # commit SHA or MR head SHA
    web_url: str                       # GitLab URL for reference
    # Filled by mapper.py:
    category: str = ""                 # "StoneFM", "날씨정보(한줄날씨)", etc.
```

Or equivalently as a plain dict for simpler downstream handling:

```python
{
    "kind":         "mr",                        # or "commit"
    "project_path": "hecto-dev/stonefm-backend",
    "project_name": "stonefm-backend",
    "title":        "feat: Add audio player support",
    "date_kst":     "4월 17일",
    "branch":       "feature/STONE-123",
    "sha":          "abc123def456...",
    "web_url":      "https://gitlab.example.com/hecto-dev/stonefm/-/merge_requests/42",
    "category":     "",    # populated by mapper.py after collection
}
```

**Dict is preferred** over dataclass since downstream phases (formatter, Jira merge) work with plain dicts.

### 8.2 Public Interface of `gitlab_client.py`

```python
def collect_gitlab_data(
    cfg: dict,
    pat: str,
) -> list[dict]:
    """
    Collect this week's merged MRs and standalone commits from GitLab.

    Args:
        cfg: Parsed config.toml dict (full)
        pat: GitLab Personal Access Token string

    Returns:
        List of item dicts. `category` field is empty string — caller must
        run mapper.classify() on each item before formatting.

    Side effects:
        - Logs PAT expiry warning if token expires within 30 days
        - Logs GitLab version detected
        - Logs count of projects, MRs, commits collected
    """
```

### 8.3 `src/mapper.py` Public Interface

```python
def classify(project_path: str, branch: str, rules: list[dict]) -> str:
    """Return category string for an item. Never returns None."""

def apply_categories(items: list[dict], rules: list[dict]) -> list[dict]:
    """Apply classify() to each item in-place. Returns same list."""
    for item in items:
        item["category"] = classify(item["project_path"], item["branch"], rules)
    return items
```

---

## 9. Key Pitfalls (Phase 2 Relevant)

### Pitfall 1: Author Email Multi-Mapping (CRITICAL)

**Risk:** GitLab `author` filter matches only against the commit's embedded email string — not all verified emails on the user's account. Secondary emails are silently omitted.

**Mitigation:** Never use the `author` API parameter as the sole filter. Fetch all commits in the date window, then filter client-side:
```python
author_emails = set(e.lower() for e in cfg["gitlab"]["author_emails"])
commits_by_author = [c for c in commits if c.author_email.lower() in author_emails]
```
`config.toml` `author_emails` is already a list type (established in Phase 1, key decision in 01-01-SUMMARY.md).

### Pitfall 2: KST/UTC Boundary (CRITICAL)

**Risk:** Naive `datetime.now()` passed to API is 9 hours off. Monday 00:00 KST = Sunday 15:00 UTC. Passing Monday 00:00 as if it were UTC includes Sunday afternoon.

**Mitigation:** Use `ZoneInfo("Asia/Seoul")` for all boundary calculations. Always convert to UTC before constructing API parameter strings. Log the UTC window on every run.

### Pitfall 5: `merged_at` vs `updated_at` (HIGH)

**Risk:** Using only `updated_after` fetches open MRs that were commented on this week. Using only `created_after` misses MRs created earlier but merged this week.

**Mitigation:** Always use `state="merged"` + client-side filter on `merged_at`. Use `merged_after`/`merged_before` on 18.6+ for server-side efficiency, but always confirm client-side.

### Pitfall 10: `authored_date` vs `committed_date` (MODERATE)

**Risk:** `since`/`until` API parameters filter on `committed_date`. A commit authored Monday but rebased Friday has `committed_date=Friday` — it appears in the wrong week via API filter.

**Mitigation:** Fetch with a slightly wider window, then apply client-side filter on `authored_date`. For this project's typical rebase patterns, a 9-hour buffer on each side is sufficient.

### Pitfall 13: PAT Expiry (MODERATE)

**Risk:** GitLab PATs created in GitLab 16.0+ have mandatory expiry dates. A silent 401 failure on report day means no report.

**Mitigation:** Call `gl.personal_access_tokens.get("self")` at startup and log a warning if `expires_at` is within 30 days. Do not abort the script on warning — only on expired token.

### Pitfall 15: Pagination Duplicates (MINOR)

**Risk:** Offset pagination can return duplicates if items are added during the fetch.

**Mitigation:** After `get_all=True` collection, deduplicate MRs by `(project_id, mr.iid)` and commits by `sha` before processing.

### Pitfall: GroupProject vs Project (NEW — discovered in research)

**Risk:** `group.projects.list()` returns `GroupProject` objects. Calling `.mergerequests` on a `GroupProject` raises `AttributeError`.

**Mitigation:** Always wrap with `gl.projects.get(gp.id)` to get a full `Project` object before accessing MR and commit managers.

---

## 10. Implementation Recommendations

Ordered by dependency — implement in this sequence:

1. **KST boundary helper first.** Write `get_week_boundaries_kst()` as a standalone function in `src/gitlab_client.py` (or a shared `src/utils.py`). Test it by printing the UTC strings — verify Monday 00:00 KST → Sunday 15:00 UTC.

2. **PAT expiry check on startup.** Call `check_pat_expiry(gl)` immediately after `gl.auth()` in `collect_gitlab_data()`. Log only; never abort on warning.

3. **Version detection before MR collection.** Call `gitlab_supports_merged_after(gl)` once and store the result. Use it to switch between server-side and client-side MR date filtering.

4. **Group → Projects fetch once.** Call `group.projects.list(include_subgroups=True, get_all=True)` once. Convert each `GroupProject` to a full `Project` with `gl.projects.get(gp.id)`. Store in a list.

5. **MR collection per project.** For each project, fetch `state="merged"` MRs with the appropriate date filter. Apply client-side `merged_at` filter always. Collect MR SHA sets for dedup (D-03).

6. **Commit collection per project.** Fetch with `since`/`until` + wider window. Filter client-side on `author_email in author_emails` and `authored_date in [week_start_kst, week_end_kst]`. Exclude any commit whose `id` is in the MR SHA set.

7. **Deduplication.** Deduplicate MRs by `(project_id, iid)` and commits by `sha` across all projects.

8. **Return flat list of dicts.** No category field populated yet — that is mapper.py's job.

9. **mapper.py applies categories.** `apply_categories(items, cfg["category_map"]["rules"])` iterates the list and sets `item["category"]` in-place.

10. **Standalone test for both modules.** Both `gitlab_client.py` and `mapper.py` must work with `python -m src.gitlab_client` and `python -m src.mapper` for manual verification without the full orchestrator.

---

## Sources

### Primary (HIGH confidence)
- [GitLab Merge Requests API](https://docs.gitlab.com/api/merge_requests/) — MR fields, author_id/username params, merged_at field, commits sub-endpoint
- [GitLab Commits API](https://docs.gitlab.com/api/commits/) — since/until behavior on committed_date, authored_date vs committed_date note, author field behavior
- [GitLab Personal Access Tokens API](https://docs.gitlab.com/api/personal_access_tokens/) — /self endpoint, expires_at field type
- [GitLab Metadata API](https://docs.gitlab.com/api/metadata/) — /version endpoint response format
- python-gitlab 8.2.0 API reference (readthedocs) — gl.version() returns tuple[str, str], personal_access_tokens.get("self")

### Secondary (MEDIUM confidence)
- python-gitlab issues tracker — Pitfall 15 (issue #2979, pagination duplicates), GroupProject vs Project distinction (issue #93)
- GitLab issue #435108 — author email multi-mapping is a confirmed open bug

### Tertiary / ASSUMED
- `merged_after`/`merged_before` introduced in GitLab 18.6 — sourced from PITFALLS.md + websearch confirmation; no direct changelog link verified in this session
- MR `author.email` field availability depends on token scope — flagged as [ASSUMED] above; verify at runtime

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `mr.author` dict may not contain `email` field unless token has `read_user` scope | §1.2 | Author email filtering falls back to username; may miss cross-email commits |
| A2 | `merged_after`/`merged_before` introduced in GitLab 18.6 | §2, §9 | If version is wrong, version-gate logic triggers wrong code path; client-side fallback always applies as safety net |
| A3 | `gl.version()` returns `tuple[str, str]` (version_str, revision) | §2.1 | Parse logic fails; catch `Exception` in `gitlab_supports_merged_after()` falls back to safe path |
| A4 | `expires_at` on PAT self endpoint is a date string (`"YYYY-MM-DD"`), not datetime | §6.3 | `date.fromisoformat()` call correct; `datetime.fromisoformat()` would also work but is unnecessary |
