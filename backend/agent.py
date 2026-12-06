"""Deployment API adapter. Local demo never calls this module's network function."""
import http.client
import json
import urllib.error
import urllib.request


class AgentError(Exception):
    def __init__(self, message, status=502):
        super().__init__(message)
        self.status = status


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def extract_reply(data):
    try:
        outputs = data["outputs"]
        messages = outputs[0]["outputs"]
        text = messages[0]["results"]["message"]["text"]
        if len(outputs) != 1 or len(messages) != 1 or not isinstance(text, str) or not text.strip():
            raise ValueError()
        session = data.get("session_id")
        if session is not None and (not isinstance(session, str) or len(session) > 200):
            raise ValueError()
        return text, session
    except (KeyError, IndexError, TypeError, ValueError):
        raise AgentError("에이전트 응답 형식을 확인하지 못했습니다. 빌더 호출 기록을 확인해 주세요.") from None


def call_agent(config, message, session):
    payload = {"input_value": message}
    if session:
        payload["session_id"] = session
    request = urllib.request.Request(config["endpoint"], json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                                     {"Content-Type": "application/json", "x-api-key": config["api_key"]}, method="POST")
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=config["timeout_seconds"]) as response:
            raw = response.read(2097153)
    except urllib.error.HTTPError as error:
        status = error.code
        error.close()
        errors = {401: "API 키 인증에 실패했습니다.", 403: "에이전트 호출 권한을 확인해 주세요.",
                  404: "운영 엔드포인트를 찾지 못했습니다.", 409: "대화 세션이 만료됐습니다. 새 대화를 시작해 주세요.",
                  429: "호출 한도에 도달했습니다. 잠시 후 다시 보내 주세요."}
        raise AgentError(errors.get(status, f"에이전트 호출에 실패했습니다. (HTTP {status})"), status if status in errors else 502) from None
    except (OSError, ValueError, http.client.HTTPException):
        raise AgentError("연결하지 못했거나 응답 시간이 초과됐습니다.", 504) from None
    if len(raw) > 2097152:
        raise AgentError("응답이 너무 큽니다. 질문을 나누어 보내 주세요.")
    try:
        return extract_reply(json.loads(raw))
    except (ValueError, UnicodeDecodeError):
        raise AgentError("올바른 JSON 응답을 받지 못했습니다.") from None
