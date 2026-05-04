# Phase 4: Formatter & Slack Delivery - Research

**Researched:** 2026-04-23
**Domain:** Python string formatting (Korean table), Slack Web API (WebClient), KST week boundary calculation
**Confidence:** HIGH

---

## Summary

Phase 4 has two tightly scoped jobs: (1) assemble the fixed-format Korean markdown table from data
already collected by Phases 2 and 3, and (2) send that table to the developer's own Slack DM.
The report format is locked in CLAUDE.md and must not drift. All inputs are already typed dicts
with known key sets; no further API calls to GitLab or Jira are needed in this phase.

The Slack delivery pattern is two calls: `conversations_open(users=[self_user_id])` to get the DM
channel ID, then `chat_postMessage(channel=dm_id, text=report_text)`. The `slack-sdk` 3.41.0
library is already in requirements.txt. The only risk area is the 4,000-character soft limit on
the `text` field — a weekly report with many items could approach it, so a split guard is
required.

The formatter is pure Python string building — no third-party library needed. The week-boundary
dates for the report headers are derived from the `week_start_kst` / `week_end_kst` datetimes
already computed in `get_week_boundaries_kst()` (Phase 2). No new KST calculation logic is
needed; the formatter simply formats those datetimes as `YYYY.MM.DD`.

**Primary recommendation:** Build `src/formatter.py` as pure-Python string assembly (no external
library), and `src/slack_sender.py` wrapping `slack_sdk.WebClient` with the two-call DM pattern.
Wire both into `main.py` at the `# TODO Phase 4` comment.

---

## Project Constraints (from CLAUDE.md)

### Fixed Report Format (Do Not Change)

```
(금주 진행업무 YYYY.MM.DD ~ YYYY.MM.DD)
| 구분 | 업무내용 | 상태 | 완료일자 | 담당자 |
| [StoneFM/날씨정보(한줄날씨)/관리자/2.0] | ... | 진행중/완료 | MM월 DD일 | 김은혜 |

(차주 진행업무 YYYY.MM.DD ~ YYYY.MM.DD)
| 구분 | 업무내용 | 상태 | 완료일자 | 담당자 |
| ... | ... | 예정/진행중 | MM월 DD일 | 김은혜 |
```

- 담당자 컬럼 → 항상 `'김은혜'` 고정
- 구분 컬럼 값 → `[StoneFM/날씨정보(한줄날씨)/관리자/2.0]` 중 하나 (또는 `기타`)
- 날짜 형식: 헤더는 `YYYY.MM.DD`, 완료일자 셀은 `MM월 DD일`

### Critical Rules (from CLAUDE.md)

- KST timezone: `zoneinfo.ZoneInfo("Asia/Seoul")` — `datetime.now()` raw 사용 금지
- Credentials: 절대 파일에 저장 금지 — `keyring` 사용
- Windows console: `run.log`는 `cp949` 인코딩 (기존 패턴 유지)

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| FMT-01 | 금주 진행업무 테이블 생성 (구분/업무내용/상태/완료일자/담당자, 회사 양식 준수) | GitLab items (`category`, `title`, `status` via mapper, `date_kst`) + Jira this_week items 병합 → 테이블 렌더 |
| FMT-02 | 차주 진행업무 테이블 생성 (Jira 예정 이슈 기반, 없으면 빈 칸) | Jira `next_week` list; 비어 있으면 빈 행 또는 헤더만 출력 |
| FMT-03 | 담당자 컬럼 '김은혜' 고정 | 하드코딩 상수 `ASSIGNEE = "김은혜"` |
| FMT-04 | 보고 기간 자동 계산 (KST 기준 YYYY.MM.DD ~ YYYY.MM.DD) | `week_start_kst` / `week_end_kst`를 `.strftime("%Y.%m.%d")`로 포맷; 차주 경계는 `+7일` |
| FMT-05 | --dry-run 플래그: Slack 발송 없이 콘솔 출력 | `argparse` 이미 main.py에 존재, `args.dry_run` 전달 |
| DELIV-01 | 완성된 보고서를 본인 Slack DM으로 자동 발송 | `conversations_open(users=[self_user_id])` → `chat_postMessage(channel=dm_id, text=report)` |
</phase_requirements>

