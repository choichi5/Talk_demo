"""Loopback-only UI server. API secrets stay in the ignored local JSON file."""
import argparse
import json
import mimetypes
from pathlib import Path
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from .config import ConfigError, load_config, save_config, public_config
from .agent import AgentError, call_agent
from .demo import demo_reply

WEB = Path(__file__).resolve().parents[1] / "app"


class DemoServer(ThreadingHTTPServer):
    daemon_threads = True
    def __init__(self, address):
        self.request_lock = threading.Lock()
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def local_request(self):
        host = self.headers.get("Host", "")
        allowed = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
        return host in allowed and self.headers.get("Origin", "http://" + host) == "http://" + host

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; font-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        super().end_headers()

    def json(self, status, data):
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if not self.local_request():
            return self.json(403, {"error": "로컬 화면에서만 접근할 수 있습니다."})
        path = urllib.parse.urlsplit(self.path).path
        if path == "/api/status":
            try:
                return self.json(200, {"service": "talk-demo", **public_config(load_config())})
            except ConfigError as error:
                return self.json(400, {"error": str(error)})
        target = (WEB / (urllib.parse.unquote(path).lstrip("/") or "index.html")).resolve()
        if not target.is_relative_to(WEB) or not target.is_file():
            return self.json(404, {"error": "없는 경로입니다."})
        raw = target.read_bytes()
        media = "text/javascript" if target.suffix == ".js" else mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", media + ("; charset=utf-8" if media.startswith("text/") else ""))
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        if not self.local_request():
            return self.json(403, {"error": "로컬 화면에서만 설정·호출할 수 있습니다."})
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return self.json(415, {"error": "JSON 요청이 필요합니다."})
        locked = False
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 65536:
                return self.json(413, {"error": "요청이 비어 있거나 너무 큽니다."})
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError()
            locked = self.server.request_lock.acquire(blocking=False)
            if not locked:
                return self.json(409, {"error": "앞선 답변을 기다린 뒤 다시 보내 주세요."})
            if self.path == "/api/settings":
                return self.json(200, public_config(save_config(data)))
            if self.path != "/api/chat":
                return self.json(404, {"error": "없는 경로입니다."})
            message, session = data.get("message"), data.get("session_id")
            if not isinstance(message, str) or not message.strip() or len(message) > 10000:
                return self.json(400, {"error": "메시지를 1~10,000자로 입력해 주세요."})
            if session is not None and (not isinstance(session, str) or len(session) > 200):
                return self.json(400, {"error": "대화 세션 형식을 확인해 주세요."})
            config = load_config()
            start = time.monotonic()
            if config["mode"] == "demo":
                reply, session = demo_reply(message, session)
            else:
                if session and session.startswith("demo-"):
                    session = None
                reply, session = call_agent(config, message, session)
            return self.json(200, {"reply": reply, "session_id": session, "source": config["mode"],
                                   "elapsed_ms": round((time.monotonic()-start)*1000)})
        except ConfigError as error:
            self.json(400, {"error": str(error)})
        except AgentError as error:
            self.json(error.status, {"error": str(error)})
        except (ValueError, UnicodeDecodeError):
            self.json(400, {"error": "입력 형식을 확인해 주세요."})
        except OSError:
            self.json(500, {"error": "로컬 파일 또는 연결을 확인해 주세요."})
        finally:
            if locked:
                self.server.request_lock.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = DemoServer(("127.0.0.1", args.port))
    print(f"Talk demo: http://127.0.0.1:{args.port}/", flush=True)
    print("Ctrl+C to stop. Builder settings are not changed.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
