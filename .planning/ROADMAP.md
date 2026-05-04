# Roadmap: 주간보고 자동화 (Weekly Report Bot)

## Overview

5개 페이즈로 MVP를 완성한다. Phase 1은 프로젝트 골격과 자격증명 설정, Phase 2는 GitLab 데이터 수집 및 분류, Phase 3은 Jira 데이터 수집 및 분류, Phase 4는 보고서 포맷팅과 Slack 발송, Phase 5는 Windows Task Scheduler 기반 스케줄링과 운영 안정화로 마무리한다. 각 페이즈는 독립적으로 검증 가능한 산출물을 낳고, 다음 페이즈의 전제 조건이 된다.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [ ] **Phase 1: Project Skeleton & Credentials** - 레포 구조, 의존성, 자격증명 저장소 초기화
- [ ] **Phase 2: GitLab Collection & Classification** - 커밋/MR 수집, KST 경계 유틸, 구분 분류
- [ ] **Phase 3: Jira Collection & Classification** - 금주/차주 이슈 수집, 상태 정규화
- [x] **Phase 4: Formatter & Slack Delivery** - 한국어 보고서 생성, Slack DM 발송, dry-run — 2026-04-24
- [x] **Phase 5: Scheduling & Hardening** - Windows Task Scheduler, missed-run catch-up, 운영 검증 — 2026-04-24

## Phase Details

### Phase 1: Project Skeleton & Credentials
**Goal**: 모든 API 클라이언트가 자격증명을 안전하게 읽을 수 있는 프로젝트 기반이 존재한다
**Depends on**: Nothing (first phase)
**Requirements**: CONF-01, CONF-02, CONF-03
**Success Criteria** (what must be TRUE):
  1. `main.py` 실행 시 keyring에 토큰이 없으면 getpass로 입력을 요청하고 Windows Credential Manager에 저장되며, keyring으로 재조회할 수 있다 (D-03)
  2. `config.toml`에 레포/브랜치 → 구분 regex 규칙과 Jira 상태 → 보고서 상태 매핑이 정의되어 있고, Python에서 읽힌다
  3. `.gitignore`가 커밋되어 있고, 자격증명 파일이나 `.env`가 git 추적에서 제외된다
  4. 가상환경(venv)이 존재하고 `requirements.txt`에 명시된 의존성이 설치된다
**Plans**: 2 plans

Plans:
- [x] 01-01-PLAN.md — .gitignore, requirements.txt, config.toml 스키마(category_map/jira_status_map), src/__init__.py 생성
- [x] 01-02-PLAN.md — src/credentials.py (keyring 저장/조회 헬퍼) + main.py (오케스트레이터 뼈대, 로깅, 자격증명 자동 프롬프트)

### Phase 2: GitLab Collection & Classification
**Goal**: 해당 주 월~목 본인의 GitLab 커밋과 머지된 MR이 정확한 KST 경계로 수집되고, 구분 컬럼이 자동 판단된다
**Depends on**: Phase 1
**Requirements**: COLL-01, COLL-02, CLASS-01
**Success Criteria** (what must be TRUE):
  1. `src/gitlab_client.py`를 단독 실행하면 금주 월~목 커밋 목록이 출력된다 (작성자 이메일 다중 매핑, KST 기준 날짜 경계 적용)
  2. 머지된 MR 목록이 수집된다 (서버 측 `merged_after` 미지원 시 client-side filter 자동 적용)
  3. PAT 만료가 30일 이내이면 실행 시작 시 경고가 출력된다
  4. `src/mapper.py`가 config.toml regex 규칙 순서대로 레포/브랜치명을 구분 값으로 변환한다 (미매핑 → '기타')
**Plans**: TBD

Plans:
- [x] 02-01: get_week_boundaries() KST-to-UTC 유틸리티 + src/gitlab_client.py (커밋/MR 수집, 페이지네이션, PAT 만료 체크)
- [x] 02-02: src/mapper.py — config.toml regex 규칙 기반 구분 분류 + 단독 테스트 실행