---

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| 한국어 테이블 렌더링 | Application (formatter.py) | — | 순수 문자열 조립, 외부 서비스 불필요 |
| KST 날짜 헤더 계산 | Application (formatter.py) | — | Phase 2에서 이미 계산된 `week_start_kst` 재활용 |
| 4000자 분할 | Application (formatter.py) | — | 테이블 행 단위로 분할해 Slack API 제한 회피 |
| Slack DM 채널 열기 | Slack API (slack_sender.py) | — | `conversations_open` → DM channel ID 획득 |
| Slack 메시지 발송 | Slack API (slack_sender.py) | — | `chat_postMessage` |
| dry-run 분기 | Orchestrator (main.py) | — | 기존 `args.dry_run` 활용 |
| 자격증명 조회 | credentials.py (기존) | — | `get_credential("weekly-report-slack", "bot-token")` |

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| slack-sdk | 3.41.0 | Slack Web API 클라이언트 | 이미 requirements.txt에 존재, Slack 공식 Python SDK |
| zoneinfo | stdlib (Python 3.9+) | KST 날짜 계산 | CLAUDE.md 지정 패턴, 추가 설치 불필요 |

**Version verification:** `slack-sdk 3.41.0` is already in `requirements.txt`. [VERIFIED: requirements.txt]

**No new packages needed.** All formatting is pure Python; no tabulate, jinja2, or similar
libraries are required — the format is a fixed markdown table that is trivially assembled with
f-strings.

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| argparse | stdlib | --dry-run 파싱 | 이미 main.py에 구현됨; 재사용 |
| logging | stdlib | 발송 성공/실패 로그 | 기존 logger 사용 패턴 유지 |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| f-string 테이블 조립 | tabulate 라이브러리 | tabulate는 불필요한 의존성; 고정 포맷이므로 f-string이 더 간단하고 유지보수 쉬움 |
| chat_postMessage text | Slack Blocks Kit | Blocks는 복잡성 추가; 회사 양식이 plaintext 마크다운 테이블이므로 text 필드로 충분 |

---

## Architecture Patterns

### System Architecture Diagram

```
main.py (orchestrator)
    │
    ├─► get_week_boundaries_kst()          # Phase 2 함수 재사용
    │       │
    │       └─ week_start_kst, week_end_kst (aware datetime)
    │
    ├─► collect_week_items() → map_items() # Phase 2 (gitlab_items: list[dict])
    │
    ├─► collect_jira_items()               # Phase 3 (jira_result: dict)
    │       │
    │       └─ {"this_week": [...], "next_week": [...]}
    │
    ├─► format_report(                     # Phase 4 - formatter.py
    │       gitlab_items,
    │       jira_result,
    │       week_start_kst,
    │       week_end_kst
    │   )
    │       │
    │       ├─ 금주 헤더: "(금주 진행업무 YYYY.MM.DD ~ YYYY.MM.DD)"
    │       ├─ 금주 테이블: GitLab items + Jira this_week 행 추가
    │       ├─ 차주 헤더: "(차주 진행업무 YYYY.MM.DD ~ YYYY.MM.DD)"
    │       └─ 차주 테이블: Jira next_week (없으면 빈 행)
    │               │
    │               └─ 4000자 초과 시 청크 분할 → list[str]
    │
    └─► send_slack_dm(                     # Phase 4 - slack_sender.py
            chunks,                         # list[str]
            slack_bot_token,
            self_user_id,
            dry_run=args.dry_run
        )
            │
            ├─ dry_run=True: print(chunk) for chunk in chunks
            └─ dry_run=False:
                    conversations_open(users=[self_user_id]) → dm_channel_id
                    for chunk in chunks:
                        chat_postMessage(channel=dm_channel_id, text=chunk)
```

### Recommended Project Structure

```
src/
├── credentials.py    # (기존) keyring 헬퍼
├── gitlab_client.py  # (기존) GitLab 수집
├── jira_client.py    # (기존) Jira 수집
├── mapper.py         # (기존) 구분 분류
├── formatter.py      # (신규) 보고서 테이블 렌더링
└── slack_sender.py   # (신규) Slack DM 발송
main.py               # (수정) TODO Phase 4 교체
```

### Pattern 1: Korean Table Rendering

**What:** 파이프 구분자 마크다운 테이블을 f-string으로 조립
**When to use:** 고정 포맷 보고서, 외부 라이브러리 없이 간단하게 처리할 때

