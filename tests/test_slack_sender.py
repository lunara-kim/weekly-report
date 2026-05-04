"""
tests/test_slack_sender.py

send_slack_dm() TDD 테스트 — 04-02 Plan Task 1 (RED phase)

6가지 동작 검증:
  1. dry_run=True → WebClient 인스턴스 생성 안됨, logger.info 호출
  2. self_user_id 플레이스홀더 + dry_run=False → logger.warning, WebClient 생성 안됨
  3. dry_run=False + 유효한 token/user_id → conversations_open(users=[user_id]) 1회 호출
  4. dry_run=False + 3개 청크 → chat_postMessage 3회, 모두 channel=dm_channel_id
  5. conversations_open SlackApiError → RuntimeError("Slack DM 채널 열기 실패: ...")
  6. chat_postMessage SlackApiError → RuntimeError("Slack 메시지 발송 실패: ...")
"""
import logging
import sys
from unittest.mock import MagicMock, patch, call

import pytest
from slack_sdk.errors import SlackApiError

from src.slack_sender import send_slack_dm


@pytest.fixture
def logger():
    log = logging.getLogger("test_slack_sender")
    log.setLevel(logging.DEBUG)
    if not log.handlers:
        log.addHandler(logging.StreamHandler(sys.stdout))
    return log


# ---------------------------------------------------------------------------
# Test 1: dry_run=True → WebClient 인스턴스 생성 안됨
# ---------------------------------------------------------------------------

def test_dry_run_does_not_create_webclient(logger):
    """dry_run=True이면 WebClient 인스턴스가 생성되지 않아야 한다."""
    with patch("src.slack_sender.WebClient") as mock_wc:
        send_slack_dm(["chunk1", "chunk2"], "xoxb-fake", "U12345", dry_run=True, logger=logger)
        mock_wc.assert_not_called()


def test_dry_run_logs_each_chunk(logger):
    """dry_run=True이면 각 청크마다 logger.info("[DRY-RUN] 메시지 N/M:...")를 호출해야 한다."""
    mock_logger = MagicMock(spec=logging.Logger)
    with patch("src.slack_sender.WebClient"):
        send_slack_dm(["first", "second"], "xoxb-fake", "U12345", dry_run=True, logger=mock_logger)
    assert mock_logger.info.call_count == 2
    first_call_args = mock_logger.info.call_args_list[0][0][0]
    assert "[DRY-RUN]" in first_call_args
    assert "1/2" in first_call_args


# ---------------------------------------------------------------------------
# Test 2: placeholder self_user_id → warning, WebClient 미생성
# ---------------------------------------------------------------------------

def test_placeholder_user_id_does_not_create_webclient(logger):
    """self_user_id='U0XXXXXXX' (플레이스홀더) + dry_run=False이면 WebClient 인스턴스가 생성되지 않아야 한다."""
    with patch("src.slack_sender.WebClient") as mock_wc:
        send_slack_dm(["chunk1"], "xoxb-fake", "U0XXXXXXX", dry_run=False, logger=logger)
        mock_wc.assert_not_called()


def test_placeholder_user_id_logs_warning(logger):
    """self_user_id 플레이스홀더이면 logger.warning이 호출되어야 한다."""
    mock_logger = MagicMock(spec=logging.Logger)
    with patch("src.slack_sender.WebClient"):
        send_slack_dm(["chunk1"], "xoxb-fake", "U0XXXXXXX", dry_run=False, logger=mock_logger)
    mock_logger.warning.assert_called_once()
    warning_msg = mock_logger.warning.call_args[0][0]
    assert "플레이스홀더" in warning_msg


def test_placeholder_u0x_prefix_also_detected(logger):
    """'U0X'로 시작하는 user_id도 플레이스홀더로 감지되어야 한다."""
    with patch("src.slack_sender.WebClient") as mock_wc:
        send_slack_dm(["chunk"], "xoxb-fake", "U0XABCDEF", dry_run=False, logger=logger)
        mock_wc.assert_not_called()


# ---------------------------------------------------------------------------
# Test 3: 정상 발송 — conversations_open 1회 호출
# ---------------------------------------------------------------------------

def test_normal_send_calls_conversations_open_once(logger):
    """dry_run=False + 유효한 user_id → conversations_open(users=[user_id])가 정확히 1회 호출."""
    mock_client = MagicMock()
    mock_client.conversations_open.return_value = {"channel": {"id": "D99999"}}
    with patch("src.slack_sender.WebClient", return_value=mock_client):
        send_slack_dm(["c1"], "xoxb-real", "U99999", dry_run=False, logger=logger)
    mock_client.conversations_open.assert_called_once_with(users=["U99999"])


# ---------------------------------------------------------------------------
# Test 4: 3개 청크 → chat_postMessage 3회, 모두 channel=dm_channel_id
# ---------------------------------------------------------------------------

def test_three_chunks_sends_three_messages(logger):
    """3개 청크 → chat_postMessage가 정확히 3회, 모두 channel='D99999'."""
    mock_client = MagicMock()
    mock_client.conversations_open.return_value = {"channel": {"id": "D99999"}}
    with patch("src.slack_sender.WebClient", return_value=mock_client):
        send_slack_dm(["c1", "c2", "c3"], "xoxb-real", "U99999", dry_run=False, logger=logger)
    assert mock_client.chat_postMessage.call_count == 3
    for c in mock_client.chat_postMessage.call_args_list:
        assert c.kwargs.get("channel") == "D99999" or c[1].get("channel") == "D99999" or c[0][0] == "D99999"


# ---------------------------------------------------------------------------
# Test 5: conversations_open SlackApiError → RuntimeError
# ---------------------------------------------------------------------------

def test_conversations_open_slack_error_raises_runtime_error(logger):
    """conversations_open이 SlackApiError 발생 시 RuntimeError("Slack DM 채널 열기 실패: ...")."""
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.__getitem__ = lambda self, key: "channel_not_found" if key == "error" else None
    mock_client.conversations_open.side_effect = SlackApiError("error", mock_response)

    with patch("src.slack_sender.WebClient", return_value=mock_client):
        with pytest.raises(RuntimeError, match="Slack DM 채널 열기 실패"):
            send_slack_dm(["x"], "xoxb-real", "U99999", dry_run=False, logger=logger)


# ---------------------------------------------------------------------------
# Test 6: chat_postMessage SlackApiError → RuntimeError
# ---------------------------------------------------------------------------

def test_chat_post_message_slack_error_raises_runtime_error(logger):
    """chat_postMessage가 SlackApiError 발생 시 RuntimeError("Slack 메시지 발송 실패: ...")."""
    mock_client = MagicMock()
    mock_client.conversations_open.return_value = {"channel": {"id": "D99999"}}
    mock_response = MagicMock()
    mock_response.__getitem__ = lambda self, key: "message_too_long" if key == "error" else None
    mock_client.chat_postMessage.side_effect = SlackApiError("error", mock_response)

    with patch("src.slack_sender.WebClient", return_value=mock_client):
        with pytest.raises(RuntimeError, match="Slack 메시지 발송 실패"):
            send_slack_dm(["x"], "xoxb-real", "U99999", dry_run=False, logger=logger)
