"""
src/jira_client.py

Jira Cloud에서 금주(완료+진행중) 이슈와 차주(예정) 이슈를 수집한다.
- accountId 기반 assignee 필터 (Cloud 2019-04-29 이후 display name 폐기 대응)
- enhanced_search_issues(maxResults=0) — nextPageToken 루프 자동 처리 (Pitfall 4 대응)
- KST datetime 직접 JQL 주입 — startOfWeek() 등 JQL 상대 함수 사용 금지 (Pitfall 3 대응)
- resolutiondate 클라이언트 사이드 재확인 (Pitfall C: 계정 timezone 불일치 방어)
- Jira Cloud 전용 (enhanced_search_issues는 @cloud_api 데코레이터로 보호됨)
"""
import logging
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from jira import JIRA
from jira.exceptions import JIRAError

logger = logging.getLogger("weekly_report")

KST = ZoneInfo("Asia/Seoul")

BASE_DIR = Path(__file__).parent.parent
CONFIG_PATH = BASE_DIR / "config.toml"


# ---------------------------------------------------------------------------
# 내부 헬퍼
# ---------------------------------------------------------------------------


def _build_status_map(jira_status_map: dict) -> dict[str, str]:
    """
    config.toml [jira_status_map] 역방향 조회 맵 구성.

    config.toml 예시:
        "진행중" = ["진행중", "개발중", "In Progress", "업무등록"]
        "완료" = ["완료", "Done", "Resolved", "Closed"]

    반환값 예시:
        {"진행중": "진행중", "개발중": "진행중", "In Progress": "진행중",
         "완료": "완료", "Done": "완료", ...}
    """
    reverse: dict[str, str] = {}
    for report_status, jira_statuses in jira_status_map.items():
        for s in jira_statuses:
            reverse[s] = report_status
    return reverse


def _parse_resolutiondate(raw: str | None) -> datetime | None:
    """
    Jira Cloud resolutiondate 문자열 → KST aware datetime.
    None 이면 None 반환.

    Jira Cloud 반환 형식 예: "2026-04-20T09:00:00.000+0900"
    Python 3.12에서 fromisoformat은 "+0900" 형식 처리 가능하나,
    방어적으로 "+0900" → "+09:00" 변환 포함.
    """
    if not raw:
        return None
    try:
        # Jira Cloud: "2026-04-20T09:00:00.000+0900" → +0900 정규화
        normalized = raw
        # ".000" 밀리초 제거 후 "+0900" 형식 표준화
        if "." in normalized:
            normalized = normalized.split(".")[0] + normalized[normalized.rfind("+"):]
        # "+0900" → "+09:00" (콜론 없는 형식 대응)
        if len(normalized) > 6 and normalized[-5] in ("+", "-") and ":" not in normalized[-5:]:
            normalized = normalized[:-2] + ":" + normalized[-2:]
        dt = datetime.fromisoformat(normalized)
        return dt.astimezone(KST)
    except (ValueError, IndexError) as e:
        logger.warning(f"resolutiondate 파싱 실패 (fallback 사용): '{raw}' - {e}")
        try:
            # fallback: 날짜 부분만 파싱
            date_part = raw[:10]
            return datetime.fromisoformat(date_part).replace(tzinfo=KST)
        except ValueError:
            logger.error(f"resolutiondate 파싱 완전 실패, None 반환: '{raw}'")
            return None


def _issue_to_dict(issue, status_map: dict[str, str]) -> dict:
    """
    Jira Issue Resource → Phase 4 포맷터가 소비할 dict.

    반환 스키마:
        type:       "jira"
        key:        str        — "STONE-123" (디버깅용)
        title:      str        — summary 그대로 (D-03: 전처리 없음)
        status:     str        — "진행중" | "완료" | "기타" (CLASS-02)
        date_kst:   datetime | None  — KST aware datetime (완료일자, 없으면 None)
        raw_status: str        — Jira 원본 상태명 (로깅/디버깅용)
    """
    raw_status = issue.fields.status.name
    report_status = status_map.get(raw_status, "기타")

    raw_resdate = getattr(issue.fields, "resolutiondate", None)
    resolution_kst = _parse_resolutiondate(raw_resdate)

    return {
        "type": "jira",
        "key": issue.key,
        "title": issue.fields.summary,   # D-03: 전처리 없음
        "status": report_status,
        "date_kst": resolution_kst,
        "raw_status": raw_status,
    }