```python
# Source: CLAUDE.md Report Format specification
ASSIGNEE = "김은혜"
HEADER = "| 구분 | 업무내용 | 상태 | 완료일자 | 담당자 |"
DIVIDER = "|------|---------|------|---------|-------|"  # NOT needed per CLAUDE.md format — omit

def _format_date_cell(dt) -> str:
    """datetime | None → 'MM월 DD일' or '' """
    if dt is None:
        return ""
    return f"{dt.month}월 {dt.day}일"

def _make_row(category: str, title: str, status: str, date_cell: str) -> str:
    return f"| {category} | {title} | {status} | {date_cell} | {ASSIGNEE} |"
```

**Important:** Looking at CLAUDE.md, the format example shows no separator row (no `|---|`).
Follow CLAUDE.md exactly — pipe-delimited rows with a header row, no markdown separator line.

### Pattern 2: Week Boundary Date Headers

**What:** `week_start_kst` / `week_end_kst` → 헤더 문자열

```python
# Source: inferred from CLAUDE.md format + existing get_week_boundaries_kst() in gitlab_client.py
from datetime import timedelta
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")

def _format_period(start_kst, end_kst) -> str:
    return f"{start_kst.strftime('%Y.%m.%d')} ~ {end_kst.strftime('%Y.%m.%d')}"

# 차주 경계: 금주 경계에서 +7일
next_week_start = week_start_kst + timedelta(weeks=1)
next_week_end   = week_end_kst   + timedelta(weeks=1)
```

### Pattern 3: Slack DM — Two-Call Pattern

**What:** conversations_open → DM channel ID 획득 → chat_postMessage

```python
# Source: Context7 /slackapi/python-slack-sdk [VERIFIED]
# Source: docs.slack.dev/reference/methods/conversations.open [VERIFIED]
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

def send_dm(token: str, self_user_id: str, text: str) -> None:
    client = WebClient(token=token)

    # Step 1: DM 채널 열기 (이미 열려 있어도 안전하게 재사용)
    open_resp = client.conversations_open(users=[self_user_id])
    dm_channel_id = open_resp["channel"]["id"]

    # Step 2: 메시지 발송
    client.chat_postMessage(channel=dm_channel_id, text=text)
```

Required bot token scopes:
- `im:write` — conversations.open (DM 채널 열기) [VERIFIED: docs.slack.dev]
- `chat:write` — chat.postMessage [VERIFIED: docs.slack.dev]

### Pattern 4: 4000-Character Split

**What:** 보고서가 4000자를 넘을 경우 행 단위로 분할해 복수 메시지 발송

```python
# Source: docs.slack.dev "limit text to 4,000 characters for best results" [VERIFIED]
SLACK_CHAR_LIMIT = 4000

def split_into_chunks(report: str, limit: int = SLACK_CHAR_LIMIT) -> list[str]:
    """행 단위로 분할. 단일 행이 limit을 넘는 경우는 강제 절단."""
    if len(report) <= limit:
        return [report]

    chunks = []
    current = []
    current_len = 0
    for line in report.splitlines(keepends=True):
        if current_len + len(line) > limit and current:
            chunks.append("".join(current))
            current = []
            current_len = 0
        current.append(line)
        current_len += len(line)
    if current:
        chunks.append("".join(current))
    return chunks
```

### Pattern 5: GitLab Items → Table Rows

**What:** `gitlab_items` dict key mapping to report columns

GitLab item dict keys (from `collect_week_items` + `map_items`):
```
type:       "mr" | "commit"
title:      str            → 업무내용
repo_name:  str            → (used by mapper)
date_kst:   datetime (KST) → 완료일자
category:   str            → 구분 (added by map_items)
branch:     str
sha:        str
web_url:    str
```

Status mapping for GitLab items:
- `type == "mr"` → `"완료"` (머지 완료 = 완료)
- `type == "commit"` → `"완료"` (커밋 = 완료)
- 보고서 금주 테이블은 GitLab 항목 모두 `"완료"` 처리 [ASSUMED — Jira items use mapped status]

### Pattern 6: Jira Items → Table Rows

Jira item dict keys (from `collect_jira_items`):
```
type:       "jira"
key:        str            → (디버깅, 보고서에는 미표시)
title:      str            → 업무내용
status:     str            → "진행중" | "완료" | "기타" (상태 컬럼)
date_kst:   datetime|None → 완료일자 (None이면 빈칸)
raw_status: str            → (디버깅용, 미표시)
```

