"""
src/credentials.py

Windows Credential Manager (keyring) 기반 자격증명 저장/조회.
main.py 실행 시 토큰이 없으면 자동 프롬프트 → 저장.
토큰이 있으면 조회하여 반환.

절대로 자격증명을 파일이나 환경변수에 저장하지 않는다.
"""
import keyring
from getpass import getpass
from pathlib import Path

# (service, username, display_name) 튜플 목록
# ARCHITECTURE.md keyring service naming convention 준수
CREDENTIAL_KEYS: list[tuple[str, str, str]] = [
    ("weekly-report-gitlab",  "pat",       "GitLab Personal Access Token"),
    ("weekly-report-jira",    "token",     "Jira API Token"),
    ("weekly-report-jira",    "email",     "Jira 계정 이메일"),
    ("weekly-report-slack",   "bot-token", "Slack Bot Token (xoxb-...)"),
]

# keyring 조회 키 → 반환 dict 키 매핑
_KEY_MAP: dict[tuple[str, str], str] = {
    ("weekly-report-gitlab",  "pat"):       "gitlab_pat",
    ("weekly-report-jira",    "token"):     "jira_token",
    ("weekly-report-jira",    "email"):     "jira_email",
    ("weekly-report-slack",   "bot-token"): "slack_bot_token",
}


def ensure_credentials() -> dict[str, str]:
    """
    keyring에서 모든 자격증명을 조회한다.
    없는 항목은 getpass로 입력받아 keyring에 저장한다.

    Returns:
        dict with keys: gitlab_pat, jira_token, jira_email, slack_bot_token
    Raises:
        ValueError: 입력값이 비어 있는 경우
    """
    result: dict[str, str] = {}

    for service, username, display_name in CREDENTIAL_KEYS:
        value = keyring.get_password(service, username)

        if not value:
            value = getpass(f"{display_name}을 입력하세요: ").strip()
            if not value:
                raise ValueError(f"{display_name} 값이 비어 있습니다. 빈 값은 허용되지 않습니다.")
            keyring.set_password(service, username, value)
            print(f"  ✓ {display_name} 저장 완료 (Windows Credential Manager)")

        dict_key = _KEY_MAP[(service, username)]
        result[dict_key] = value

    return result


def get_credential(service: str, username: str) -> str | None:
    """특정 자격증명을 keyring에서 조회. 없으면 None 반환."""
    return keyring.get_password(service, username)


_GITLAB_URL_PLACEHOLDER = "yourcompany"


def ensure_config_gitlab(config_path: Path, config: dict) -> dict:
    """
    config.toml의 GitLab 설정이 플레이스홀더면 최초 실행 시 입력받아 파일을 업데이트한다.

    검사 항목:
      - gitlab.server_url — "yourcompany" 포함 시 플레이스홀더로 판단
      - gitlab.group_path — server_url이 플레이스홀더일 때 함께 입력받음

    Args:
        config_path: config.toml 절대경로 (인플레이스 수정용)
        config: tomllib.load()로 파싱한 dict (수정 후 반환)

    Returns:
        gitlab.server_url / group_path가 업데이트된 config dict
    """
    gitlab_cfg = config.get("gitlab", {})
    server_url: str = gitlab_cfg.get("server_url", "")
    group_path: str = gitlab_cfg.get("group_path", "")

    if _GITLAB_URL_PLACEHOLDER not in server_url:
        return config  # 이미 설정됨

    print("\n=== GitLab 설정 초기화 ===")
    print("config.toml에 GitLab 서버 정보가 설정되지 않았습니다.\n")

    new_url = input("GitLab 서버 URL (예: https://gitlab.hecto.co.kr): ").strip()
    if not new_url:
        raise ValueError("GitLab 서버 URL은 필수입니다. 빈 값은 허용되지 않습니다.")

    prompt = f"GitLab 그룹 경로 (예: your-group) [{group_path}]: "
    new_group = input(prompt).strip() or group_path
    if not new_group:
        raise ValueError("GitLab 그룹 경로는 필수입니다. 빈 값은 허용되지 않습니다.")

    # config.toml 인플레이스 수정 — 주석 보존을 위해 문자열 치환 사용
    raw = config_path.read_text(encoding="utf-8")
    raw = raw.replace(server_url, new_url, 1)
    if new_group != group_path:
        raw = raw.replace(f'group_path = "{group_path}"', f'group_path = "{new_group}"', 1)
    config_path.write_text(raw, encoding="utf-8")
    print(f"  ✓ GitLab 설정 저장 완료 → {config_path.name}")

    config["gitlab"]["server_url"] = new_url
    config["gitlab"]["group_path"] = new_group
    return config
