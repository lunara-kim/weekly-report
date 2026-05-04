---
status: partial
phase: 03-jira-collection-classification
source: [03-VERIFICATION.md]
started: 2026-04-21T14:41:00+09:00
updated: 2026-04-21T14:41:00+09:00
---

## Current Test

[awaiting human testing]

## Tests

### 1. src/jira_client.py 단독 실행 — 금주/차주 이슈 목록 출력 확인
expected: `=== 금주 이슈: N건 ===` 형태의 출력이 나오고, 각 이슈에 `[완료]` 또는 `[진행중]` 상태가 표시된다. 차주 이슈도 0건이어도 오류 없이 출력된다.
result: [pending]

## Summary

total: 1
passed: 0
issues: 0
pending: 1
skipped: 0
blocked: 0

## Gaps
