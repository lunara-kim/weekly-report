"""
src/gitlab_client.py

GitLab 그룹 전체(서브그룹 포함)에서 이번 주 머지된 MR과 독립 커밋을 수집한다.
- Mon–Thu KST 경계
- author_emails client-side 필터 (Pitfall 1)
- MR SHA 추적으로 MR-커밋 중복 제거 (D-03)
- GitLab 18.6+ 자동 감지 (D-06)
- PAT 만료 30일 이내 경고 (Pitfall 13)
"""
import logging
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import gitlab
import gitlab.exceptions

logger = logging.getLogger("weekly_report")

KST = ZoneInfo("Asia/Seoul")
UTC = ZoneInfo("UTC")

BASE_DIR = Path(__file__).parent.parent
CONFIG_PATH = BASE_DIR / "config.toml"


def get_week_boundaries_kst() -> tuple[datetime, datetime, datetime, datetime]:
    """
    Mon 00:00:00 KST ~ Thu 23:59:59 KST (월~목 4일 범위, CLAUDE.md Project 규칙).
    Returns: (week_start_kst, week_end_kst, week_start_utc, week_end_utc)
    """
    now_kst = datetime.now(tz=KST)
    monday_kst = now_kst - timedelta(days=now_kst.weekday())
    week_start_kst = monday_kst.replace(hour=0, minute=0, second=0, microsecond=0)
    week_end_kst = week_start_kst + timedelta(days=3, hours=23, minutes=59, seconds=59)
    return week_start_kst, week_end_kst, week_start_kst.astimezone(UTC), week_end_kst.astimezone(UTC)


def _supports_merged_after(gl_client: gitlab.Gitlab) -> bool:
    """GitLab 18.6+ 이면 True. 실패 시 False (client-side fallback)."""
    try:
        version_str, _ = gl_client.version()
        clean = version_str.split("-")[0]
        parts = clean.split(".")
        major, minor = int(parts[0]), int(parts[1])
        logger.info(f"GitLab 버전 감지: {version_str} (merged_after 지원={(major, minor) >= (18, 6)})")
        return (major, minor) >= (18, 6)
    except Exception as e:
        logger.warning(f"GitLab 버전 감지 실패, fallback 경로 사용: {e}")
        return False


def _check_pat_expiry(gl_client: gitlab.Gitlab, warn_days: int = 30) -> None:
    """PAT 만료 30일 이내면 경고 로그. 만료된 경우 error 로그 (실행은 계속)."""
    try:
        token_info = gl_client.personal_access_tokens.get("self")
        expires_at = getattr(token_info, "expires_at", None)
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
        logger.error("GitLab PAT 인증 실패 - 토큰이 유효한지 확인하세요.")
        raise
    except Exception as e:
        logger.warning(f"PAT 만료 확인 실패 (무시): {e}")


def _format_kst_date(utc_iso: str) -> str:
    """UTC ISO 8601 문자열 → 'M월 D일' (KST). Windows 호환: f-string 방식 사용."""
    dt_utc = datetime.fromisoformat(utc_iso.replace("Z", "+00:00"))
    dt_kst = dt_utc.astimezone(KST)
    return f"{dt_kst.month}월 {dt_kst.day}일"


def _to_kst_datetime(utc_iso: str) -> datetime:
    """UTC ISO 8601 문자열 → KST aware datetime."""
    return datetime.fromisoformat(utc_iso.replace("Z", "+00:00")).astimezone(KST)