def _get_account_id(jira_client: JIRA, email: str) -> str:
    """
    myself()로 로그인 계정의 accountId를 직접 조회.
    search_users()는 Jira Cloud 개인정보 설정에 따라 차단될 수 있으므로 사용하지 않음.
    """
    try:
        myself = jira_client.myself()
        account_id = myself["accountId"]
        logger.info(f"Jira accountId 확인: {account_id} (email={email})")
        return account_id
    except Exception as e:
        raise RuntimeError(f"Jira accountId 조회 실패: {e}") from e


def _check_account_timezone(jira_client: JIRA) -> None:
    """
    Jira 계정 timezone이 KST(Asia/Seoul)인지 확인.
    KST가 아니면 경고 로그 (실행은 계속 — resolutiondate 필터가 어긋날 수 있음).
    RESEARCH.md Open Question 1 대응.
    """
    try:
        myself = jira_client.myself()
        tz = myself.get("timeZone", "")
        if tz == "Asia/Seoul":
            logger.info(f"Jira 계정 timezone 확인: {tz} (KST - 정상)")
        else:
            logger.warning(
                f"Jira 계정 timezone이 KST가 아닙니다: '{tz}'. "
                "resolutiondate JQL 필터가 9시간 어긋날 수 있습니다. "
                "Jira 프로필에서 timezone을 Asia/Seoul로 변경하세요."
            )
    except Exception as e:
        logger.warning(f"Jira 계정 timezone 확인 실패 (무시): {e}")


def _build_project_clause(config: dict) -> str:
    """
    config.toml의 project_keys가 있으면 'AND project IN ("A", "B")' 절 반환.
    빈 배열이면 빈 문자열 반환.
    """
    project_keys = config["jira"].get("project_keys", [])
    if not project_keys:
        return ""
    keys_jql = '", "'.join(project_keys)
    return f'AND project IN ("{keys_jql}") '


def _build_assignee_clause(account_id: str, dev_assignee_field: str | None) -> str:
    """
    'assignee = X' 또는 (개발담당 필드가 설정되어 있으면)
    '(assignee = X OR cf[10148] = X)' 절 반환.

    WST2 워크플로우는 assignee 외에 '개발담당' 커스텀필드가 실제 작업자를
    가리키는 경우가 많으므로 OR로 통합 조회한다.

    dev_assignee_field 형식:
      - "customfield_10148" → JQL의 'cf[10148]'로 변환
      - "cf[10148]" → 그대로 사용
      - 그 외 (예: '"개발담당"') → 그대로 사용
    """
    if not dev_assignee_field:
        return f'assignee = "{account_id}"'

    # customfield_NNNNN → cf[NNNNN] 정규화 (JQL 표준 표기)
    field_expr = dev_assignee_field
    if field_expr.startswith("customfield_"):
        field_expr = f"cf[{field_expr.removeprefix('customfield_')}]"

    return f'(assignee = "{account_id}" OR {field_expr} = "{account_id}")'


