---
phase: 04-formatter-slack-delivery
verified: 2026-04-24T04:59:44Z
status: passed
score: 17/17 must-haves verified
overrides_applied: 0
re_verification: false
human_verification:
  - test: "python main.py --dry-run 실행 (자격증명 준비 완료 환경)"
    expected: "로그에 '(금주 진행업무 2026.MM.DD ~ 2026.MM.DD)' 포함, '[DRY-RUN] 메시지 1/' 포함, Slack 발송 없음, exit code 0"
    why_human: "keyring 자격증명(GitLab PAT, Jira 토큰)이 설치된 로컬 환경에서만 전체 파이프라인 실행 가능 — 자동 검증 불가"
  - test: "config.toml self_user_id='U0XXXXXXX' 상태에서 python main.py 실행"
    expected: "로그에 'self_user_id가 플레이스홀더' 경고 포함, dry-run 모드로 강제 전환되어 보고서 출력, Slack 실제 발송 없음"
    why_human: "플레이스홀더 감지 시 실제 Slack API 미호출 여부를 실제 환경에서 확인 필요"
  - test: "config.toml self_user_id를 실제 Slack Member ID로 교체 후 python main.py 실행"
    expected: "본인 Slack DM에 주간보고 보고서 메시지 수신, conversations_open + chat_postMessage 각 1회 호출 확인"
    why_human: "실제 Slack API 호출 성공 여부는 자동 검증 불가 (외부 서비스 연동)"
---

# Phase 4: Formatter & Slack Delivery 검증 보고서

**Phase 목표:** 수집된 데이터로 회사 주간보고 양식의 한국어 테이블이 생성되고, Slack DM으로 자동 발송된다
**검증 시각:** 2026-04-24T04:59:44Z
**상태:** human_needed
**재검증 여부:** 아니오 (초기 검증)

---

## 목표 달성 여부

### 관찰 가능한 진실 (Observable Truths)

#### Plan 04-01 Must-Haves (FMT-01 ~ FMT-05)

| # | 진실 | 상태 | 근거 |
|---|------|------|------|
| 1 | format_report() 호출 시 CLAUDE.md 고정 양식과 정확히 일치하는 보고서 문자열이 생성된다 | VERIFIED | 플랜 automated 검증 ALL TESTS PASSED, pytest 10/10 통과 |
| 2 | 금주 헤더는 '(금주 진행업무 YYYY.MM.DD ~ YYYY.MM.DD)' 형식이다 | VERIFIED | formatter.py:40 `lines.append(f"(금주 진행업무 {this_start} ~ {this_end})")` |
| 3 | 차주 헤더는 '(차주 진행업무 YYYY.MM.DD ~ YYYY.MM.DD)' 형식이다 (금주 +7일) | VERIFIED | formatter.py:64-66, timedelta(weeks=1) 적용, pytest test_next_week_header_plus7 통과 |
| 4 | 모든 행의 담당자 컬럼 값이 '김은혜'이다 | VERIFIED | formatter.py:11 `ASSIGNEE = "김은혜"`, 전 행에 `{ASSIGNEE}` 사용 |
| 5 | GitLab 항목은 상태 컬럼이 '완료'로 고정된다 | VERIFIED | formatter.py:49 `| {category} | {title} | 완료 | {date_cell} | {ASSIGNEE} |` |
| 6 | Jira this_week 항목은 status 필드 값(진행중/완료)을 그대로 사용한다 | VERIFIED | formatter.py:55 `status = item.get("status", "")` |
| 7 | Jira next_week 항목은 raw_status='업무등록'이면 '예정', 그 외는 status 그대로 사용한다 | VERIFIED | formatter.py:79-82 raw_status 분기 로직 확인, pytest test_next_week_status 통과 |
| 8 | Jira 항목의 구분 컬럼은 key.split('-')[0]으로 채운다 | VERIFIED | formatter.py:53 `item.get("key", "").split("-")[0]` |
| 9 | 차주 항목이 없으면 빈 행 '\|  \|  \|  \|  \|  \|'가 출력된다 | VERIFIED | formatter.py:72 `lines.append("\|  \|  \|  \|  \|  \|")`, pytest test_empty_next_week 통과 |
| 10 | 4000자 초과 시 행 단위로 분할한 list[str]이 반환된다 | VERIFIED | formatter.py:97-112 `_split_chunks()` 구현, pytest test_split_when_over_4000 통과 (2청크) |
| 11 | 4000자 이하 시 단일 원소 list[str]이 반환된다 | VERIFIED | formatter.py:99 `if len(text) <= limit: return [text]`, pytest test_no_split_when_short 통과 |

#### Plan 04-02 Must-Haves (DELIV-01, FMT-05 통합)