def _collect_mrs_for_project(
    project,
    author_emails: set[str],
    author_usernames: set[str],
    week_start_kst: datetime,
    week_end_kst: datetime,
    week_start_utc: datetime,
    week_end_utc: datetime,
    use_merged_after: bool,
    seen_commit_shas: set[str],
) -> list[dict]:
    """
    단일 Project의 머지된 MR을 수집한다.
    - state="merged" 고정
    - 18.6+: merged_after/merged_before 서버사이드
    - 미지원: updated_after 14일 window 후 client-side merged_at 필터
    - author 필터: email 우선, 없으면 username으로 확인, 둘 다 없으면 제외 (보수적)
    - MR 커밋 SHA를 seen_commit_shas에 추가 (D-03)
    """
    list_kwargs: dict = {"state": "merged", "per_page": 100, "get_all": True}
    if use_merged_after:
        list_kwargs["merged_after"] = week_start_utc.isoformat()
        list_kwargs["merged_before"] = week_end_utc.isoformat()
    else:
        list_kwargs["updated_after"] = (week_start_utc - timedelta(days=14)).isoformat()

    mrs_raw = project.mergerequests.list(**list_kwargs)

    # dedup by iid (Pitfall 15)
    seen_iids: set[int] = set()
    items: list[dict] = []

    for mr in mrs_raw:
        if mr.iid in seen_iids:
            continue
        seen_iids.add(mr.iid)

        # client-side merged_at 필터 — 서버사이드 파라미터 사용 여부와 무관하게 항상 수행 (Pitfall 5)
        if not mr.merged_at:
            continue
        merged_kst = _to_kst_datetime(mr.merged_at)
        if not (week_start_kst <= merged_kst <= week_end_kst):
            continue

        # author 필터: email 우선, 없으면 username, 둘 다 없으면 제외
        author = mr.author or {}
        author_email = (author.get("email") or "").lower()
        author_username = (author.get("username") or "").lower()
        if author_email:
            if author_email not in author_emails:
                continue
        elif author_username:
            if author_username not in author_usernames:
                continue
        else:
            continue  # 작성자 식별 불가 → 제외

        # MR 커밋 SHA 수집 (D-03) — lazy=True 로 추가 GET 절약
        try:
            mr_full = project.mergerequests.get(mr.iid, lazy=True)
            for c in mr_full.commits():
                seen_commit_shas.add(c.id)
        except Exception as e:
            logger.warning(f"MR {project.path_with_namespace}!{mr.iid} 커밋 목록 조회 실패: {e}")

        items.append({
            "type": "mr",
            "title": mr.title,  # D-02: 전처리 없음
            "repo_name": project.path_with_namespace,
            "date_kst": merged_kst,
            "project_id": project.id,
            "branch": mr.source_branch or "",
            "sha": mr.sha or "",
            "web_url": mr.web_url,
            "iid": mr.iid,
        })

    return items


def _collect_commits_for_project(
    project,
    author_emails: set[str],
    week_start_kst: datetime,
    week_end_kst: datetime,
    week_start_utc: datetime,
    week_end_utc: datetime,
    seen_commit_shas: set[str],
) -> list[dict]:
    """
    단일 Project에서 독립 커밋(= seen_commit_shas에 없는 커밋)만 수집한다.
    - since/until: committed_date 기준, 양쪽 9시간 버퍼 (Pitfall 10)
    - 모든 브랜치 검색: all=True
    - client-side 필터: authored_date in [week_start_kst, week_end_kst] + author_email in author_emails
    - seen_commit_shas 제외 (D-03)
    """
    commits_raw = project.commits.list(
        since=(week_start_utc - timedelta(hours=9)).isoformat(),
        until=(week_end_utc + timedelta(hours=9)).isoformat(),
        per_page=100,
        get_all=True,
        all=True,  # 모든 브랜치
    )

    # dedup by SHA (Pitfall 15)
    seen_local: set[str] = set()
    items: list[dict] = []

    for c in commits_raw:
        if c.id in seen_local:
            continue
        seen_local.add(c.id)

        # MR에 포함된 커밋 제외
        if c.id in seen_commit_shas:
            continue

        # authored_date 기준 client-side 필터
        authored_date_str = getattr(c, "authored_date", None)
        if not authored_date_str:
            continue
        authored_kst = _to_kst_datetime(authored_date_str)
        if not (week_start_kst <= authored_kst <= week_end_kst):
            continue

        # author_email client-side 필터 (Pitfall 1)
        author_email = (getattr(c, "author_email", "") or "").lower()
        if author_email not in author_emails:
            continue

        items.append({
            "type": "commit",
            "title": c.title,  # D-02: 첫 줄 그대로 (GitLab이 이미 분리해줌)
            "repo_name": project.path_with_namespace,
            "date_kst": _to_kst_datetime(c.committed_date),  # D-04: 독립 커밋은 committed_date
            "project_id": project.id,
            "branch": "",
            "sha": c.id,
            "web_url": getattr(c, "web_url", ""),
        })

    return items