Jira `category` 키가 없다 — Jira 이슈는 구분 컬럼을 `key`의 프로젝트 접두사로 유추하거나
빈칸으로 두어야 한다. [ASSUMED — needs planner decision; safest: use `key` prefix like "STONE"
or leave category as `""` for Jira rows in 구분 column]

차주 항목 상태: `next_week` 이슈는 config.toml `"진행중"` 매핑 하위 `["업무등록", "개발중"]`이므로
status 필드는 `"진행중"` 으로 이미 정규화되어 있음. CLAUDE.md 양식 차주 칸에는 `"예정"` / `"진행중"` 표기.
[ASSUMED — 차주 이슈 상태를 "예정"으로 덮어쓸지, status 값 그대로 쓸지 결정 필요]

### Anti-Patterns to Avoid

- **`datetime.now()` 사용:** `zoneinfo.ZoneInfo("Asia/Seoul")`를 사용하지 않으면 KST 경계가
  틀린다. 헤더 날짜는 인자로 받은 `week_start_kst` / `week_end_kst` 사용 (자체 계산 금지).
- **Slack 토큰을 파일/환경변수에 저장:** `credentials.py`의 `get_credential("weekly-report-slack", "bot-token")` 사용.
- **`chat_postMessage` 에 4000자 이상 text 전달:** Slack은 soft limit이 4000자이고 40000자에서 강제 절단. 분할 필수.
- **`conversations_open` 없이 `self_user_id`를 `channel`로 직접 사용:** user ID는 DM channel ID가 아님. `conversations_open` 필수.
- **구분 컬럼에 GitLab repo 전체 경로 출력:** `category` 필드(mapper가 채운 값)를 사용해야 함.
- **Windows 콘솔 출력 시 한글 깨짐:** `print()` 출력은 기존 `sys.stdout` 핸들러가 cp949 처리 — dry-run 출력도 logger 사용 권장.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Slack API 호출 | requests + JSON 직접 구성 | `slack_sdk.WebClient` | 인증, 재시도, 응답 파싱, SlackApiError 이미 구현됨 |
| DM 채널 ID 조회 | user ID를 채널로 직접 사용 | `conversations_open(users=[id])` | User ID ≠ DM channel ID; API 호출 필수 |
| 날짜 포맷 | 수동 문자열 슬라이스 | `datetime.strftime()` | 안전하고 KST-aware datetime 객체에 직접 적용 |

**Key insight:** 이 phase의 핵심 로직은 매우 단순하다. Slack SDK가 네트워크 복잡성을 전부 처리하므로, 직접 HTTP 요청을 만들 이유가 없다.

---

## Common Pitfalls

### Pitfall 1: `self_user_id`를 DM channel ID로 오해

**What goes wrong:** `chat_postMessage(channel="U0XXXXXXX", text=...)` 호출 시 `channel_not_found` 에러
**Why it happens:** User ID (U...)와 DM channel ID (D...)는 다름
**How to avoid:** 항상 `conversations_open(users=[self_user_id])["channel"]["id"]`로 DM channel ID 획득 후 사용
**Warning signs:** SlackApiError `channel_not_found`

### Pitfall 2: Jira 차주 이슈의 `category` 필드 부재

**What goes wrong:** formatter가 `item["category"]`를 참조하면 `KeyError`
**Why it happens:** `jira_client.py`의 `_issue_to_dict()`은 `category` 키를 반환하지 않음 (mapper를 거치지 않음)
**How to avoid:** Jira items의 `category`는 `.get("category", "")` 또는 `item.get("key", "").split("-")[0]`으로 대체
**Warning signs:** `KeyError: 'category'` at runtime

### Pitfall 3: 차주 날짜 경계 계산 — 레포트 헤더용

**What goes wrong:** `week_start_kst + timedelta(days=7)`이 아닌 다음 주 월요일 00:00 KST를 직접 계산하려다 DST 경계 오류
**Why it happens:** `timedelta(weeks=1)` 단순 덧셈은 KST aware datetime에서 안전함 (Asia/Seoul은 DST 없음)
**How to avoid:** `week_start_kst + timedelta(weeks=1)` 그대로 사용 (KST에 DST 없음)
**Warning signs:** 날짜가 1시간 어긋난 경우

### Pitfall 4: 4000자 초과 보고서

