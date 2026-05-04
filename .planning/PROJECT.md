# 주간보고 자동화 (Weekly Report Bot)

## What This Is

매주 목요일 오후 4시에 Git 커밋, GitLab MR, Jira 이슈를 자동 수집하여 회사 주간보고 양식에 맞게 정리한 뒤, Slack DM으로 본인(김은혜)에게 발송하는 자동화 시스템이다. 수동으로 작업 내용을 정리하는 반복 작업을 제거하고, 보고서 누락을 방지한다.

## Core Value

목요일 4시에 작성 준비된 주간보고 초안이 Slack DM으로 도착해야 한다 — 복붙해서 바로 제출할 수 있는 수준으로.

## Requirements

### Validated

- [x] 금주 진행업무 테이블 자동 생성 (구분/업무내용/상태/완료일자/담당자) — Validated in Phase 4
- [x] 차주 진행업무: Jira에서 담당자=김은혜, 상태=업무등록/개발중인 이슈 수집 (없으면 빈칸) — Validated in Phase 4
- [x] 담당자 '김은혜' 고정 — Validated in Phase 4
- [x] 완성된 보고서를 본인 Slack DM으로 자동 발송 — Validated in Phase 4 (실 발송 확인 2026-04-24)

### Active

- [ ] 매주 목요일 오전 4시에 자동 실행 스케줄링
- [ ] 해당 주 월~목 Git 커밋 내역 수집
- [ ] 해당 주 월~목 GitLab MR 기록 수집
- [ ] 해당 주 월~목 Jira 이슈(완료/진행중) 수집
- [ ] 레포/브랜치 이름으로 '구분' 컬럼 자동 판단 (StoneFM/날씨정보(한줄날씨)/관리자/2.0)
- [ ] 금주 진행업무 테이블 자동 생성 (구분/업무내용/상태/완료일자/담당자)
- [ ] 차주 진행업무: Jira에서 담당자=김은혜, 상태=업무등록/개발중인 이슈 수집 (없으면 빈칸)
- [ ] 담당자 '김은혜' 고정
- [ ] 완성된 보고서를 본인 Slack DM으로 자동 발송
- [ ] GitLab API / Jira API / Slack API 인증 설정 관리

### Out of Scope

- 보고서 자동 제출 — 확인 후 직접 제출하는 방식 유지
- 여러 사람 동시 지원 — 김은혜 단일 사용자 전용
- 웹 UI — CLI/스크립트로 충분

## Context

- 보고서 제출일: 매주 목요일 퇴근 전
- 보고 기간: 해당 주 월요일~목요일
- 구분 값: StoneFM / 날씨정보(한줄날씨) / 관리자 / 2.0 중 하나 (레포/브랜치명으로 판단)
- 차주 업무: Jira 이슈 중 담당자=김은혜, 상태=업무등록 또는 개발중인 항목 자동 수집
- Slack 발송: 본인 DM에만 발송 (검토 후 직접 복붙 제출)

## Constraints

- **API**: GitLab Personal Access Token, Jira API Token, Slack Bot Token 필요
- **스케줄**: 목요일 4시 KST 실행 (cron 또는 Claude Code schedule 활용)
- **포맷**: 회사 주간보고 양식 엄수 (테이블 구조 변경 불가)

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| 구분 컬럼 판단을 레포/브랜치명으로 | 자동화를 위한 가장 실용적 방법 | — Pending |
| Slack DM으로만 발송 | 확인 후 직접 제출하는 현재 워크플로 유지 | — Pending |
| 차주 업무 없으면 빈칸 | 억지로 채우는 것보다 정확성 우선 | — Pending |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-04-24 — Phase 4 complete: 한국어 보고서 포맷팅 + Slack DM 발송 확인. Phase 5(스케줄링) 진행 예정.*
