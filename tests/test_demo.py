import json
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch
from backend.config import ConfigError, load_config, save_config, public_config, validate
from backend.agent import AgentError, extract_reply, call_agent
from backend.demo import demo_reply
from backend.http import DemoServer
import launch


class ConfigTests(unittest.TestCase):
    def test_default_demo_and_private_key(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"agent.local.json"
            self.assertEqual(load_config(path)["mode"],"demo")
            data={"mode":"live","endpoint":"https://agent.example.com/agent/v1/run","api_key":"test-secret","timeout_seconds":150}
            saved=save_config(data,path)
            self.assertNotIn("test-secret",json.dumps(public_config(saved)))
            self.assertEqual(load_config(path)["api_key"],"test-secret")
            saved=save_config({**data,"api_key":""},path)
            self.assertEqual(saved["api_key"],"test-secret")
            with self.assertRaises(ConfigError):
                save_config({**data,"endpoint":"https://other.example.com/agent/v1/run","api_key":""},path)

    def test_invalid_config(self):
        for data in ([],{"mode":"live"},{"mode":"wrong"},{"endpoint":"http://host/agent/v1/run"},{"endpoint":"https://user:secret@host/agent/v1/run"},{"api_key":"a\nb"},{"timeout_seconds":True}):
            with self.subTest(data=data),self.assertRaises(ConfigError):
                validate(data)

    def test_demo_session_and_sources(self):
        text,session=demo_reply("서울 용두동에 가로수가 쓰러졌어요")
        self.assertIn("가로수",text)
        self.assertTrue(session.startswith("demo-"))
        self.assertEqual(demo_reply("사진을 내래요",session)[1],session)
        self.assertIn("연결하지 않았습니다",demo_reply("법령 근거 좀")[0])

    def test_preserves_live_answer(self):
        text="## 원문\n\n공백  유지\n"
        response={"session_id":"s1","outputs":[{"outputs":[{"results":{"message":{"text":text}}}]}]}
        self.assertEqual(extract_reply(response),(text,"s1"))
        for bad in ({},{"outputs":[]},{"outputs":[{"outputs":[]}]}):
            with self.assertRaises(AgentError):extract_reply(bad)


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.config_patch=patch("backend.http.load_config",return_value={"mode":"demo","endpoint":"","api_key":"","timeout_seconds":150})
        self.config_patch.start()
        self.server=DemoServer(("127.0.0.1",0))
        self.base=f"http://127.0.0.1:{self.server.server_port}"
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()

    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.config_patch.stop()

    def post(self,data,origin=None):
        req=urllib.request.Request(self.base+"/api/chat",json.dumps(data).encode(),{"Content-Type":"application/json","Origin":origin or self.base},method="POST")
        try:
            with urllib.request.urlopen(req) as res:return res.status,json.load(res)
        except urllib.error.HTTPError as error:return error.code,json.load(error)

    def test_launcher_recognizes_its_server(self):
        self.assertTrue(launch.running_demo(self.base))

    def test_demo_no_network_and_session(self):
        with patch("backend.http.call_agent") as live:
            status,data=self.post({"message":"공사장 소음과 먼지"})
            self.assertEqual(status,200);self.assertEqual(data["source"],"demo")
            self.assertEqual(self.post({"message":"고마워","session_id":data["session_id"]})[1]["session_id"],data["session_id"])
            live.assert_not_called()

    def test_invalid_and_cross_origin(self):
        self.assertEqual(self.post({"message":"hello"},"https://foreign.example")[0],403)
        for message in ("",None,"x"*10001):
            self.assertEqual(self.post({"message":message})[0],400)

    def test_live_failure_does_not_fall_back(self):
        live={"mode":"live","endpoint":"https://agent.example.com/agent/v1/run","api_key":"secret","timeout_seconds":150}
        with patch("backend.http.load_config",return_value=live),patch("backend.http.call_agent",side_effect=AgentError("인증 오류",401)):
            status,data=self.post({"message":"hello"})
            self.assertEqual(status,401);self.assertNotIn("reply",data);self.assertNotIn("secret",str(data))

    def test_static_paths_and_config_are_not_exposed(self):
        for path in ("/config/agent.local.json","/../config/agent.local.json","/%2e%2e/config/agent.local.json"):
            with self.assertRaises(urllib.error.HTTPError) as error:urllib.request.urlopen(self.base+path)
            self.assertEqual(error.exception.code,404)
        with urllib.request.urlopen(self.base+"/") as response:
            self.assertIn(b"Talk Demo",response.read())


class LauncherTests(unittest.TestCase):
    def test_running_instance_is_reused(self):
        with patch("launch.running_demo", return_value=True), patch("launch.webbrowser.open") as browser, patch("launch.DemoServer") as server:
            self.assertEqual(launch.main(), 0)
            server.assert_not_called()
            browser.assert_called_once_with("http://127.0.0.1:8765/")

    def test_unrelated_port_owner_is_not_reused(self):
        with patch("launch.running_demo", return_value=False), patch("launch.webbrowser.open") as browser, patch("launch.DemoServer", side_effect=OSError("busy")):
            self.assertEqual(launch.main(), 1)
            browser.assert_not_called()


if __name__=="__main__":
    unittest.main()