| # | 진실 | 상태 | 근거 |
|---|------|------|------|
| 12 | python main.py --dry-run 실행 시 Slack 발송 없이 보고서가 로그로 출력된다 | VERIFIED (코드) | slack_sender.py:64-70 dry_run 분기, pytest test_dry_run_does_not_create_webclient 통과 — 실행 검증 human 필요 |
| 13 | python main.py 실행 시 conversations_open → chat_postMessage 순서로 Slack DM이 발송된다 | VERIFIED (코드) | slack_sender.py:92-103, pytest test_normal_send_calls_conversations_open_once, test_three_chunks_sends_three_messages 통과 |
| 14 | self_user_id가 'U0XXXXXXX' 플레이스홀더이면 경고 로그가 출력되고 dry-run 모드로 강제 전환된다 | VERIFIED | slack_sender.py:75-83, pytest test_placeholder_user_id_logs_warning 통과 |
| 15 | Slack bot 토큰은 keyring.get_password('weekly-report-slack', 'bot-token')으로만 조회된다 | VERIFIED | credentials.py 통해 creds["slack_bot_token"]로 전달, bot_token 로그 미노출 확인 |
| 16 | main.py의 'TODO Phase 4' 주석이 제거되고 formatter + slack_sender 호출로 교체된다 | VERIFIED | main.py에 "TODO Phase 4" 문자열 없음, format_report + send_slack_dm 호출 존재 확인 |
| 17 | 다중 청크 보고서도 순서대로 모두 발송된다 | VERIFIED | slack_sender.py:97-103 for loop, pytest test_three_chunks_sends_three_messages (3회 호출) 통과 |

**점수:** 17/17 진실 검증됨 (자동 검증 기준)

---

### 필수 아티팩트 상태

| 아티팩트 | 기대 | 상태 | 세부 내용 |
|---------|------|------|---------|
| `src/formatter.py` | format_report() 공개 함수, 60줄 이상 | VERIFIED | 112줄, format_report() 정상 export |
| `src/slack_sender.py` | send_slack_dm() 공개 함수, 40줄 이상 | VERIFIED | 103줄, send_slack_dm() 정상 export |
| `main.py` | format_report + send_slack_dm import 및 호출 | VERIFIED | 양쪽 import + 호출 존재, TODO Phase 4 없음 |
| `tests/test_formatter.py` | 10개 테스트 | VERIFIED | 10/10 pytest 통과 |
| `tests/test_slack_sender.py` | 9개 테스트 | VERIFIED | 9/9 pytest 통과 |

---

### 핵심 연결(Key Link) 검증

| From | To | Via | 상태 | 근거 |
|------|----|-----|------|------|
| `main.py:main` | `src/formatter.py:format_report` | `chunks = format_report(gitlab_items, jira_result, week_start_kst, week_end_kst)` | WIRED | main.py:112 직접 확인 |
| `main.py:main` | `src/slack_sender.py:send_slack_dm` | `send_slack_dm(chunks=chunks, bot_token=creds["slack_bot_token"], ...)` | WIRED | main.py:114-120 직접 확인 |
| `src/slack_sender.py:send_slack_dm` | `slack_sdk.WebClient` | `conversations_open(users=[self_user_id]) → chat_postMessage` | WIRED | slack_sender.py:89-103 직접 확인 |
| `src/formatter.py:format_report` | CLAUDE.md 고정 양식 | 금주/차주 헤더 f-string + 파이프 테이블 | WIRED | formatter.py:40-84, `금주 진행업무` 패턴 일치 |
| `src/formatter.py:format_report` | `gitlab_items[*]['category']` | `item.get("category", "기타")` | WIRED | formatter.py:46 |
| `src/formatter.py:format_report` | `jira_result['this_week'][*]['key']` | `item.get("key","").split("-")[0]` | WIRED | formatter.py:53 |

---

### 데이터 플로우 추적 (Level 4)

| 아티팩트 | 데이터 변수 | 소스 | 실제 데이터 생성 | 상태 |
|---------|-----------|------|----------------|------|
| `main.py` | `gitlab_items` | `collect_week_items()` (src/gitlab_client.py) | GitLab API 실제 호출 | FLOWING |
| `main.py` | `jira_result` | `collect_jira_items()` (src/jira_client.py) | Jira API 실제 호출 | FLOWING |
| `main.py` | `chunks` | `format_report(gitlab_items, jira_result, ...)` | 실수집 데이터 조립 | FLOWING |
| `src/slack_sender.py` | `dm_channel_id` | `client.conversations_open(users=[self_user_id])` | Slack API 실제 호출 | FLOWING (mock 검증) |

---

### 동작 스팟 체크 (Behavioral Spot-Checks)

| 동작 | 명령 | 결과 | 상태 |
|------|------|------|------|
| formatter 기본 렌더링 (금주/차주 헤더, 담당자, 상태) | 플랜 automated 검증 스크립트 | ALL TESTS PASSED | PASS |
| formatter 빈 차주 행 | `format_report([], {this_week:[], next_week:[]}, ...)` | `\|  \|  \|  \|  \|  \|` 포함 | PASS |
| formatter 4000자 분할 (25건) | big_items 25건 입력 | 2청크, 각 4000자 이하 | PASS |
| slack_sender dry_run WebClient 미생성 | unittest.mock.patch | assert_not_called() 통과 | PASS |
| slack_sender 플레이스홀더 감지 | 'U0XXXXXXX' 전달 | WebClient 미생성, warning 로그 출력 | PASS |
| slack_sender 3청크 발송 | mock 3청크 | postMessage 3회 호출 | PASS |
| slack_sender SlackApiError → RuntimeError | mock side_effect | RuntimeError('Slack DM 채널 열기 실패') | PASS |
| main.py 구문 유효성 | ast.parse | 오류 없음 | PASS |
| pytest 19건 전체 | pytest tests/test_formatter.py tests/test_slack_sender.py | 19/19 PASSED | PASS |
| python main.py --dry-run (실환경) | 실제 실행 | 자격증명 필요 | SKIP (human) |