def collect_week_items(
    config: dict,
    pat: str,
    week_start_kst: datetime,
    week_end_kst: datetime,
) -> list[dict]:
    """
    이번 주(월~목 KST)의 머지 MR + 독립 커밋을 그룹 전체에서 수집한다.

    Args:
        config: tomllib.load()된 config.toml dict 전체
        pat: GitLab Personal Access Token
        week_start_kst: Mon 00:00:00 KST (aware datetime)
        week_end_kst:   Thu 23:59:59 KST (aware datetime)

    Returns:
        list[dict] — 각 dict 키: type, title, repo_name, date_kst(datetime), project_id, branch, sha, web_url
        category 필드는 비어 있음 (mapper.py가 채움).

    Side effects:
        - gl.auth() 수행
        - PAT 만료 30일 이내 경고 로그
        - 버전 감지 로그
        - 프로젝트/MR/커밋 건수 로그
    """
    server_url = config["gitlab"]["server_url"]
    group_path = config["gitlab"]["group_path"]
    author_emails = {e.lower() for e in config["gitlab"]["author_emails"]}

    # UTC 경계 재계산 (caller가 KST 경계만 넘겼으므로)
    week_start_utc = week_start_kst.astimezone(UTC)
    week_end_utc = week_end_kst.astimezone(UTC)

    logger.info(
        f"GitLab 수집 시작: server={server_url}, group={group_path}, "
        f"KST window=[{week_start_kst.isoformat()} ~ {week_end_kst.isoformat()}], "
        f"UTC window=[{week_start_utc.isoformat()} ~ {week_end_utc.isoformat()}]"
    )

    gl_client = gitlab.Gitlab(server_url, private_token=pat)
    gl_client.auth()
    _check_pat_expiry(gl_client)
    use_merged_after = _supports_merged_after(gl_client)

    # 인증된 사용자 username 추출 → MR author username 필터에 사용
    current_username = (getattr(gl_client.user, "username", None) or "").lower()
    author_usernames = {current_username} if current_username else set()
    if current_username:
        logger.info(f"GitLab 인증 사용자: {current_username}")

    # Group → Projects (GroupProject → Project 변환 필수)
    group = gl_client.groups.get(group_path)
    group_projects = group.projects.list(include_subgroups=True, get_all=True)
    logger.info(f"그룹 '{group_path}' 하위 프로젝트 수 (서브그룹 포함): {len(group_projects)}")

    all_items: list[dict] = []
    seen_commit_shas: set[str] = set()

    # 1단계: 모든 프로젝트의 MR 수집 → SHA set 완성
    for gp in group_projects:
        try:
            project = gl_client.projects.get(gp.id, lazy=False)
            mr_items = _collect_mrs_for_project(
                project, author_emails, author_usernames,
                week_start_kst, week_end_kst, week_start_utc, week_end_utc,
                use_merged_after, seen_commit_shas,
            )
            if mr_items:
                logger.info(f"  [{project.path_with_namespace}] MR {len(mr_items)}건")
            all_items.extend(mr_items)
        except gitlab.exceptions.GitlabGetError as e:
            logger.warning(f"프로젝트 {gp.id} MR 조회 실패 (skip): {e}")

    # 2단계: 모든 프로젝트의 독립 커밋 수집 (seen_commit_shas 제외)
    for gp in group_projects:
        try:
            project = gl_client.projects.get(gp.id, lazy=False)
            commit_items = _collect_commits_for_project(
                project, author_emails,
                week_start_kst, week_end_kst, week_start_utc, week_end_utc,
                seen_commit_shas,
            )
            if commit_items:
                logger.info(f"  [{project.path_with_namespace}] 독립 커밋 {len(commit_items)}건")
            all_items.extend(commit_items)
        except gitlab.exceptions.GitlabGetError as e:
            logger.warning(f"프로젝트 {gp.id} 커밋 조회 실패 (skip): {e}")

    logger.info(f"GitLab 수집 완료: 총 {len(all_items)}건 (MR+독립 커밋)")
    return all_items


if __name__ == "__main__":
    # 단독 실행: python -m src.gitlab_client
    # keyring에서 PAT 조회 → 이번 주 수집 → 콘솔 출력
    import sys
    import tomllib

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        stream=sys.stdout,
    )
    from src.credentials import get_credential

    with open(CONFIG_PATH, "rb") as f:
        cfg = tomllib.load(f)

    pat = get_credential("weekly-report-gitlab", "pat")
    if not pat:
        print("ERROR: keyring에 weekly-report-gitlab/pat 가 없습니다. main.py를 먼저 실행하세요.")
        sys.exit(1)

    ws_kst, we_kst, ws_utc, we_utc = get_week_boundaries_kst()
    print(f"KST window: {ws_kst.isoformat()} ~ {we_kst.isoformat()}")
    print(f"UTC window: {ws_utc.isoformat()} ~ {we_utc.isoformat()}")

    items = collect_week_items(cfg, pat, ws_kst, we_kst)
    print(f"\n=== 수집 결과: {len(items)}건 ===")
    for it in items:
        date_str = f"{it['date_kst'].month}월 {it['date_kst'].day}일"
        print(f"  [{it['type']}] {date_str} | {it['repo_name']} | {it['title']}")
