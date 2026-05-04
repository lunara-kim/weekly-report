---
phase: 04-formatter-slack-delivery
plan: "02"
subsystem: slack_sender
tags:
  - slack-dm
  - dry-run
  - placeholder-detection
  - tdd
  - orchestrator-wiring
dependency_graph:
  requires:
    - "src/formatter.py:format_report() (04-01에서 생성)"
    - "src/credentials.py:ensure_credentials() — slack_bot_token 반환"
    - "config.toml:[slack] self_user_id"
  provides:
    - "src/slack_sender.py:send_slack_dm()"
  affects:
    - "main.py (format_report + send_slack_dm 호출 완성)"
tech_stack:
  added: []
  patterns:
    - "slack_sdk.WebClient two-call DM pattern (conversations_open → chat_postMessage)"
    - "_is_placeholder() 플레이스홀더 감지 패턴"
    - "dry-run 강제 전환 (재귀 호출)"
key_files:
  created:
    - "src/slack_sender.py"
    - "tests/test_slack_sender.py"
  modified:
    - "main.py"
decisions:
  - "im_open() 금지 → conversations_open(users=[self_user_id]) 사용 (deprecated API 회피)"
  - "플레이스홀더 감지: U0XXXXXXX 또는 U0X 접두사이면 dry-run 강제 전환 (api 호출 차단)"
  - "SlackApiError → RuntimeError 래핑으로 main.py가 exit code 1 처리"
  - "dry-run stdout 출력 시 sys.stdout.buffer.write + utf-8 (cp949 UnicodeEncodeError 방지)"
metrics:
  duration: "165 seconds"
  completed_date: "2026-04-24"
  tasks_completed: 2
  files_created: 2
  files_modified: 1
---

# Phase 4 Plan 02: Slack Sender + main.py 통합 Summary

**한 줄 요약:** slack_sdk.WebClient two-call DM 패턴으로 보고서 청크 발송, 플레이스홀더 감지 시 dry-run 강제 전환, main.py의 TODO Phase 4 제거 및 format_report + send_slack_dm 실제 호출로 교체

## What Was Built

### 생성 파일

**`src/slack_sender.py`** (103줄) — 공개 함수 `send_slack_dm()`:

```python
def send_slack_dm(
    chunks: list[str],
    bot_token: str,
    self_user_id: str,
    dry_run: bool = False,
    logger: logging.Logger | None = None,
) -> None:
```

- `dry_run=True`: WebClient 미생성, logger.info("[DRY-RUN] 메시지 N/M:\n{chunk}")
- `_is_placeholder(self_user_id)=True`: logger.warning + dry-run 재귀 전환
- 정상 발송: `conversations_open(users=[self_user_id])` → dm_channel_id 획득 → `chat_postMessage(channel=dm_channel_id, text=chunk)` 청크별 순서 발송
- SlackApiError → RuntimeError 래핑 (채널 열기/메시지 발송 구분 메시지)

**`tests/test_slack_sender.py`** (141줄) — 9개 단위 테스트

### 수정 파일

**`main.py`**:
- import 추가: `from src.formatter import format_report`, `from src.slack_sender import send_slack_dm`
- `# TODO Phase 4: 보고서 포맷팅 + Slack 발송` 주석 제거
- 실제 호출로 교체:
  ```python
  chunks = format_report(gitlab_items, jira_result, week_start_kst, week_end_kst)
  logger.info(f"보고서 생성: {len(chunks)}개 청크, 총 {sum(len(c) for c in chunks)}자")
  send_slack_dm(
      chunks=chunks,
      bot_token=creds["slack_bot_token"],
      self_user_id=config["slack"]["self_user_id"],
      dry_run=args.dry_run,
      logger=logger,
  )
  ```

## 플레이스홀더 감지 로직

```python
_SELF_USER_ID_PLACEHOLDER = "U0XXXXXXX"

def _is_placeholder(user_id: str) -> bool:
    return not user_id or user_id == _SELF_USER_ID_PLACEHOLDER or user_id.startswith("U0X")
```

감지 조건: 빈 문자열 / `"U0XXXXXXX"` (config.toml 기본값) / `"U0X"` 접두사

## TDD Gate Compliance

| Gate | Commit | Status |
|------|--------|--------|
| RED | 9862501 | `ModuleNotFoundError: No module named 'src.slack_sender'` — 9개 테스트 실패 확인 |
| GREEN | 90c840c | 9/9 테스트 통과 |
| REFACTOR | — | 코드 구조 충분히 명확, 불필요 |

## Phase 5 이후에 알아야 할 사항

1. **Keyring 서비스명**: `keyring.get_password("weekly-report-slack", "bot-token")` → `slack_bot_token` dict 키
2. **dry-run 플래그**: `python main.py --dry-run` 실행 시 Slack 발송 없이 보고서를 logger.info로 출력
3. **self_user_id 설정 필요**: config.toml `[slack] self_user_id = "U0XXXXXXX"` 를 실제 Slack Member ID로 교체 (Slack 클라이언트 → 프로필 → 세 점 메뉴 → Member ID 복사)
4. **Bot Token Scopes 필요**: `im:write` (conversations.open), `chat:write` (chat.postMessage)
5. **다중 청크 처리**: format_report()가 4000자 초과 시 복수 청크 반환 → send_slack_dm()이 순서대로 발송
6. **SlackApiError 처리**: RuntimeError로 래핑되어 main.py가 `except Exception` 블록에서 포착 → exit code 1 반환

## Deviations from Plan

None — 플랜 정확히 대로 구현.

## Threat Surface Scan

| Flag | File | Description |
|------|------|-------------|
| (없음) | src/slack_sender.py | bot_token은 로그 미출력 (T-04-01 mitigate); _is_placeholder()로 잘못된 user_id API 호출 차단 (T-04-02 mitigate) |

## Self-Check: PASSED

- [x] `src/slack_sender.py` 존재 (103줄, 40줄 이상 요건 충족)
- [x] `tests/test_slack_sender.py` 존재 (141줄, 9개 테스트)
- [x] `from src.slack_sender import send_slack_dm` ImportError 없음
- [x] 9/9 pytest 테스트 통과
- [x] main.py에 "TODO Phase 4" 문자열 없음
- [x] main.py에 format_report, send_slack_dm 호출 존재
- [x] `python -m py_compile main.py` 오류 없음
- [x] 커밋 9862501 (RED), 90c840c (GREEN), 1e9ad23 (main.py 통합) 존재