def _fetch_resolved_issues(
    jira_client: JIRA,
    assignee_clause: str,
    week_start_kst: datetime,
    week_end_kst: datetime,
    done_statuses: list[str],
    status_map: dict[str, str],
    project_clause: str,
) -> list[dict]:
    """
    금주 완료 이슈 수집.
    JQL: (assignee = X OR 개발담당 = X) AND resolutiondate in [week] AND status IN (완료)
    클라이언트 사이드 날짜 재확인 포함 (Pitfall C 방어).
    """
    if not done_statuses:
        logger.info("완료 상태 목록이 비어 있음 - 완료 이슈 조회 건너뜀")
        return []

    # JQL datetime 형식: 'yyyy-MM-dd HH:mm' (timezone offset 미지원)
    jql_start = week_start_kst.strftime("%Y-%m-%d %H:%M")
    jql_end = week_end_kst.strftime("%Y-%m-%d %H:%M")

    statuses_jql = '", "'.join(done_statuses)
    jql = (
        f'{assignee_clause} '
        f'{project_clause}'
        f'AND resolutiondate >= "{jql_start}" '
        f'AND resolutiondate <= "{jql_end}" '
        f'AND status IN ("{statuses_jql}") '
        f'ORDER BY resolutiondate DESC'
    )
    logger.info(f"금주 완료 JQL: {jql}")

    try:
        issues = jira_client.enhanced_search_issues(
            jql_str=jql,
            maxResults=0,   # 0 = 전체 조회 (nextPageToken 루프 자동)
            fields=["summary", "status", "resolutiondate", "assignee"],
        )
    except JIRAError as e:
        logger.error(f"금주 완료 이슈 조회 실패: {e}")
        return []

    if issues is None:
        logger.error(
            "enhanced_search_issues가 None을 반환했습니다. "
            "Jira Cloud 인스턴스인지 확인하세요 (server_url = atlassian.net)."
        )
        return []

    items = []
    for issue in issues:
        d = _issue_to_dict(issue, status_map)
        # 클라이언트 사이드 날짜 재확인 (Pitfall C 방어)
        if d["date_kst"] is not None:
            if not (week_start_kst <= d["date_kst"] <= week_end_kst):
                logger.debug(
                    f"  완료 이슈 {issue.key} resolutiondate={d['date_kst'].isoformat()} "
                    f"이 주 범위 외 - 클라이언트 사이드 필터로 제외"
                )
                continue
        items.append(d)

    logger.info(f"금주 완료 이슈 수집: {len(items)}건")
    return items


def _fetch_inprogress_issues(
    jira_client: JIRA,
    assignee_clause: str,
    excluded_statuses: list[str],
    status_map: dict[str, str],
    project_clause: str,
) -> list[dict]:
    """
    현재 진행중 이슈 수집 (날짜 필터 없음 — D-02).

    정의: 본인이 담당자(assignee) 또는 개발담당으로 걸려 있는 이슈 중
          이미 완료되었거나 차주에서 처리될 status를 제외한 모든 이슈.

    JQL: (assignee = X OR 개발담당 = X) AND status NOT IN (제외 status들)

    excluded_statuses 예: ["개발완료", "작업 완료", "업무완료", "업무등록"]
      - 완료 status (이미 끝난 이슈)
      - 업무등록 (차주 예정 쿼리에서 처리)
    """
    if not excluded_statuses:
        logger.warning("진행중 제외 status 목록이 비어 있음 - 모든 이슈가 진행중에 포함됨")

    statuses_jql = '", "'.join(excluded_statuses) if excluded_statuses else ""
    not_in_clause = f'AND status NOT IN ("{statuses_jql}") ' if excluded_statuses else ""

    jql = (
        f'{assignee_clause} '
        f'{project_clause}'
        f'{not_in_clause}'
        f'ORDER BY updated DESC'
    )
    logger.info(f"진행중 이슈 JQL: {jql}")

    try:
        issues = jira_client.enhanced_search_issues(
            jql_str=jql,
            maxResults=0,
            fields=["summary", "status", "resolutiondate", "assignee"],
        )
    except JIRAError as e:
        logger.error(f"진행중 이슈 조회 실패: {e}")
        return []

    if issues is None:
        logger.error("enhanced_search_issues가 None을 반환했습니다 (진행중 쿼리).")
        return []

    # status_map에 매핑되지 않은 status (예: "기획", "QA")는 "진행중"으로 강제 라벨링
    # (NOT IN 쿼리이므로 status_map 정의에 없는 진행 단계 status도 모두 포함될 수 있음)
    items = []
    for issue in issues:
        d = _issue_to_dict(issue, status_map)
        if d["status"] == "기타":
            d["status"] = "진행중"
        items.append(d)
    logger.info(f"진행중 이슈 수집: {len(items)}건")
    return items


