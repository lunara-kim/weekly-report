# Phase 1: Project Skeleton & Credentials - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-20
**Phase:** 01-project-skeleton-credentials
**Areas discussed:** 프로젝트 구조, 토큰 설정 방식, config.toml 구조, 실행 진입점

---

## 프로젝트 구조

| Option | Description | Selected |
|--------|-------------|----------|
| src/ 레이아웃 | src/gitlab_client.py 등 역할별 분리. 독립 테스트 가능 | ✓ |
| flat 구조 | 루트에 파일 바로 배치. 간단하지만 파일 많아지면 복잡 | |

**User's choice:** src/ 레이아웃

| Option | Description | Selected |
|--------|-------------|----------|
| venv + pip | requirements.txt + python -m venv. 표준적이고 서버에서도 동일 작동 | ✓ |
| uv | 빠르고 현대적이지만 별도 설치 필요 | |
| poetry | 의존성 관리 정교하지만 오버헤드 큼 | |

**User's choice:** venv + pip

---

## 토큰 설정 방식

| Option | Description | Selected |
|--------|-------------|----------|
| setup.py 스크립트 | python setup.py 실행 시 getpass로 토큰 입력 후 keyring 저장 | |
| 첫 실행 시 자동 프롬프트 | main.py 실행 시 keyring에 토큰 없으면 자동으로 입력 요청 | ✓ |

**User's choice:** 첫 실행 시 자동 프롬프트

| Option | Description | Selected |
|--------|-------------|----------|
| 실행 시작 시 검사 | main.py 실행할 때마다 토큰 존재 여부 확인 | ✓ |
| 검사 안 함 | API 호출 시 에러 발생 | |

**User's choice:** 실행 시작 시 검사

---

## config.toml 구조

| Option | Description | Selected |
|--------|-------------|----------|
| regex 패턴 | stonefm.* → StoneFM 같은 regex 순서 매칭. 레포/브랜치 이름이 다양해도 유연하게 대응 | ✓ |
| 종속 매핑 | stonefm → StoneFM 같은 단순 문자열 매핑. 간단하지만 브랜치 접두사/접미사 처리 불가 | |

**User's choice:** regex 패턴

| Option | Description | Selected |
|--------|-------------|----------|
| 상태목록 직접 입력 | 실제 Jira에서 쓰는 상태명을 직접 지정. 인스턴스마다 상태명 다를 수 있으므로 유연함 | ✓ |
| 하드코딩 기본값 | 코드에 기본적인 상태명을 법어 문자열로 고정 | |

**User's choice:** 상태목록 직접 입력

---

## 실행 진입점

| Option | Description | Selected |
|--------|-------------|----------|
| python main.py | python main.py --dry-run 스타일. 추가 설치 없이 바로 실행 | ✓ |
| argparse CLI 커맨드 | weekly-report --dry-run 스타일. 편리하지만 pip install -e . 또는 전역 설치 필요 | |

**User's choice:** python main.py

| Option | Description | Selected |
|--------|-------------|----------|
| run.log 파일 | 프로젝트 폴더에 run.log 저장. 실행 시각, 성공/실패, 오류 메시지 기록 | ✓ |
| stdout만 | Task Scheduler가 주수 수집, 별도 파일 없음 | |

**User's choice:** run.log 파일

---

## Claude's Discretion

- 로깅 라이브러리 선택 (Python 표준 logging 모듈)
- requirements.txt 정확한 버전
- .gitignore 내용

## Deferred Ideas

- 로그 로테이션/용량 제한 — v2에서 고려
