"""
tests/test_formatter.py

TDD RED 단계: src/formatter.py의 format_report() 함수에 대한 실패 테스트.

테스트 케이스:
  Test 1: 기본 렌더링 — 금주 GitLab 항목 2건, 헤더, 담당자, 완료 상태
  Test 2: 차주 항목 없으면 빈 행 출력
  Test 3: next_week raw_status="업무등록" → 상태 "예정"
  Test 4: next_week raw_status="개발중" → 상태 "진행중"
  Test 5: Jira this_week key="STONE-42" → 구분 컬럼 "STONE"
  Test 6: date_kst=None → 완료일자 셀 빈 문자열
  Test 7: date_kst=datetime(2026, 4, 21) → "4월 21일"
  Test 8: 총 문자수 4000자 이하 → len(result) == 1
  Test 9: 총 문자수 4000자 초과(big_items 25건) → len(result) > 1, 각 청크 len <= 4000
  Test 10: 차주 날짜 헤더 = 금주 +7일
"""
import pytest
from datetime import datetime
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")


@pytest.fixture
def week_start():
    return datetime(2026, 4, 20, 0, 0, 0, tzinfo=KST)


@pytest.fixture
def week_end():
    return datetime(2026, 4, 23, 23, 59, 59, tzinfo=KST)


@pytest.fixture
def gitlab_2items():
    return [
        {
            "type": "mr",
            "title": "feat: player",
            "category": "StoneFM",
            "date_kst": datetime(2026, 4, 21, tzinfo=KST),
        },
        {
            "type": "commit",
            "title": "fix: tz bug",
            "category": "날씨정보(한줄날씨)",
            "date_kst": datetime(2026, 4, 22, tzinfo=KST),
        },
    ]


@pytest.fixture
def jira_basic():
    return {
        "this_week": [
            {
                "type": "jira",
                "key": "STONE-42",
                "title": "Jira 진행중",
                "status": "진행중",
                "date_kst": None,
                "raw_status": "개발중",
            },
        ],
        "next_week": [
            {
                "type": "jira",
                "key": "WX-7",
                "title": "Jira 예정",
                "status": "진행중",
                "date_kst": None,
                "raw_status": "업무등록",
            },
        ],
    }


@pytest.fixture
def jira_empty():
    return {"this_week": [], "next_week": []}


# -------------------------------------------------------------------
# Test 1: 기본 렌더링 검증
# -------------------------------------------------------------------

def test_basic_rendering(gitlab_2items, jira_basic, week_start, week_end):
    from src.formatter import format_report

    chunks = format_report(gitlab_2items, jira_basic, week_start, week_end)
    report = chunks[0]

    assert isinstance(chunks, list), "list 반환 실패"
    assert len(chunks) >= 1, "비어있는 리스트"
    assert "(금주 진행업무 2026.04.20 ~ 2026.04.23)" in report, f"금주 헤더 불일치: {report[:200]}"
    assert "| 구분 | 업무내용 | 상태 | 완료일자 | 담당자 |" in report, "테이블 헤더 없음"
    assert report.count("김은혜") >= 4, f"담당자 컬럼 누락 (count={report.count('김은혜')})"
    assert "| StoneFM | feat: player | 완료 | 4월 21일 | 김은혜 |" in report, "GitLab MR 행 불일치"
    assert "|---|" not in report, "구분자 행(|---|) 포함 금지"


# -------------------------------------------------------------------
# Test 2: 차주 항목 없으면 빈 행
# -------------------------------------------------------------------

def test_empty_next_week(gitlab_2items, jira_empty, week_start, week_end):
    from src.formatter import format_report

    chunks = format_report([], jira_empty, week_start, week_end)
    report = chunks[0]
    assert "|  |  |  |  |  |" in report, f"빈 차주 행 없음: {report}"


# -------------------------------------------------------------------
# Test 3: next_week raw_status="업무등록" → 상태 "예정"
# -------------------------------------------------------------------

def test_next_week_status_업무등록(week_start, week_end):
    from src.formatter import format_report

    jira_result = {
        "this_week": [],
        "next_week": [
            {
                "type": "jira",
                "key": "WX-7",
                "title": "Jira 예정",
                "status": "진행중",
                "date_kst": None,
                "raw_status": "업무등록",
            }
        ],
    }
    chunks = format_report([], jira_result, week_start, week_end)
    report = chunks[0]
    assert "| WX | Jira 예정 | 예정 |  | 김은혜 |" in report, f"차주 행 상태 예정 불일치: {report}"


