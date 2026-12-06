"""Private JSON configuration. Never return or log the API key."""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "agent.local.json"
DEFAULT = {"mode": "demo", "endpoint": "", "api_key": "", "timeout_seconds": 150}


class ConfigError(ValueError):
    pass


def validate(data):
    if not isinstance(data, dict):
        raise ConfigError("설정은 JSON 객체여야 합니다.")
    result = {name: data.get(name, value) for name, value in DEFAULT.items()}
    if result["mode"] not in ("demo", "live"):
        raise ConfigError("모드는 demo 또는 live로 입력해 주세요.")
    for name in ("endpoint", "api_key"):
        if not isinstance(result[name], str):
            raise ConfigError("주소와 API 키는 문자열이어야 합니다.")
        result[name] = result[name].strip()
    key = result["api_key"]
    if len(key) > 4096 or any(c in key for c in "\r\n"):
        raise ConfigError("API 키 형식을 확인해 주세요.")
    if type(result["timeout_seconds"]) is not int or not 10 <= result["timeout_seconds"] <= 180:
        raise ConfigError("응답 대기 시간은 10~180초로 설정해 주세요.")
    if result["endpoint"]:
        try:
            url = urlsplit(result["endpoint"])
            valid = (url.scheme == "https" and url.hostname and not url.username and not url.password
                     and url.path.rstrip("/") == "/agent/v1/run" and not url.query and not url.fragment
                     and url.port in (None, 443) and not any(c.isspace() for c in result["endpoint"]))
        except ValueError:
            valid = False
        if not valid:
            raise ConfigError("HTTPS로 시작하고 /agent/v1/run으로 끝나는 실행 주소를 입력해 주세요.")
    if result["mode"] == "live" and not (result["endpoint"] and key):
        raise ConfigError("실제 연결에는 운영 엔드포인트와 API 키가 필요합니다.")
    return result


def load_config(path=CONFIG_PATH):
    if not path.exists():
        return dict(DEFAULT)
    try:
        return validate(json.loads(path.read_text(encoding="utf-8-sig")))
    except (OSError, json.JSONDecodeError):
        raise ConfigError("config/agent.local.json 파일을 확인해 주세요.") from None


def save_config(data, path=CONFIG_PATH):
    current = load_config(path)
    # A blank password retains the key only for the same endpoint.
    if data.get("api_key") == "" and data.get("endpoint", "").strip() == current["endpoint"]:
        data = {**data, "api_key": current["api_key"]}
    result = validate(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)
    return result


def public_config(config):
    return {"mode": config["mode"], "endpoint": config["endpoint"],
            "configured": bool(config["endpoint"] and config["api_key"])}
