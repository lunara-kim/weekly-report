"""
src/formatter.py

GitLab/Jira 수집 결과를 CLAUDE.md 고정 양식의 한국어 파이프 테이블로 조립한다.
4000자 초과 시 행 단위로 분할한 list[str] 반환.
"""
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

    Args:
        gitlab_items:   collect_week_items() + map_items() 결과 (category 포함)
        jira_result:    collect_jira_items() 결과 {"this_week": [...], "next_week": [...]}
        week_start_kst: Mon 00:00:00 KST (aware datetime)
        week_end_kst:   Thu 23:59:59 KST (aware datetime)

    Returns:
        list[str] — 단일 원소(4000자 이하) 또는 분할된 복수 청크 리스트
    """
    lines: list[str] = []

    # -----------------------------------------------------------------------
    # 금주 섹션 (CLAUDE.md 양식 정확히 준수)
    # -----------------------------------------------------------------------
    this_start = week_start_kst.strftime("%Y.%m.%d")
    this_end = week_end_kst.strftime("%Y.%m.%d")
    lines.append(f"(금주 진행업무 {this_start} ~ {this_end})")
    lines.append("| 구분 | 업무내용 | 상태 | 완료일자 | 담당자 |")
    # 주의: 구분자 행(|---|) 없음 — CLAUDE.md 예시에 없음

    # GitLab 항목: 상태는 "완료" 고정
    for item in gitlab_items:
        category = item.get("category", "기타")
        title = item.get("title", "")
        date_cell = _fmt_date_cell(item.get("date_kst"))
        lines.append(f"| {category} | {title} | 완료 | {date_cell} | {ASSIGNEE} |")

    # Jira this_week 항목: status 필드 그대로 사용
    for item in jira_result.get("this_week", []):
        category = item.get("key", "").split("-")[0] if item.get("key") else ""
        title = item.get("title", "")
        status = item.get("status", "")
        date_cell = _fmt_date_cell(item.get("date_kst"))
        lines.append(f"| {category} | {title} | {status} | {date_cell} | {ASSIGNEE} |")

    lines.append("")  # 금주/차주 구분 빈 줄

    # -----------------------------------------------------------------------
    # 차주 섹션
    # -----------------------------------------------------------------------
    next_start = week_start_kst + timedelta(weeks=1)
    next_end = week_end_kst + timedelta(weeks=1)
    lines.append(f"(차주 진행업무 {next_start.strftime('%Y.%m.%d')} ~ {next_end.strftime('%Y.%m.%d')})")
    lines.append("| 구분 | 업무내용 | 상태 | 완료일자 | 담당자 |")

    next_week = jira_result.get("next_week", [])
    if not next_week:
        # 차주 항목 없으면 빈 행
        lines.append("|  |  |  |  |  |")
    else:
        for item in next_week:
            category = item.get("key", "").split("-")[0] if item.get("key") else ""
            title = item.get("title", "")
            raw_status = item.get("raw_status", "")
            # 차주 상태 결정: raw_status="업무등록" → "예정", 그 외는 status 그대로
            if raw_status == "업무등록":
                status = "예정"
            else:
                status = item.get("status", "예정")
            date_cell = _fmt_date_cell(item.get("date_kst"))
            lines.append(f"| {category} | {title} | {status} | {date_cell} | {ASSIGNEE} |")

    report = "\n".join(lines)
    return _split_chunks(report, SLACK_CHAR_LIMIT)


def _fmt_date_cell(dt: datetime | None) -> str:
    """datetime | None -> 'M월 D일' 또는 '' """
    if dt is None:
        return ""
    return f"{dt.month}월 {dt.day}일"


def _split_chunks(text: str, limit: int = SLACK_CHAR_LIMIT) -> list[str]:
    """행 단위 분할. 단일 청크이면 단일 원소 리스트 반환."""
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for line in text.splitlines(keepends=True):
        if current_len + len(line) > limit and current:
            chunks.append("".join(current))
            current, current_len = [], 0
        current.append(line)
        current_len += len(line)
    if current:
        chunks.append("".join(current))
    return chunks
