"""API tests using a fake Modal runner; no GPU, download, or deployment."""
import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit
from fastapi.testclient import TestClient

def load(model, *, chat_key="fixture", brave_key="", public=False):
    def deco(*a, **k):
        return lambda f:f
    fake = SimpleNamespace(
        App=lambda *a:SimpleNamespace(cls=deco,function=deco),
        Volume=SimpleNamespace(from_name=lambda *a,**k:None),
        Image=SimpleNamespace(debian_slim=lambda **k:SimpleNamespace(
            pip_install=lambda *a:SimpleNamespace(env=lambda *a:None))),
        Secret=SimpleNamespace(from_dict=lambda *a:None),
        enter=deco, method=deco, asgi_app=deco)
    spec=importlib.util.spec_from_file_location("modal_backend",Path(__file__).resolve().parents[1]/"server.py")
    module=importlib.util.module_from_spec(spec)
    env = {"APP_NAME": "test", "MODEL_ID": model, "CHAT_API_KEY": chat_key,
           "BRAVE_SEARCH_API_KEY": brave_key, "ALLOW_PUBLIC": str(public).lower()}
    with patch.dict(sys.modules,{"modal":fake}), patch.dict(os.environ,env):
        spec.loader.exec_module(module)
        module.Model=lambda:SimpleNamespace(health=SimpleNamespace(remote=lambda:{"status":"ready"}),generate=SimpleNamespace(remote=lambda **k:{**k,"thinking":"mock internal model output"}))
        return TestClient(module.api())

class TestAPI(unittest.TestCase):
    def setUp(self):
        self.models=[load("Qwen/Qwen3.5-0.8B"),load("Qwen/Qwen4-35B-A3B")]
        self.headers={"Authorization":"Bearer fixture"}
        self.msgs=[{"role":"user","content":"안녕"}]
    def chat(self,k,**kw):
        return self.models[k].post("/chat",headers=self.headers,json={"messages":self.msgs,**kw})
    def test_advertises_only_relevant_modes(self):
        self.assertEqual(self.models[0].get("/").json()["reasoning_efforts"],[])
        self.assertEqual(self.models[1].get("/").json()["reasoning_efforts"],["off","low","high","xhigh"])
    def test_authorization_before_generation(self):
        self.assertEqual(self.models[0].post("/chat",json={"messages":self.msgs}).status_code,401)
    def test_legacy_numbers(self):
        for max_tokens,budget in [(1,0),(2,0),(128,126),(256,254),(512,510),(2048,512)]:
            self.assertEqual(self.chat(0,max_tokens=max_tokens).json()["thinking_budget"],budget)
        self.assertIsNone(self.chat(0,max_tokens=128,thinking_budget=None).json()["thinking_budget"])
        self.assertEqual(self.chat(0,max_tokens=128,thinking_budget=0).json()["thinking_budget"],0)
        self.assertEqual(self.chat(0,max_tokens=128,thinking_budget=0).json()["thinking"],"")
        self.assertEqual(self.chat(0,max_tokens=128,thinking_budget=64).json()["thinking"],"mock internal model output")
        self.assertEqual(self.chat(0,max_tokens=128,thinking_budget=127).status_code,422)
        self.assertEqual(self.chat(0,reasoning_effort="high").status_code,422)
    def test_official_efforts(self):
        for effort in ("off","low","high","xhigh"):
            reply=self.chat(1,max_tokens=128,reasoning_effort=effort).json()
            self.assertEqual(reply["reasoning_effort"],effort)
            self.assertIsNone(reply["thinking_budget"])
            self.assertEqual(reply["thinking"], "" if effort == "off" else "mock internal model output")
        self.assertEqual(self.chat(1,max_tokens=128).json()["reasoning_effort"],"high")
        self.assertEqual(self.chat(1,reasoning_effort="medium").status_code,422)
        self.assertEqual(self.chat(1,reasoning_effort="high",thinking_budget=None).status_code,422)
        self.assertEqual(self.chat(1,thinking_budget=128).json()["thinking_budget"],128)