**What goes wrong:** 항목이 많은 주에 Slack 메시지가 잘린 채 발송됨
**Why it happens:** Slack text 필드 soft limit = 4000자 [VERIFIED: docs.slack.dev]
**How to avoid:** formatter가 list[str]을 반환하고 sender가 순서대로 복수 발송
**Warning signs:** 보고서 마지막 줄이 잘린 채 도착

### Pitfall 5: Windows cp949 콘솔 출력 시 한글 UnicodeEncodeError

**What goes wrong:** `print(report)` 시 `UnicodeEncodeError: 'cp949' codec can't encode`
**Why it happens:** Windows 터미널 기본 코덱이 cp949이고 한글이 아닌 특수문자가 포함될 경우
**How to avoid:** dry-run 출력도 `logger.info(report)` 사용 (기존 핸들러가 안전 처리). 직접 print 필요 시 `sys.stdout.buffer.write(report.encode("utf-8"))` 또는 `print(report, file=sys.stdout)` (콘솔 encoding 확인)
**Warning signs:** dry-run 실행 시 콘솔 오류

### Pitfall 6: Slack bot token scope 부족

**What goes wrong:** `missing_scope` 에러
**Why it happens:** `im:write` scope가 없으면 `conversations_open` 실패; `chat:write` 없으면 `chat_postMessage` 실패
**How to avoid:** Slack App 설정에서 bot token scopes에 `im:write`, `chat:write` 확인 (STATE.md에도 Phase 4 전 확인 필요로 기록됨)
**Warning signs:** `SlackApiError` with `error: "missing_scope"`

---

## Code Examples

### Full DM Send Flow

```python
# Source: Context7 /slackapi/python-slack-sdk [VERIFIED]
# Source: docs.slack.dev/reference/methods/conversations.open [VERIFIED]
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

def send_slack_dm(
    chunks: list[str],
    bot_token: str,
    self_user_id: str,
    dry_run: bool = False,
    logger=None,
) -> None:
    """
    보고서 청크를 본인 Slack DM으로 발송한다.
    dry_run=True이면 발송 없이 콘솔 출력만.
    """
    if dry_run:
        for i, chunk in enumerate(chunks, 1):
            if logger:
                logger.info(f"[DRY-RUN] 메시지 {i}/{len(chunks)}:\n{chunk}")
            else:
                print(chunk)
        return

    client = WebClient(token=bot_token)
    try:
        open_resp = client.conversations_open(users=[self_user_id])
        dm_channel_id = open_resp["channel"]["id"]
    except SlackApiError as e:
        raise RuntimeError(f"Slack DM 채널 열기 실패: {e.response['error']}") from e

    for i, chunk in enumerate(chunks, 1):
        try:
            client.chat_postMessage(channel=dm_channel_id, text=chunk)
            if logger:
                logger.info(f"Slack 발송 완료 ({i}/{len(chunks)}): {len(chunk)}자")
        except SlackApiError as e:
            raise RuntimeError(f"Slack 메시지 발송 실패: {e.response['error']}") from e
```

### Formatter Skeleton

