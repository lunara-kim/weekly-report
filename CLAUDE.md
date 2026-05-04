# 주간보고 자동화 (Weekly Report Bot)

## Project

매주 목요일 4시 KST에 GitLab 커밋/MR, Jira 이슈를 수집해 회사 주간보고 양식으로 정리 후 Slack DM 발송.

## GSD Workflow

This project uses Get Shit Done (GSD) for structured development.

- Planning: `.planning/`
- Roadmap: `.planning/ROADMAP.md`
- Current state: `.planning/STATE.md`

Always run `/gsd-progress` at the start of a session to orient yourself.

## Stack

- Python 3.12
- `python-gitlab` 8.2.0 — GitLab API
- `jira` 3.10.5 — Jira Server API
- `slack-sdk` 3.41.0 — Slack Bot
- `python-dotenv` 1.2.2 — env config
- `keyring` — Windows Credential Manager for tokens
- `config.toml` — repo→category mapping, Jira status mapping

## Critical Rules

- **KST timezone**: All date boundaries must use `zoneinfo.ZoneInfo("Asia/Seoul")` — never `datetime.now()` raw
- **Credentials**: Never store tokens in files; always use `keyring` / Windows Credential Manager
- **Jira pagination**: Use `nextPageToken` pattern, never deprecated `startAt`/`total`
- **GitLab author**: Filter by list of known emails (not just primary) to catch secondary-email commits
- **Task Scheduler**: Always use absolute path to venv `python.exe` in the task action

## Report Format (Fixed — Do Not Change)

```
(금주 진행업무 YYYY.MM.DD ~ YYYY.MM.DD)
| 구분 | 업무내용 | 상태 | 완료일자 | 담당자 |
| [프로젝트A/프로젝트B/관리자] | ... | 진행중/완료 | MM월 DD일 | 홍길동 |

(차주 진행업무 YYYY.MM.DD ~ YYYY.MM.DD)
| 구분 | 업무내용 | 상태 | 완료일자 | 담당자 |
| ... | ... | 예정/진행중 | MM월 DD일 | 홍길동 |
```

담당자는 config.toml의 `jira.assignee_name` 값으로 고정 (config.toml.example 참고).
