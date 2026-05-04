"""
main.py — 주간보고 자동화 오케스트레이터

실행: python main.py [--dry-run]

Phase 1: 자격증명 로드 + 설정 파일 파싱
Phase 2~5: 구현 예정 (각 Phase에서 추가됨)
"""
import argparse
import logging
import sys
import tomllib
from pathlib import Path

from src.credentials import ensure_credentials, ensure_config_gitlab
from src.formatter import format_report
from src.gitlab_client import collect_week_items, get_week_boundaries_kst
from src.jira_client import collect_jira_items
from src.mapper import map_items
from src.slack_sender import send_slack_dm

# --- 경로 상수 (절대경로, Anti-Pattern 3 방지) ---
BASE_DIR = Path(__file__).parent
CONFIG_PATH = BASE_DIR / "config.toml"
LOG_PATH = BASE_DIR / "run.log"


def setup_logging() -> logging.Logger:
    """run.log (append) + 콘솔 동시 출력 로거 초기화."""
    logger = logging.getLogger("weekly_report")
    logger.setLevel(logging.INFO)

    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

    # 파일 핸들러 — append 방식 (D-08), cp949로 한글 깨짐 방지 (Windows 로컬 도구)
    fh = logging.FileHandler(LOG_PATH, mode="a", encoding="cp949")
    fh.setFormatter(formatter)
    logger.addHandler(fh)

    # 콘솔 핸들러
    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(formatter)
    logger.addHandler(ch)

    return logger


def main() -> int:
    """
    오케스트레이터 진입점.
    Returns:
        0 — 성공
        1 — 오류 (예외 발생)
    """
    logger = setup_logging()
    logger.info("=== 주간보고 자동화 시작 ===")

    # --dry-run 플래그 파싱
    parser = argparse.ArgumentParser(description="주간보고 자동화")
    parser.add_argument("--dry-run", action="store_true",
                        help="Slack 발송 없이 콘솔에 보고서 출력만")
    args = parser.parse_args()

    if args.dry_run:
        logger.info("DRY-RUN 모드: Slack 발송 생략")

    try:
        # 설정 파일 로드
        logger.info(f"설정 파일 로드: {CONFIG_PATH}")
        with open(CONFIG_PATH, "rb") as f:
            config = tomllib.load(f)
        logger.info("설정 파일 로드 완료")

        # GitLab 서버 설정 확인 / 프롬프트 (플레이스홀더 감지 시 최초 1회)
        config = ensure_config_gitlab(CONFIG_PATH, config)

        # 자격증명 확인 / 프롬프트 (D-03, D-04)
        logger.info("자격증명 확인 중...")
        creds = ensure_credentials()
        logger.info("자격증명 준비 완료")

        week_start_kst, week_end_kst, week_start_utc, week_end_utc = get_week_boundaries_kst()
        logger.info(
            f"주차 범위(KST): {week_start_kst.isoformat()} ~ {week_end_kst.isoformat()}"
        )

        gitlab_items = collect_week_items(
            config=config,
            pat=creds["gitlab_pat"],
            week_start_kst=week_start_kst,
            week_end_kst=week_end_kst,
        )
        logger.info(f"GitLab 항목 수집: {len(gitlab_items)}건")

        # 카테고리 분류 (Plan 02-02)
        map_items(gitlab_items, config["category_map"]["rules"])
        logger.info(f"카테고리 분류 완료: {len(gitlab_items)}건")

        # Phase 3: Jira 데이터 수집
        jira_result = collect_jira_items(
            config=config,
            jira_email=creds["jira_email"],
            jira_token=creds["jira_token"],
            week_start_kst=week_start_kst,
            week_end_kst=week_end_kst,
        )
        logger.info(
            f"Jira 항목 수집: 금주 {len(jira_result['this_week'])}건, "
            f"차주 {len(jira_result['next_week'])}건"
        )

        chunks = format_report(gitlab_items, jira_result, week_start_kst, week_end_kst)
        logger.info(f"보고서 생성: {len(chunks)}개 청크, 총 {sum(len(c) for c in chunks)}자")
        send_slack_dm(
            chunks=chunks,
            bot_token=creds["slack_bot_token"],
            self_user_id=config["slack"]["self_user_id"],
            dry_run=args.dry_run,
            logger=logger,
        )

        logger.info("=== 주간보고 자동화 완료 ===")
        return 0

    except KeyboardInterrupt:
        logger.warning("사용자가 실행을 중단했습니다.")
        return 1
    except Exception as e:
        logger.error(f"오류 발생: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