```python
# Source: CLAUDE.md Report Format (fixed specification) [VERIFIED]
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
ASSIGNEE = "김은혜"
SLACK_CHAR_LIMIT = 4000

def format_report(
    gitlab_items: list[dict],
    jira_result: dict,
    week_start_kst: datetime,
    week_end_kst: datetime,
) -> list[str]:
    """
    보고서 텍스트를 생성하고 4000자 기준으로 분할한 list[str]을 반환한다.
    """
    lines = []

    # 금주 헤더
    this_start = week_start_kst.strftime("%Y.%m.%d")
    this_end   = week_end_kst.strftime("%Y.%m.%d")
    lines.append(f"(금주 진행업무 {this_start} ~ {this_end})")
    lines.append("| 구분 | 업무내용 | 상태 | 완료일자 | 담당자 |")

    # 금주: GitLab items (모두 완료)
    for item in gitlab_items:
        category = item.get("category", "기타")
        title    = item.get("title", "")
        date_kst = item.get("date_kst")
        date_cell = _fmt_date_cell(date_kst)
        lines.append(f"| {category} | {title} | 완료 | {date_cell} | {ASSIGNEE} |")

    # 금주: Jira this_week items
    for item in jira_result.get("this_week", []):
        category  = item.get("key", "").split("-")[0] if item.get("key") else ""
        title     = item.get("title", "")
        status    = item.get("status", "")
        date_kst  = item.get("date_kst")
        date_cell = _fmt_date_cell(date_kst)
        lines.append(f"| {category} | {title} | {status} | {date_cell} | {ASSIGNEE} |")

    lines.append("")  # 빈 줄 구분

    # 차주 헤더
    next_start = (week_start_kst + timedelta(weeks=1)).strftime("%Y.%m.%d")
    next_end   = (week_end_kst   + timedelta(weeks=1)).strftime("%Y.%m.%d")
    lines.append(f"(차주 진행업무 {next_start} ~ {next_end})")
    lines.append("| 구분 | 업무내용 | 상태 | 완료일자 | 담당자 |")

    next_week = jira_result.get("next_week", [])
    if not next_week:
        lines.append("|  |  |  |  |  |")  # 빈 행 (FMT-02: 없으면 빈 칸)
    else:
        for item in next_week:
            category  = item.get("key", "").split("-")[0] if item.get("key") else ""
            title     = item.get("title", "")
            status    = item.get("status", "예정")
            date_kst  = item.get("date_kst")
            date_cell = _fmt_date_cell(date_kst)
            lines.append(f"| {category} | {title} | {status} | {date_cell} | {ASSIGNEE} |")

    report = "\n".join(lines)
    return _split_chunks(report, SLACK_CHAR_LIMIT)


def _fmt_date_cell(dt) -> str:
    if dt is None:
        return ""
    return f"{dt.month}월 {dt.day}일"


def _split_chunks(text: str, limit: int) -> list[str]:
    if len(text) <= limit:
        return [text]
    chunks, current, current_len = [], [], 0
    for line in text.splitlines(keepends=True):
        if current_len + len(line) > limit and current:
            chunks.append("".join(current))
            current, current_len = [], 0
        current.append(line)
        current_len += len(line)
    if current:
        chunks.append("".join(current))
    return chunks
```

### main.py 교체 대상 (TODO Phase 4)

