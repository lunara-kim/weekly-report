# Phase 2: GitLab Collection & Classification - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-21
**Phase:** 02-gitlab-collection-classification
**Areas discussed:** 수집 범위, 업무내용 텍스트, 커밋·MR 중복

---

## 수집 범위

| Option | Description | Selected |
|--------|-------------|----------|
| 그룹 ID 지정 | config.toml에 group_path(또는 group_id)를 설정하면 해당 그룹 아래 프로젝트 전체를 자동 스캔 | ✓ |
| 프로젝트 목록 지정 | config.toml에 project_ids 배열을 직접 명시 | |
| 내가 멤버인 전체 | GitLab API로 본인이 속한 모든 프로젝트를 스캔. 범위가 너무 넓을 수 있음 | |

**그룹 지정 방식:**

| Option | Description | Selected |
|--------|-------------|----------|
| group_path (URL 슬러그) | 사람이 읽기 쉽고 관리하기 쉬움 | ✓ |
| group_id (숫자 ID) | API에서는 더 정확하지만 GitLab UI에서 읽어와야 함 | |

**서브그룹 포함 여부:**

| Option | Description | Selected |
|--------|-------------|----------|
| 서브그룹 포함 | include_subgroups=True — 그룹 아래 모든 프로젝트 | ✓ |
| 서브그룹 제외 | 최상위 그룹 직속 프로젝트만 | |

---

## 업무내용 텍스트

**항목 단위:**

| Option | Description | Selected |
|--------|-------------|----------|
| MR 중심 | 머지된 MR 1개 = 보고서 1행, MR에 포함된 커밋은 통합 | ✓ |
| 커밋 및 MR 모두 | MR + 모든 커밋을 각각 1행 | |

**텍스트 소스:**

| Option | Description | Selected |
|--------|-------------|----------|
| MR/커밋 제목 그대로 | 별도 정제 없이 원시 제목 사용 | ✓ |
| Jira 이슈 번호 제거 후 사용 | regex 전처리로 "[STONE-123]" 등 제거 | |

---

## 커밋·MR 중복

**중복 제거 방식:**

| Option | Description | Selected |
|--------|-------------|----------|
| MR 커밋 SHA 추적 | MR별 /commits API로 SHA 목록 추적, 독립 커밋에서 제외 | ✓ |
| 머지 커밋 제목 스킵 | squash 커밋 제목에 "Merge branch" 포함 시 스킵 | |

**완료일자:**

| Option | Description | Selected |
|--------|-------------|----------|
| merged_at (MR 머지 날짜) | 실제 코드가 main에 합쳐진 날짜 | ✓ |
| committed_date | 마지막 커밋의 날짜, rebase/merge 커밋이 다를 수 있음 | |

---

## Claude's Discretion

- GitLab 버전 자동 감지 및 `merged_after` 파라미터 분기 로직 — planner/executor가 구현 방식 결정
- 커밋 날짜 필터 (`authored_date` vs `committed_date` 클라이언트 사이드 필터) — PITFALLS.md Pitfall 10 참고하여 planner 결정
- API 페이지네이션 방식 — planner 결정

## Deferred Ideas

- 커밋 메시지 Jira 이슈 번호 제거 (regex 정제) — Phase 4 또는 v2로 연기
