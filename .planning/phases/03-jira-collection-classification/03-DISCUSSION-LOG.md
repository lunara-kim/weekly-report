# Phase 3: Jira Collection & Classification - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-21
**Phase:** 03-jira-collection-classification
**Areas discussed:** Jira 서버 종류, 금주 이슈 기준, 업무내용 텍스트, 차주 이슈 정의

---

## Jira 서버 종류

| Option | Description | Selected |
|--------|-------------|----------|
| Server / Data Center | 자체 호스팅, Basic Auth 또는 PAT | |
| Cloud (atlassian.net) | Atlassian 클라우드, API 토큰 + nextPageToken | ✓ |

---

## 금주 이슈 기준

**금주 완료:**

| Option | Description | Selected |
|--------|-------------|----------|
| resolutiondate 이번주 | 이번 주(KST) 안에 resolutiondate가 담기건 | ✓ |
| updated 이번주 + 상태 완료 | 이번 주에 업데이트됨 AND 현재 상태가 완료 | |

**금주 진행중:**

| Option | Description | Selected |
|--------|-------------|----------|
| 현재 상태만 | 날짜 필터 없이 현재 상태가 진행중인 이슈 | ✓ |
| 업데이트 이번주 + 상태 진행 | 이번 주에 업데이트된 진행중 이슈 | |

**Notes:** 사용자 명확화 — "금주 완료"가 아니라 "금주 진행업무"로 표현, 완료+진행중 둘 다 포함. 기준은 월요일~목요일 KST (GitLab과 동일).

---

## 업무내용 텍스트

| Option | Description | Selected |
|--------|-------------|----------|
| summary 그대로 | Jira 이슈 summary(=제목) 원시 그대로 사용 | ✓ |
| [STONE-123] prefix 제거 | regex로 이슈 번호 태그 제거 후 사용 | |

---

## 차주 이슈 정의

**수집 기준:**

| Option | Description | Selected |
|--------|-------------|----------|
| 상태 필터만 | status IN (업무등록, 개발중), due date 무관 | ✓ |
| 상태 + 다음주 due date | due >= 다음주 월요일 조건 추가 | |

**진행중 이슈 중복:**

| Option | Description | Selected |
|--------|-------------|----------|
| 중복 허용 | 진행중 이슈는 금주/차주 양쪽에 등장 | ✓ |
| 금주에 있으면 차주에서 제외 | iid 기준 dedup | |

---

## Claude's Discretion

- JQL assignee 방식: display name vs account ID — 실행 시 확인 후 결정
- project_keys 필터 적용 여부 — planner 판단
- `jira` 3.10.5 정확한 nextPageToken API 메서드 — researcher 확인
- 수집 결과 dict 스키마 — planner 정의

## Deferred Ideas

- Jira 이슈 번호 prefix 제거 — Phase 4 또는 v2
