---
phase: 04-formatter-slack-delivery
reviewed: 2026-04-24T00:00:00+09:00
depth: standard
files_reviewed: 5
files_reviewed_list:
  - src/formatter.py
  - tests/test_formatter.py
  - src/slack_sender.py
  - tests/test_slack_sender.py
  - main.py
findings:
  critical: 0
  warning: 3
  info: 3
  total: 6
status: issues_found
---

# Phase 04: Code Review Report

**Reviewed:** 2026-04-24T00:00:00+09:00
**Depth:** standard
**Files Reviewed:** 5
**Status:** issues_found

## Summary

Reviewed the formatter, Slack sender, and main orchestrator for phase 04. The core logic is correct and well-structured — KST timezone rules, keyring credential handling, and report format are all respected. No critical security or data-loss issues were found.

Three warnings were found: a chunk-size guarantee violation when a single table row exceeds 4000 characters, over-broad placeholder detection that would silently block real Slack user IDs starting with `U0X`, and duplicate logging handlers if `setup_logging()` is called more than once in a process. Three informational items cover a double logging call in `map_items`, a missing `if __name__ == "__main__"` guard in test imports, and a minor type annotation gap.

---

## Warnings

### WR-01: `_split_chunks` does not guarantee chunks stay under 4000 chars when a single line exceeds the limit

**File:** `src/formatter.py:105`
**Issue:** The splitting algorithm skips the flush when `current` is empty (the `and current` guard on line 105). This means a single line that is longer than `limit` is appended to `current` and emitted as-is, producing a chunk larger than 4000 characters. Although individual report rows are unlikely to be that long in practice, the function's documented contract (`list[str]` where each element fits within the Slack limit) is not upheld.

**Fix:**
```python
def _split_chunks(text: str, limit: int = SLACK_CHAR_LIMIT) -> list[str]:
    """행 단위 분할. 단일 청크이면 단일 원소 리스트 반환.
    단일 행이 limit을 초과하는 경우 해당 행은 강제로 잘라서 분할한다."""
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for line in text.splitlines(keepends=True):
        # Single line exceeds limit — flush current then split the line itself
        if len(line) > limit:
            if current:
                chunks.append("".join(current))
                current, current_len = [], 0
            # Hard-split oversized line
            for i in range(0, len(line), limit):
                chunks.append(line[i:i + limit])
            continue
        if current_len + len(line) > limit and current:
            chunks.append("".join(current))
            current, current_len = [], 0
        current.append(line)
        current_len += len(line)
    if current:
        chunks.append("".join(current))
    return chunks
```

---

### WR-02: Placeholder detection with `startswith("U0X")` may silently block real Slack user IDs

**File:** `src/slack_sender.py:34`
**Issue:** `_is_placeholder` returns `True` for any user ID beginning with `"U0X"`. Slack Member IDs are uppercase-alphanumeric strings like `U0XABC123` — the `U0X` prefix is not reserved for placeholders. A real user whose ID happens to start with `U0X` would silently have their Slack send suppressed and replaced with a dry-run log, with no error raised. This is a silent data-loss failure.

**Fix:** Remove the `startswith("U0X")` heuristic and rely only on the exact placeholder constant, or require the user to configure a non-placeholder ID before runtime:
```python
_SELF_USER_ID_PLACEHOLDER = "U0XXXXXXX"

def _is_placeholder(user_id: str) -> bool:
    """config.toml self_user_id가 아직 실제 값으로 교체되지 않은 경우 True."""
    # Only match the exact default placeholder — avoid false positives on real IDs
    return not user_id or user_id == _SELF_USER_ID_PLACEHOLDER
```
If prefix-based detection is still desired, use a more specific pattern that won't match real IDs (e.g., `user_id == _SELF_USER_ID_PLACEHOLDER or re.fullmatch(r"U0X{6,}", user_id) is not None`).

---

### WR-03: `setup_logging()` adds duplicate handlers on repeated invocations

**File:** `main.py:28`
**Issue:** `logging.getLogger("weekly_report")` returns the same logger instance across calls within the same process. Each call to `setup_logging()` appends a new `FileHandler` and `StreamHandler` without checking whether handlers already exist. If `main()` is ever called more than once in a process (e.g., in integration tests or scheduled wrappers that import and call `main()` directly), every log line will be emitted multiple times, and the log file will have duplicated entries.

**Fix:**
```python
def setup_logging() -> logging.Logger:
    logger = logging.getLogger("weekly_report")
    if logger.handlers:
        return logger  # Already configured — avoid duplicate handlers
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    fh = logging.FileHandler(LOG_PATH, mode="a", encoding="cp949")
    fh.setFormatter(formatter)
    logger.addHandler(fh)
    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(formatter)
    logger.addHandler(ch)
    return logger
```

---

## Info

### IN-01: `map_items` in `src/mapper.py` logs "카테고리 분류 완료" internally, and `main.py` also logs the same message

**File:** `main.py:97`
**Issue:** `map_items()` already calls `logger.info("카테고리 분류 완료: ...")` internally (mapper.py line 57). `main.py` line 97 then immediately logs the same message again. This produces two identical log lines per run.

**Fix:** Remove the redundant log line in `main.py`:
```python
# Before:
map_items(gitlab_items, config["category_map"]["rules"])
logger.info(f"카테고리 분류 완료: {len(gitlab_items)}건")  # remove this line

# After:
map_items(gitlab_items, config["category_map"]["rules"])
```
Alternatively, remove the internal log from `map_items` and keep the orchestrator-level log — either way, only one should remain.

---

### IN-02: `_fmt_date_cell` accepts `datetime | None` but has no type guard for non-datetime inputs

**File:** `src/formatter.py:90`
**Issue:** The type annotation `datetime | None` is correct, but if a caller passes an unexpected type (e.g., a string `"2026-04-21"` from a deserialization bug), the function will silently produce a string like `"2026월 -04-21일"` or raise `AttributeError` on `.month`/`.day`. This is not enforced at runtime and there is no `isinstance` guard.

**Fix:** Add a runtime guard for safety:
```python
def _fmt_date_cell(dt: datetime | None) -> str:
    """datetime | None -> 'M월 D일' 또는 '' """
    if dt is None:
        return ""
    if not isinstance(dt, datetime):
        return ""  # defensive: unexpected type -> blank cell
    return f"{dt.month}월 {dt.day}일"
```

---

### IN-03: `test_three_chunks_sends_three_messages` uses an over-defensive channel assertion

**File:** `tests/test_slack_sender.py:108`
**Issue:** The assertion on line 108 checks three different ways to access the `channel` argument (`c.kwargs.get(...)`, `c[1].get(...)`, `c[0][0] == ...`). This is fragile and will silently pass even if `channel` is passed incorrectly as a positional argument. The production code always uses `channel=dm_channel_id` as a keyword argument (slack_sender.py line 99), so the assertion should directly verify keyword-argument style only.

**Fix:**
```python
for c in mock_client.chat_postMessage.call_args_list:
    assert c.kwargs.get("channel") == "D99999", (
        f"chat_postMessage called with wrong channel: {c}"
    )
```

---

_Reviewed: 2026-04-24T00:00:00+09:00_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
