"""
src/slack_sender.py

slack_sdk.WebClient를 사용해 본인 Slack DM으로 보고서를 발송한다.
- conversations_open(users=[self_user_id]) → DM channel ID 획득
- chat_postMessage(channel=dm_channel_id, text=chunk) per chunk
- dry_run=True 이면 발송 없이 logger.info 출력
- self_user_id 플레이스홀더 감지 시 dry-run 강제 전환

Keyring 서비스명: "weekly-report-slack" / "bot-token"
Required bot token scopes: im:write, chat:write
"""
import logging
import sys

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

# ---------------------------------------------------------------------------
# 플레이스홀더 감지
# ---------------------------------------------------------------------------

_SELF_USER_ID_PLACEHOLDER = "U0XXXXXXX"


def _is_placeholder(user_id: str) -> bool:
    """config.toml self_user_id가 아직 실제 값으로 교체되지 않은 경우 True.

    감지 조건:
    - 빈 문자열
    - "U0XXXXXXX" (config.toml 기본값)
    - "U0X"로 시작하는 값 (플레이스홀더 변형)
    """
    return not user_id or user_id == _SELF_USER_ID_PLACEHOLDER or user_id.startswith("U0X")


# ---------------------------------------------------------------------------
# 공개 함수
# ---------------------------------------------------------------------------


def send_slack_dm(
    chunks: list[str],
    bot_token: str,
    self_user_id: str,
    dry_run: bool = False,
    logger: logging.Logger | None = None,
) -> None:
    """보고서 청크를 본인 Slack DM으로 순서대로 발송한다.

    Args:
        chunks:       format_report()가 반환한 list[str] 청크 목록
        bot_token:    Slack Bot Token (xoxb-...) — keyring에서 조회해서 전달
        self_user_id: 발송 대상(본인) Slack Member ID — config.toml [slack] self_user_id
        dry_run:      True이면 Slack 발송 없이 logger로만 출력
        logger:       logging.Logger 인스턴스 (없으면 stdout에 직접 출력)

    Raises:
        RuntimeError: Slack API 호출 실패 시 (SlackApiError 래핑)
    """
    # ------------------------------------------------------------------
    # 1. dry_run=True 분기 — 발송 없이 logger 출력만
    # ------------------------------------------------------------------
    if dry_run:
        for i, chunk in enumerate(chunks, 1):
            if logger:
                logger.info(f"[DRY-RUN] 메시지 {i}/{len(chunks)}:\n{chunk}")
            else:
                sys.stdout.buffer.write((chunk + "\n").encode("utf-8", errors="replace"))
        return

    # ------------------------------------------------------------------
    # 2. 플레이스홀더 감지 분기 — dry-run 강제 전환
    # ------------------------------------------------------------------
    if _is_placeholder(self_user_id):
        if logger:
            logger.warning(
                f"[SLACK] self_user_id가 플레이스홀더입니다 ('{self_user_id}'). "
                "config.toml [slack] self_user_id를 실제 Slack Member ID로 교체하세요. "
                "dry-run 모드로 강제 전환합니다."
            )
        send_slack_dm(chunks, bot_token, self_user_id, dry_run=True, logger=logger)
        return

    # ------------------------------------------------------------------
    # 3. 실제 Slack DM 발송
    #    conversations_open → DM channel ID 획득 → chat_postMessage per chunk
    # ------------------------------------------------------------------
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