### Phase 3: Jira Collection & Classification
**Goal**: 금주 완료/진행중 Jira 이슈와 차주 예정 이슈가 수집되고, 상태가 보고서 값으로 정규화된다
**Depends on**: Phase 2
**Requirements**: COLL-03, COLL-04, CLASS-02
**Success Criteria** (what must be TRUE):
  1. `src/jira_client.py`를 단독 실행하면 금주 담당자=김은혜의 완료/진행중 이슈 목록이 출력된다 (explicit UTC JQL 타임스탬프, nextPageToken 페이지네이션)
  2. 차주 담당자=김은혜, 상태=업무등록/개발중인 이슈 목록이 수집된다 (없으면 빈 리스트)
  3. Jira 이슈 상태가 config.toml 매핑에 따라 '진행중' 또는 '완료'로 변환된다
**Plans**: 1 plan

Plans:
- [x] 03-01-PLAN.md — src/jira_client.py (금주/차주 이슈 수집, accountId JQL, KST 날짜, nextPageToken 페이지네이션, 상태 정규화) + main.py 와이어링

### Phase 4: Formatter & Slack Delivery
**Goal**: 수집된 데이터로 회사 주간보고 양식의 한국어 테이블이 생성되고, Slack DM으로 자동 발송된다
**Depends on**: Phase 3
**Requirements**: FMT-01, FMT-02, FMT-03, FMT-04, FMT-05, DELIV-01
**Success Criteria** (what must be TRUE):
  1. `python main.py --dry-run`을 실행하면 Slack 발송 없이 보고서가 콘솔에 출력된다 (구분/업무내용/상태/완료일자/담당자 컬럼, 담당자='김은혜' 고정)
  2. 보고 기간(금주 YYYY.MM.DD ~ YYYY.MM.DD, 차주 YYYY.MM.DD ~ YYYY.MM.DD)이 KST 기준으로 자동 계산되어 보고서 헤더에 포함된다
  3. 차주 진행업무 테이블이 생성된다 (Jira 예정 이슈 기반, 없으면 빈 칸으로 표시)
  4. `python main.py`를 실행하면 완성된 보고서가 본인 Slack DM으로 발송되고 성공 응답이 확인된다
**Plans**: 2 plans

Plans:
- [x] 04-01-PLAN.md — src/formatter.py — 금주/차주 한국어 테이블 렌더링, KST 날짜 계산, 4000자 가드
- [x] 04-02-PLAN.md — src/slack_sender.py + main.py — conversations_open + chat_postMessage, --dry-run, 플레이스홀더 감지

### Phase 5: Scheduling & Hardening
**Goal**: 매주 목요일 오후 4시 KST에 자동 실행되고, PC가 꺼져 있었던 경우에도 다음 실행 시 catch-up된다
**Depends on**: Phase 4
**Requirements**: SCHED-01, SCHED-02
**Success Criteria** (what must be TRUE):
  1. Windows Task Scheduler에 작업이 등록되어 있고, 목요일 16:00 KST에 `run_report.bat`이 venv Python 절대경로로 실행된다
  2. PC가 꺼져 있다가 켜졌을 때 놓친 실행이 즉시 catch-up된다 (Run task as soon as possible after a scheduled start is missed 설정 확인)
  3. `run.log`에 매 실행마다 타임스탬프, 성공/실패, 오류 메시지가 기록된다
**Plans**: 2 plans

Plans:
- [x] 05-01-PLAN.md — run_report.bat 런처(절대경로, cd /d, exit /b %ERRORLEVEL%) + setup_task.bat(schtasks.exe 등록, StartWhenAvailable XML 패치, 멱등) — 2026-04-24
- [x] 05-02-PLAN.md — setup_task.bat 실행 및 Task Scheduler 등록 검증 + run_report.bat 시험 실행 및 run.log 확인 (인간 검증 체크포인트) — 2026-04-24

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4 → 5

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Project Skeleton & Credentials | 2/2 | Complete | - |
| 2. GitLab Collection & Classification | 2/2 | Complete | - |
| 3. Jira Collection & Classification | 1/1 | Complete | - |
| 4. Formatter & Slack Delivery | 2/2 | Complete | 2026-04-24 |
| 5. Scheduling & Hardening | 2/2 | Complete | 2026-04-24 |