---

### 요구사항 커버리지

| 요구사항 ID | 출처 플랜 | 설명 | 상태 | 근거 |
|-----------|---------|------|------|------|
| FMT-01 | 04-01 | 금주 진행업무 테이블 생성 (구분/업무내용/상태/완료일자/담당자) | SATISFIED | formatter.py:40-57 |
| FMT-02 | 04-01 | 차주 진행업무 테이블 생성 (없으면 빈 칸) | SATISFIED | formatter.py:64-84, 빈 행 처리 |
| FMT-03 | 04-01 | 담당자 컬럼 '김은혜' 고정 | SATISFIED | ASSIGNEE = "김은혜" 상수, 전 행 적용 |
| FMT-04 | 04-01 | 보고 기간 KST 기준 자동 계산 | SATISFIED | ZoneInfo("Asia/Seoul"), timedelta(weeks=1) |
| FMT-05 | 04-01, 04-02 | --dry-run 모드로 콘솔 미리 확인 | SATISFIED | main.py --dry-run 플래그 + slack_sender dry_run 분기 |
| DELIV-01 | 04-02 | 본인 Slack DM 자동 발송 | SATISFIED (코드) | conversations_open + chat_postMessage, 실 발송은 human 검증 필요 |

**고아 요구사항 없음:** REQUIREMENTS.md의 Phase 4 매핑 요구사항(FMT-01~05, DELIV-01) 6개 모두 플랜에 선언되고 구현 확인됨.

---

### 안티패턴 스캔

| 파일 | 라인 | 패턴 | 심각도 | 영향 |
|------|------|------|--------|------|
| src/formatter.py:42 | 42 | `# 주의: 구분자 행(|---|) 없음` — 주석에 `\|---\|` 포함 | INFO | 실제 출력 코드에 없음; lines.append에 미사용 확인 |
| (없음) | - | datetime.now() 직접 사용 | - | 미발견 |
| (없음) | - | tabulate/jinja2 외부 라이브러리 | - | 미발견 |
| (없음) | - | bot_token 로그 노출 | - | 미발견 |
| (없음) | - | TODO/FIXME 미완성 주석 | - | "TODO Phase 4" 완전 제거 확인 |
| (없음) | - | im_open() deprecated API | - | conversations_open 사용 확인 |

**블로커 없음.**

---

### 인간 검증 필요 항목

#### 1. python main.py --dry-run 전체 파이프라인 실행

**테스트:** keyring에 GitLab PAT, Jira 토큰, Slack Bot Token이 설정된 환경에서 `python main.py --dry-run` 실행
**기대 결과:**
- exit code 0
- 로그에 `(금주 진행업무 YYYY.MM.DD ~ YYYY.MM.DD)` 포함
- 로그에 `(차주 진행업무 YYYY.MM.DD ~ YYYY.MM.DD)` 포함
- 로그에 `[DRY-RUN] 메시지 1/` 포함
- Slack 실제 발송 없음

**human 이유:** keyring 자격증명이 필요하며 GitLab/Jira 서버 접속이 필요한 통합 테스트 — CI 자동화 불가

#### 2. 플레이스홀더 self_user_id 상태에서 실행

**테스트:** config.toml `[slack] self_user_id = "U0XXXXXXX"` 유지 상태에서 `python main.py` 실행
**기대 결과:**
- 로그에 `self_user_id가 플레이스홀더입니다` 경고 출력
- dry-run 강제 전환되어 보고서 콘솔 출력
- Slack API 미호출

**human 이유:** 자격증명 환경 필요 + 실제 경고 메시지 출력 육안 확인

#### 3. 실제 Slack DM 발송 확인

**테스트:** config.toml self_user_id를 실제 Slack Member ID로 교체 후 `python main.py` 실행
**기대 결과:**
- 본인 Slack DM에 주간보고 보고서 도착
- 금주/차주 테이블, 담당자='김은혜' 확인

**human 이유:** 외부 서비스(Slack API) 실제 연동 결과는 자동 검증 불가

---

## 갭 요약

자동화 검증으로 확인 가능한 모든 항목 (19개 pytest + 9개 스팟 체크 + 6개 요구사항 + 6개 핵심 연결)이 통과됨. 코드 품질 상의 블로커 없음.

미결 항목 3건은 모두 외부 서비스(GitLab API, Jira API, Slack API) 접속 및 keyring 자격증명이 필요한 통합 실행 검증으로, 개발자 로컬 환경에서만 실행 가능한 human 검증 항목임.

---

_검증 시각: 2026-04-24T04:59:44Z_
_검증자: Claude (gsd-verifier)_