def _fetch_next_week_issues(
    jira_client: JIRA,
    assignee_clause: str,
    next_week_statuses: list[str],
    status_map: dict[str, str],
    project_clause: str,
) -> list[dict]:
    """
    차주 예정 이슈 수집 (D-04).
    JQL: (assignee = X OR 개발담당 = X) AND status IN (업무등록 등)
    due date 조건 없음 — due date가 없는 이슈도 포함.
    """
    if not next_week_statuses:
        logger.info("차주 상태 목록이 비어 있음 - 차주 이슈 조회 건너뜀")
        return []

    statuses_jql = '", "'.join(next_week_statuses)
    jql = (
        f'{assignee_clause} '
        f'{project_clause}'
        f'AND status IN ("{statuses_jql}") '
        f'ORDER BY updated DESC'
    )
    logger.info(f"차주 예정 JQL: {jql}")

    try:
        issues = jira_client.enhanced_search_issues(
            jql_str=jql,
            maxResults=0,
            fields=["summary", "status", "resolutiondate", "assignee"],
        )
    except JIRAError as e:
        logger.error(f"차주 이슈 조회 실패: {e}")
        return []

    if issues is None:
        logger.error("enhanced_search_issues가 None을 반환했습니다 (차주 쿼리).")
        return []

    items = [_issue_to_dict(issue, status_map) for issue in issues]
    logger.info(f"차주 예정 이슈 수집: {len(items)}건")
    return items


# ---------------------------------------------------------------------------
# 공개 API
# ---------------------------------------------------------------------------