```python
# Source: existing main.py structure [VERIFIED: main.py line 110]
# 교체 전:
#   # TODO Phase 4: 보고서 포맷팅 + Slack 발송

# 교체 후:
from src.formatter import format_report
from src.slack_sender import send_slack_dm

chunks = format_report(gitlab_items, jira_result, week_start_kst, week_end_kst)
send_slack_dm(
    chunks=chunks,
    bot_token=creds["slack_bot_token"],
    self_user_id=config["slack"]["self_user_id"],
    dry_run=args.dry_run,
    logger=logger,
)
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `slack_sdk` `RTM API` for bots | Web API (`WebClient`) | 2020 (RTM deprecated) | RTM 사용 금지; WebClient가 현재 표준 |
| `startAt`/`total` Jira pagination | `nextPageToken` | Jira Cloud 2024 | Phase 3에서 이미 처리됨; Phase 4는 영향 없음 |

**Deprecated/outdated:**
- `slack_sdk.WebClient.im_open()`: 구 API, `conversations_open(users=[...])` 사용 [ASSUMED based on Context7 docs showing conversations_open as standard]

---

## Open Questions (RESOLVED)

1. **Jira 이슈의 구분(category) 컬럼 값**
   - What we know: Jira items는 `category` 키 없음; GitLab items는 `mapper.py`가 채움
   - What's unclear: Jira 이슈 보고서 행의 구분 컬럼에 무엇을 표시할지 (key 접두사? 빈칸? Jira 프로젝트명?)
   - Recommendation: Planner가 결정해야 함. 제안: `key.split("-")[0]` → `"STONE"`, `"WX"`, `"ADM"` 등 프로젝트 키 사용; config.toml에 Jira project → 구분 매핑 추가 고려

2. **차주 이슈 상태 표시값**
   - What we know: `next_week` 이슈는 jira_client가 `"진행중"` 으로 정규화; CLAUDE.md 양식 예시는 `"예정"` / `"진행중"` 혼용
   - What's unclear: formatter에서 `"예정"`으로 덮어쓸지, 원본 `"진행중"` 유지할지
   - Recommendation: `"예정"`으로 덮어쓰기 (`업무등록` → `"예정"`, `개발중` → `"진행중"`을 raw_status 기반으로 재분기)

3. **Slack bot token scope 사전 확인**
   - What we know: `im:write`, `chat:write` 스코프 필요 (STATE.md에 확인 항목으로 기록됨)
   - What's unclear: 실제 Slack app에 스코프가 부여되어 있는지
   - Recommendation: 04-02 Plan의 Wave 0에 "Slack App 설정에서 im:write, chat:write 확인" 검증 단계 포함

4. **`self_user_id` placeholder 처리**
   - What we know: `config.toml`의 `slack.self_user_id = "U0XXXXXXX"` 는 플레이스홀더
   - What's unclear: Phase 1 `ensure_config_gitlab` 패턴처럼 자동 프롬프트가 필요한지
   - Recommendation: `send_slack_dm` 호출 전에 `self_user_id`가 `"U0X"` 형식이면 `credentials.py`의 ensure 패턴으로 입력받도록 처리 (또는 credentials.py에 추가)

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3.12 | All | ✓ | 3.12 | — |
| slack-sdk | DELIV-01 | ✓ | 3.41.0 | — (already in requirements.txt) |
| keyring | Slack token 조회 | ✓ | 25.6.0 | — |
| Slack bot token | DELIV-01 | ? | — | dry-run 모드로 우회 (발송 없이 검증) |
| Slack app scopes (im:write, chat:write) | DELIV-01 | ? | — | 없으면 SlackApiError; Slack App 설정에서 수동 추가 필요 |

**Missing dependencies with no fallback:**
- Slack bot token이 keyring에 없으면 `ensure_credentials()`가 프롬프트 (기존 패턴; 자동 처리됨)

**Missing dependencies with fallback:**
- Slack app scope 부족 → `--dry-run`으로 발송 없이 보고서 생성 검증 가능

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | GitLab items (type=mr, type=commit) 모두 금주 테이블에서 "완료" 상태로 표시 | Code Examples | 상태 컬럼이 잘못 표시됨; 수정은 formatter 내부 로직만 변경 |
| A2 | Jira 차주 이슈의 구분 컬럼 = `key.split("-")[0]` (예: "STONE") | Code Examples | 빈칸이 되거나 의미없는 값이 표시될 수 있음 |
| A3 | 차주 이슈 상태를 "예정"으로 덮어씀 (raw_status="업무등록" → "예정") | Common Pitfalls | 보고서에 잘못된 상태가 표시됨 |
| A4 | `im_open()` Slack API가 deprecated이고 `conversations_open()`이 현재 표준 | State of the Art | 실제로는 아직 동작할 수 있으나 이미 deprecated path |
| A5 | CLAUDE.md 보고서 양식에 구분자 행(|---|)이 없음 (예시에 없음) | Pattern 1 | Slack에서 렌더링이 다를 수 있으나 회사 양식 준수가 우선 |

---

## Sources

### Primary (HIGH confidence)
- Context7 `/slackapi/python-slack-sdk` — conversations_open, chat_postMessage, WebClient, SlackApiError 패턴
- `docs.slack.dev/reference/methods/conversations.open` — im:write scope, response format [VERIFIED]
- `docs.slack.dev/reference/methods/chat.postMessage` — 4000자 soft limit, chat:write scope [VERIFIED]
- CLAUDE.md (프로젝트 파일) — 고정 보고서 포맷 [VERIFIED]
- `src/gitlab_client.py` — gitlab_items dict schema [VERIFIED]
- `src/jira_client.py` — jira_result dict schema [VERIFIED]
- `src/credentials.py` — `slack_bot_token` key, keyring 패턴 [VERIFIED]
- `config.toml` — `slack.self_user_id` [VERIFIED]
- `requirements.txt` — slack-sdk 3.41.0 존재 확인 [VERIFIED]
- `main.py` — TODO Phase 4 위치, args.dry_run, creds dict 구조 [VERIFIED]

### Secondary (MEDIUM confidence)
- Context7 `/slackapi/python-slack-sdk` Python SDK docs — WebClient usage patterns

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — slack-sdk 3.41.0 이미 설치됨, Context7 + 공식 docs로 API 확인
- Architecture: HIGH — 기존 코드 직접 확인으로 data shapes 검증됨
- Pitfalls: HIGH — Slack API 공식 docs에서 scope/limit 확인됨; Jira category 문제는 코드 직접 분석

**Research date:** 2026-04-23
**Valid until:** 2026-05-23 (Slack API 변경 가능성 낮음; slack-sdk major 버전 업 없으면 유효)
