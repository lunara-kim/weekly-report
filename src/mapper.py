"""
src/mapper.py

config.toml의 category_map.rules 를 사용해 각 수집 아이템의 "구분" 컬럼 값을 결정한다.
- 규칙은 순서대로 평가 (first-match-wins)
- 매칭 대상: item["repo_name"] (= project.path_with_namespace)
- 대소문자 무시 (re.IGNORECASE)
- config.toml 마지막 규칙 pattern=".*" 가 캐치올 역할
"""
import logging
import re
import tomllib
from pathlib import Path

logger = logging.getLogger("weekly_report")

BASE_DIR = Path(__file__).parent.parent
CONFIG_PATH = BASE_DIR / "config.toml"


def classify_item(repo_name: str, rules: list[dict]) -> str:
    """
    repo_name 에 대해 rules 를 순서대로 re.search() 평가하여 첫 매칭 category 를 반환한다.

    Args:
        repo_name: 예) "hecto-dev/stonefm-backend"
        rules:    config.toml 의 category_map.rules —
                  [{"pattern": "stonefm.*", "category": "StoneFM"}, ...]

    Returns:
        category 문자열. 모든 규칙이 매칭 실패해도 안전하게 "기타" 반환
        (config.toml 의 마지막 ".*" 규칙이 캐치올이므로 실제로는 여기까지 오지 않음).
    """
    target = repo_name or ""
    for rule in rules:
        pattern = rule.get("pattern", "")
        if not pattern:
            continue
        if re.search(pattern, target, re.IGNORECASE):
            return rule.get("category", "기타")
    # 규칙 미매칭 — 프로젝트명(마지막 경로 컴포넌트) 그대로 사용
    return target.rsplit("/", 1)[-1] if "/" in target else target or "기타"


def map_items(items: list[dict], rules: list[dict]) -> list[dict]:
    """
    items 리스트의 각 dict 에 'category' 키를 채워 넣는다 (in-place + 동일 리스트 반환).

    Args:
        items: collect_week_items() 가 반환한 dict 리스트. 각 dict 에 'repo_name' 키 필수.
        rules: config.toml 의 category_map.rules

    Returns:
        같은 리스트 (편의상 반환). 각 아이템에 'category' 키가 추가/갱신됨.
    """
    for item in items:
        item["category"] = classify_item(item.get("repo_name", ""), rules)
    logger.info(f"카테고리 분류 완료: {len(items)}건")
    return items


if __name__ == "__main__":
    # 단독 실행: python -m src.mapper
    # config.toml 의 실제 rules 를 로드해 샘플 repo_name 들로 분류 결과 출력
    import sys
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        stream=sys.stdout,
    )

    with open(CONFIG_PATH, "rb") as f:
        cfg = tomllib.load(f)
    rules = cfg["category_map"]["rules"]

    print(f"=== config.toml category_map.rules ({len(rules)}개) ===")
    for i, r in enumerate(rules, 1):
        print(f"  {i}. pattern={r['pattern']!r} -> category={r['category']!r}")

    test_cases = [
        "hecto-dev/stonefm-backend",
        "hecto-dev/stonefm-frontend",
        "hecto-dev/weather-service",
        "hecto-dev/날씨api",
        "hecto-dev/admin-portal",
        "hecto-dev/관리자콘솔",
        "hecto-dev/platform-2.0",
        "hecto-dev/misc-tools",
        "",
    ]
    print("\n=== 분류 결과 ===")
    for repo in test_cases:
        cat = classify_item(repo, rules)
        print(f"  {repo!r:40s} -> {cat}")

    # map_items 통합 검증
    sample_items = [
        {"type": "mr",     "repo_name": "hecto-dev/stonefm-backend", "title": "feat: add player"},
        {"type": "commit", "repo_name": "hecto-dev/weather-api",     "title": "fix: tz bug"},
        {"type": "mr",     "repo_name": "hecto-dev/misc-tools",      "title": "chore: cleanup"},
    ]
    map_items(sample_items, rules)
    print("\n=== map_items() 결과 ===")
    for it in sample_items:
        print(f"  [{it['type']}] {it['repo_name']} -> category={it['category']!r}")
