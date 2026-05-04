# Requirements: 주간보고 자동화 (Weekly Report Bot)

**Defined:** 2026-04-20
**Core Value:** 목요일 4시에 작성 준비된 주간보고 초안이 Slack DM으로 도착해야 한다 — 복붙해서 바로 제출할 수 있는 수준으로.

## v1 Requirements

### 프로젝트 설정 (Config)

- [ ] **CONF-01**: 개발자가 GitLab PAT, Jira API 토큰, Slack Bot 토큰을 안전하게 저장할 수 있다 (keyring → Windows Credential Manager)
- [ ] **CONF-02**: 레포/브랜치명 → 구분 컬럼 매핑을 config.toml로 설정할 수 있다 (StoneFM/날씨정보(한줄날씨)/관리자/2.0)
- [ ] **CONF-03**: Jira 상태명 → 보고서 상태 매핑을 config.toml로 설정할 수 있다 (진행중/완료)

### 데이터 수집 (Collection)

- [ ] **COLL-01**: 해당 주 월~목 본인의 GitLab 커밋을 수집할 수 있다 (회사 자체 GitLab 서버, 작성자 이메일 다중 매핑 지원)
- [ ] **COLL-02**: 해당 주 월~목 본인의 GitLab MR(머지된 것)을 수집할 수 있다
- [ ] **COLL-03**: 해당 주 본인(김은혜) 담당의 Jira 이슈(완료/진행중)를 수집할 수 있다 (회사 자체 Jira 서버, JQL 기반)
- [ ] **COLL-04**: 차주 본인(김은혜) 담당의 Jira 이슈(상태=업무등록 또는 개발중)를 수집할 수 있다

### 분류 (Classification)

- [ ] **CLASS-01**: 레포명 또는 브랜치명 패턴으로 구분 컬럼 값을 자동 판단한다 (config.toml의 regex 규칙 순서대로 적용, 미매핑 시 기타)
- [ ] **CLASS-02**: Jira 이슈 상태를 config.toml 매핑에 따라 '진행중' 또는 '완료'로 변환한다

### 보고서 생성 (Formatting)

- [ ] **FMT-01**: 금주 진행업무 테이블을 생성한다 (구분/업무내용/상태/완료일자/담당자 컬럼, 회사 양식 준수)
- [ ] **FMT-02**: 차주 진행업무 테이블을 생성한다 (Jira 예정 이슈 기반, 없으면 빈 칸)
- [ ] **FMT-03**: 담당자 컬럼은 '김은혜'로 고정한다
- [ ] **FMT-04**: 보고 기간(금주 YYYY.MM.DD ~ YYYY.MM.DD, 차주 YYYY.MM.DD ~ YYYY.MM.DD)을 자동 계산한다 (KST 기준)
- [x] **FMT-05
**: 드라이런 모드로 Slack 발송 없이 콘솔에서 보고서를 미리 확인할 수 있다 (`--dry-run` 플래그)

### 발송 (Delivery)

- [x] **DELIV-01
**: 생성된 보고서를 본인 Slack DM으로 자동 발송한다

### 스케줄링 (Scheduling)

- [x] **SCHED-01
**: 매주 목요일 오후 4시 KST에 자동 실행된다 (Windows Task Scheduler, venv Python 절대경로 사용)
- [x] **SCHED-02
**: 예약 시간에 PC가 꺼져 있었을 경우 다음 실행 시 즉시 실행된다 (missed run catch-up)

## v2 Requirements

### AI 요약

- **AI-01**: 커밋/MR 내용을 Claude API로 한국어 요약하여 보고서 업무내용 항목으로 자동 생성한다
- **AI-02**: AI 요약 실패 시 원본 커밋 메시지로 폴백한다

## Out of Scope

| Feature | Reason |
|---------|--------|
| 보고서 자동 제출 | 확인 후 직접 제출하는 현재 워크플로 유지 |
| 웹 UI / 대시보드 | 단일 사용자 CLI로 충분, 복잡성 불필요 |
| 다중 사용자 지원 | 김은혜 단일 사용자 전용 |
| Slack 대화형 봇 | 스케줄 푸시만 필요, Bot Framework 오버엔지니어링 |
| 이메일 발송 | Slack DM으로 통일 |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| CONF-01 | Phase 1 | Pending |
| CONF-02 | Phase 1 | Pending |
| CONF-03 | Phase 1 | Pending |
| COLL-01 | Phase 2 | Pending |
| COLL-02 | Phase 2 | Pending |
| COLL-03 | Phase 3 | Pending |
| COLL-04 | Phase 3 | Pending |
| CLASS-01 | Phase 2 | Pending |
| CLASS-02 | Phase 3 | Pending |
| FMT-01 | Phase 4 | Pending |
| FMT-02 | Phase 4 | Pending |
| FMT-03 | Phase 4 | Pending |
| FMT-04 | Phase 4 | Pending |
| FMT-05 | Phase 4 | Pending |
| DELIV-01 | Phase 4 | Pending |
| SCHED-01 | Phase 5 | Pending |
| SCHED-02 | Phase 5 | Pending |

**Coverage:**
- v1 requirements: 17 total
- Mapped to phases: 17
- Unmapped: 0 ✓

---
*Requirements defined: 2026-04-20*
*Last updated: 2026-04-20 after roadmap creation (5 phases)*
