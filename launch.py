"""Start the local demo, or open the instance already running on port 8765."""
import json
import threading
import urllib.error
import urllib.request
import webbrowser
from backend.http import DemoServer

PORT = 8765
BASE = f"http://127.0.0.1:{PORT}"


def running_demo(base):
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(base + "/api/status", timeout=1) as response:
            data = json.loads(response.read(8192))
            return isinstance(data, dict) and data.get("service") == "talk-demo"
    except (OSError, urllib.error.URLError, ValueError):
        return False


def main():
    if running_demo(BASE):
        print("이미 실행 중인 데모를 엽니다.", flush=True)
        webbrowser.open(BASE + "/")
        return 0
    try:
        server = DemoServer(("127.0.0.1", PORT))
    except OSError:
        print(f"{PORT} 포트를 다른 프로그램이 사용 중이거나 서버를 열 수 없습니다.", flush=True)
        print("포트를 사용하는 프로그램을 확인한 뒤 다시 실행해 주세요.", flush=True)
        return 1
    print(f"민원 핑퐁 종결자: {BASE}/", flush=True)
    print("서버를 종료하려면 이 창을 닫거나 Ctrl+C를 누르세요.", flush=True)
    browser = threading.Timer(0.4, webbrowser.open, args=(BASE + "/",))
    browser.daemon = True
    browser.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        browser.cancel()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