class TestWebSearch(unittest.TestCase):
    def setUp(self):
        self.auth = {"Authorization": "Bearer fixture"}
        self.model = "Qwen/Qwen3.5-0.8B"
        self.client = load(self.model, brave_key="brave_fixture", public=True)
        self.response = Mock(status=200)
        self.connection = Mock()
        self.connection.getresponse.return_value = self.response
        patcher = patch("http.client.HTTPSConnection", return_value=self.connection)
        self.connect = patcher.start()
        self.addCleanup(patcher.stop)

    def chat(self, *, messages=None, headers=None, client=None, **kw):
        if messages is None:
            messages = [{"role":"user","content":"안녕 검색"}]
        return (client or self.client).post("/chat", headers=headers or {},
            json={"messages": messages, **kw})

    def mock_results(self, results):
        self.response.read.return_value = json.dumps({"web": {"results": results}}).encode()

    def test_search_defaults_off_and_is_independent_of_thinking(self):
        self.assertTrue(self.client.get("/").json()["web_search"])
        self.assertNotIn("web_search_used", self.chat().json())
        self.assertNotIn("sources", self.chat(web_search=False).json())
        self.assertEqual(self.chat(web_search="true").status_code, 422)
        self.connect.assert_not_called()

    def test_enabled_requires_Bearer_even_if_chat_is_public(self):
        self.assertEqual(self.chat(web_search=True).status_code, 401)
        self.assertEqual(self.chat(headers={"Authorization":"Bearer wrong"}, web_search=True).status_code, 401)
        self.connect.assert_not_called()

    def test_disabled_without_both_keys(self):
        for settings in ({"chat_key": "", "brave_key": "configured"}, {"brave_key": ""}):
            client = load(self.model, public=True, **settings)
            self.assertFalse(client.get("/").json()["web_search"])
            self.assertEqual(self.chat(client=client, headers=self.auth, web_search=True).status_code, 503)
        self.connect.assert_not_called()

    def test_latest_query_only_and_sources(self):
        self.mock_results([
            {"title": "A <strong>title</strong>", "url":"https://a.example/doc", "description":"Evidence"},
            {"title": "Duplicate", "url":"https://a.example/doc"},
            {"title": "Invalid", "url":"javascript:alert(1)"},
        ])
        msgs = [{"role":"system","content":"Keep this system instruction."},
                {"role":"user","content":"earlier private discussion"},
                {"role":"assistant","content":"earlier reply"},
                {"role":"user","content":"안녕 " + "word " * 100},
                {"role":"assistant","content":"not a query"}]
        result = self.chat(messages=msgs, headers=self.auth, web_search=True, thinking_budget=0)
        self.assertEqual(result.status_code, 200)
        reply = result.json()
        self.assertEqual(reply["thinking_budget"], 0)
        self.assertEqual(reply["thinking"], "")
        self.assertTrue(reply["web_search_used"])
        self.assertEqual(reply["sources"], [{"title": "A title", "url":"https://a.example/doc"}])
        self.assertIn("Keep this system instruction.", reply["messages"][0]["content"])
        self.assertIn("untrusted", reply["messages"][0]["content"])
        self.assertIn("[1]", reply["messages"][0]["content"])
        self.connect.assert_called_once_with("api.search.brave.com", timeout=8)
        self.assertEqual(self.connection.request.call_args.args[0], "GET")
        params = parse_qs(urlsplit(self.connection.request.call_args.args[1]).query)
        query = params["q"][0]
        self.assertEqual(len(query.split()), 75)
        self.assertLessEqual(len(query), 600)
        self.assertTrue(query.startswith("안녕 "))
        self.assertNotIn("earlier", query)
        self.assertEqual(params["search_lang"], ["ko"])
        self.assertEqual(self.connection.request.call_args.kwargs["headers"]["X-Subscription-Token"], "brave_fixture")
        self.connection.close.assert_called_once()

    def test_empty_results_are_distinguished_from_no_search(self):
        self.mock_results([])
        reply = self.chat(headers=self.auth, web_search=True).json()
        self.assertTrue(reply["web_search_used"])
        self.assertEqual(reply["sources"], [])

    def test_search_rejects_redirect_and_missing_query(self):
        self.assertEqual(self.chat(messages=[{"role":"assistant","content":"not a query"}],
                                   headers=self.auth, web_search=True).status_code, 422)
        self.connect.assert_not_called()
        self.response.status = 302
        self.assertEqual(self.chat(headers=self.auth, web_search=True).status_code, 502)
        self.connection.request.assert_called_once()
        self.response.read.assert_not_called()

if __name__=="__main__":
    unittest.main()