def collect_jira_items(
    config: dict,
    jira_email: str,
    jira_token: str,
    week_start_kst: datetime,
    week_end_kst: datetime,
) -> dict[str, list[dict]]:
    """
    금주(완료+진행중) 및 차주(예정) Jira 이슈 수집 + 상태 정규화.

    Args:
        config:         tomllib.load()된 config.toml dict 전체
        jira_email:     Jira 계정 이메일 (Basic Auth + accountId 조회)
        jira_token:     Jira API Token (Basic Auth 비밀번호)
        week_start_kst: Mon 00:00:00 KST (aware datetime)
        week_end_kst:   Thu 23:59:59 KST (aware datetime)

    Returns:
        {
          "this_week": list[dict],  # 완료 + 진행중 이슈 (상태 정규화 완료)
          "next_week": list[dict],  # 차주 예정 이슈 (상태 정규화 완료)
        }

        각 dict 키:
          type:       "jira"
          key:        str        — "STONE-123"
          title:      str        — Jira summary 그대로 (D-03)
          status:     str        — "진행중" | "완료" | "기타" (CLASS-02)
          date_kst:   datetime | None  — KST aware (완료일자 또는 None)
          raw_status: str        — Jira 원본 상태명 (디버깅용)

    Side effects:
        - Jira Cloud 인증 수행 (get_server_info=True — deploymentType 자동 감지)
        - 계정 timezone KST 확인 로그
        - accountId 조회 로그
        - 수집 건수 로그
    """
    server_url = config["jira"]["server_url"]

    logger.info(
        f"Jira 수집 시작: server={server_url}, email={jira_email}, "
        f"KST window=[{week_start_kst.isoformat()} ~ {week_end_kst.isoformat()}]"
    )

    # 1. Jira Cloud 클라이언트 초기화 (Pattern 1)
    jira_client = JIRA(
        server=server_url,
        basic_auth=(jira_email, jira_token),
    )

    # Cloud 감지 확인
    if not getattr(jira_client, "_is_cloud", False):
        logger.warning(
            f"Jira 인스턴스가 Cloud로 감지되지 않았습니다 (server_url={server_url}). "
            "enhanced_search_issues가 동작하지 않을 수 있습니다. "
            "server_url이 atlassian.net 형식인지 확인하세요."
        )

    # 2. 계정 timezone 확인 (RESEARCH Open Question 1 대응)
    _check_account_timezone(jira_client)

    # 3. accountId 조회 (Pattern 2)
    account_id = _get_account_id(jira_client, jira_email)

    # 4. 상태 역방향 맵 + 상태 목록 준비
    status_map = _build_status_map(config["jira_status_map"])
    done_statuses: list[str] = config["jira_status_map"].get("완료", [])

    # 차주/제외 status는 [jira] 섹션에서 (워크플로우별 다름)
    jira_cfg = config["jira"]
    next_week_statuses: list[str] = jira_cfg.get("next_week_statuses", ["업무등록"])
    in_progress_excluded: list[str] = jira_cfg.get(
        "in_progress_excluded_statuses",
        done_statuses + next_week_statuses,
    )

    # 5. assignee 절 (assignee = me OR 개발담당 = me) 구성
    dev_field: str | None = jira_cfg.get("dev_assignee_field")
    assignee_clause = _build_assignee_clause(account_id, dev_field)
    logger.info(f"본인 담당 절: {assignee_clause}")

    # 6. project 필터 절 구성
    project_clause = _build_project_clause(config)

    # 7. 금주 완료 이슈 + 진행중 이슈 수집
    this_week: list[dict] = []
    this_week += _fetch_resolved_issues(
        jira_client, assignee_clause,
        week_start_kst, week_end_kst,
        done_statuses, status_map, project_clause,
    )
    this_week += _fetch_inprogress_issues(
        jira_client, assignee_clause,
        in_progress_excluded, status_map, project_clause,
    )

    # 8. 차주 예정 이슈 수집 (D-04, D-05: 진행중 이슈와 중복 허용)
    next_week: list[dict] = _fetch_next_week_issues(
        jira_client, assignee_clause,
        next_week_statuses, status_map, project_clause,
    )

    logger.info(
        f"Jira 수집 완료: 금주 {len(this_week)}건 "
        f"(완료 {sum(1 for i in this_week if i['status'] == '완료')}건 + "
        f"진행중 {sum(1 for i in this_week if i['status'] == '진행중')}건), "
        f"차주 {len(next_week)}건"
    )
    return {"this_week": this_week, "next_week": next_week}


if __name__ == "__main__":
    # 단독 실행: python -m src.jira_client
    # keyring에서 자격증명 조회 → 이번 주 이슈 수집 → 콘솔 출력
    import sys
    import tomllib

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        stream=sys.stdout,
    )

    from src.credentials import get_credential
    from src.gitlab_client import get_week_boundaries_kst

    with open(CONFIG_PATH, "rb") as f:
        cfg = tomllib.load(f)

    token = get_credential("weekly-report-jira", "token")
    email = get_credential("weekly-report-jira", "email")

    if not token or not email:
        print("ERROR: keyring에 weekly-report-jira 자격증명이 없습니다. main.py를 먼저 실행하세요.")
        sys.exit(1)

    ws_kst, we_kst, ws_utc, we_utc = get_week_boundaries_kst()
    print(f"KST window: {ws_kst.isoformat()} ~ {we_kst.isoformat()}")

    result = collect_jira_items(cfg, email, token, ws_kst, we_kst)

    print(f"\n=== 금주 이슈: {len(result['this_week'])}건 ===")
    for it in result["this_week"]:
        date_str = (
            f"{it['date_kst'].month}월 {it['date_kst'].day}일"
            if it["date_kst"] else "날짜없음"
        )
        print(f"  [{it['status']}] {it['key']} | {date_str} | {it['title']}")

    print(f"\n=== 차주 이슈: {len(result['next_week'])}건 ===")
    for it in result["next_week"]:
        print(f"  [{it['status']}] {it['key']} | {it['title']}")