# -------------------------------------------------------------------
# Test 4: next_week raw_status="개발중" → 상태 "진행중"
# -------------------------------------------------------------------

def test_next_week_status_개발중(week_start, week_end):
    from src.formatter import format_report

    jira_result = {
        "this_week": [],
        "next_week": [
            {
                "type": "jira",
                "key": "STONE-10",
                "title": "Jira 개발중",
                "status": "진행중",
                "date_kst": None,
                "raw_status": "개발중",
            }
        ],
    }
    chunks = format_report([], jira_result, week_start, week_end)
    report = chunks[0]
    assert "| STONE | Jira 개발중 | 진행중 |  | 김은혜 |" in report, f"차주 행 상태 진행중 불일치: {report}"


# -------------------------------------------------------------------
# Test 5: Jira this_week key="STONE-42" → 구분 컬럼 "STONE"
# -------------------------------------------------------------------

def test_jira_category_key_split(week_start, week_end):
    from src.formatter import format_report

    jira_result = {
        "this_week": [
            {
                "type": "jira",
                "key": "STONE-42",
                "title": "Jira 진행중",
                "status": "진행중",
                "date_kst": None,
                "raw_status": "개발중",
            }
        ],
        "next_week": [],
    }
    chunks = format_report([], jira_result, week_start, week_end)
    report = chunks[0]
    assert "| STONE | Jira 진행중 | 진행중 |  | 김은혜 |" in report, f"Jira this_week 행 불일치: {report}"


# -------------------------------------------------------------------
# Test 6: date_kst=None → 완료일자 빈 문자열
# -------------------------------------------------------------------

def test_date_kst_none(week_start, week_end):
    from src.formatter import format_report

    gitlab_items = [
        {"type": "mr", "title": "feat: x", "category": "StoneFM", "date_kst": None}
    ]
    chunks = format_report(gitlab_items, {"this_week": [], "next_week": []}, week_start, week_end)
    report = chunks[0]
    # 날짜 빈칸: "| StoneFM | feat: x | 완료 |  | 김은혜 |"
    assert "| StoneFM | feat: x | 완료 |  | 김은혜 |" in report, f"date_kst=None 빈칸 불일치: {report}"


# -------------------------------------------------------------------
# Test 7: date_kst=datetime(2026, 4, 21) → "4월 21일"
# -------------------------------------------------------------------

def test_date_kst_formatted(week_start, week_end):
    from src.formatter import format_report

    gitlab_items = [
        {
            "type": "mr",
            "title": "feat: y",
            "category": "StoneFM",
            "date_kst": datetime(2026, 4, 21, tzinfo=KST),
        }
    ]
    chunks = format_report(gitlab_items, {"this_week": [], "next_week": []}, week_start, week_end)
    report = chunks[0]
    assert "4월 21일" in report, f"날짜 형식 불일치: {report}"


# -------------------------------------------------------------------
# Test 8: 총 문자수 4000자 이하 → len(result) == 1
# -------------------------------------------------------------------

def test_no_split_when_short(week_start, week_end):
    from src.formatter import format_report

    chunks = format_report([], {"this_week": [], "next_week": []}, week_start, week_end)
    assert len(chunks) == 1, f"단일 청크 기대, 실제: {len(chunks)}"


# -------------------------------------------------------------------
# Test 9: 4000자 초과 시 분할
# -------------------------------------------------------------------

def test_split_when_over_4000(week_start, week_end):
    from src.formatter import format_report

    big_items = [
        {
            "type": "mr",
            "title": "x" * 200,
            "category": "StoneFM",
            "date_kst": datetime(2026, 4, 21, tzinfo=KST),
        }
        for _ in range(25)
    ]
    chunks = format_report(big_items, {"this_week": [], "next_week": []}, week_start, week_end)
    assert len(chunks) > 1, "4000자 초과 시 분할 기대"
    assert all(len(c) <= 4000 for c in chunks), "4000자 초과 청크 있음"


# -------------------------------------------------------------------
# Test 10: 차주 날짜 헤더 = 금주 +7일
# -------------------------------------------------------------------

def test_next_week_header_plus7(week_start, week_end):
    from src.formatter import format_report

    chunks = format_report([], {"this_week": [], "next_week": []}, week_start, week_end)
    report = chunks[0]
    assert "(차주 진행업무 2026.04.27 ~ 2026.04.30)" in report, f"차주 헤더 날짜 불일치: {report}"
