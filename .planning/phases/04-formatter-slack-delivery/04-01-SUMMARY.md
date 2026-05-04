---
phase: 04-formatter-slack-delivery
plan: "01"
subsystem: formatter
tags:
  - formatter
  - korean-table
  - slack-chunking
  - tdd
dependency_graph:
  requires:
    - "src/gitlab_client.py (collect_week_items + map_items 출력)"
    - "src/jira_client.py (collect_jira_items 출력)"
    - "src/mapper.py (category 필드 추가)"
  provides:
    - "src/formatter.py:format_report()"
  affects:
    - "src/slack_sender.py (04-02에서 list[str] 청크 소비)"
    - "main.py (TODO Phase 4 교체 대상)"
tech_stack:
  added: []
  patterns:
    - "순수 f-string 한국어 파이프 테이블 조립 (tabulate/jinja2 미사용)"
    - "행 단위 4000자 분할 (_split_chunks)"
    - "raw_status 기반 차주 상태 분기"
key_files:
  created:
    - "src/formatter.py"
    - "tests/test_formatter.py"
  modified: []
decisions:
  - "Jira 구분 컬럼 = key.split('-')[0] (예: STONE-42 -> STONE)"
  - "차주 상태: raw_status='업무등록' -> '예정', 그 외 status 필드 그대로"
  - "GitLab 항목 상태 = '완료' 고정 (type 무관)"
  - "외부 라이브러리 없이 순수 Python f-string 사용"
metrics:
  duration: "159 seconds"
  completed_date: "2026-04-24"
  tasks_completed: 1
  files_created: 2
---

# Phase 4 Plan 01: Formatter 구현 Summary

**한 줄 요약:** CLAUDE.md 고정 양식 준수 한국어 파이프 테이블 렌더링 + Slack 4000자 행 단위 분할 (`format_report()`)

## What Was Built

`src/formatter.py` 신규 생성. `format_report(gitlab_items, jira_result, week_start_kst, week_end_kst) -> list[str]` 단일 공개 함수.

보고서 구조:
```
(금주 진행업무 YYYY.MM.DD ~ YYYY.MM.DD)
| 구분 | 업무내용 | 상태 | 완료일자 | 담당자 |
| StoneFM | feat: player | 완료 | 4월 21일 | 김은혜 |
| STONE | Jira 진행중 | 진행중 |  | 김은혜 |

(차주 진행업무 YYYY.MM.DD ~ YYYY.MM.DD)
| 구분 | 업무내용 | 상태 | 완료일자 | 담당자 |
| WX | Jira 예정 | 예정 |  | 김은혜 |
```

## Key Function Signature

```python
def format_report(
    gitlab_items: list[dict],
    jira_result: dict,
    week_start_kst: datetime,
    week_end_kst: datetime,
) -> list[str]:
```

- 반환 타입: `list[str]` — 4000자 이하면 단일 원소, 초과 시 행 단위 분할 복수 청크
- `SLACK_CHAR_LIMIT = 4000` 상수로 분할 임계치 관리

## Key Implementation Decisions

### 1. Jira 구분 컬럼 결정 방식

```python
category = item.get("key", "").split("-")[0] if item.get("key") else ""
# "STONE-42" -> "STONE", "WX-7" -> "WX"
```

Jira 항목에는 `category` 키가 없으므로 (mapper.py를 거치지 않음) `key` 필드의 프로젝트 접두사를 사용.

### 2. 차주 상태 결정 로직 (raw_status 기반 분기)

```python
raw_status = item.get("raw_status", "")
if raw_status == "업무등록":
    status = "예정"
else:
    status = item.get("status", "예정")
```

jira_client.py가 "업무등록"을 "진행중"으로 정규화하지만, 보고서 차주 칸에는 "예정"으로 표시해야 하므로 raw_status를 재확인.

### 3. 빈 차주 행

```python
if not next_week:
    lines.append("|  |  |  |  |  |")
```

차주 Jira 항목이 없을 때 빈 행을 명시 출력 (CLAUDE.md 양식 준수).

### 4. 구분자 행(|---|) 금지

CLAUDE.md 예시에 `|---|` 구분자 행이 없으므로 추가하지 않음.

## TDD Gate Compliance

| Gate | Commit | Status |
|------|--------|--------|
| RED | d65bd88 | 10개 테스트 모두 `ModuleNotFoundError` 실패 확인 |
| GREEN | b991785 | 10/10 테스트 통과 |
| REFACTOR | — | 코드 구조 충분히 명확, 불필요 |

## 04-02 Plan이 참조해야 할 사항

1. **반환 타입:** `format_report()` 는 `list[str]` 반환 — 청크별 순서대로 Slack 발송
2. **SLACK_CHAR_LIMIT = 4000** 상수 — `src.formatter` 에서 import 가능
3. **dry_run 플래그:** 04-02의 `send_slack_dm()` 에서 처리, formatter는 무관
4. **임포트 경로:** `from src.formatter import format_report`

## Deviations from Plan

None — 플랜 정확히 대로 구현. RESEARCH.md Formatter Skeleton 코드 기반으로 차주 상태 분기(raw_status 기반) 추가.

## Threat Surface Scan

| Flag | File | Description |
|------|------|-------------|
| (없음) | src/formatter.py | 보고서는 읽기 전용 Slack 메시지; f-string 조립이므로 injection 없음 |

T-04-03(DoS) 대응: `_split_chunks()`가 4000자 이상 입력을 행 단위 분할로 처리. 단일 행이 4000자를 초과하는 극단적 케이스는 해당 행이 단일 청크로 출력되어 Slack soft limit 초과 가능하나 hard limit(40000자)보다 훨씬 낮은 수준.

## Self-Check: PASSED

- [x] `src/formatter.py` 존재 (112줄, 60줄 이상 요건 충족)
- [x] `tests/test_formatter.py` 존재 (267줄, 10개 테스트)
- [x] `from src.formatter import format_report` ImportError 없음
- [x] 10/10 pytest 테스트 통과
- [x] 플랜 automated 검증 "ALL TESTS PASSED"
- [x] 커밋 d65bd88 (RED), b991785 (GREEN) 존재
