"""HTTPS proxy / Gatekeeper iframe regressions (31 Dec 2026):
forwarded host/proto public base, SameSite=None;Secure session cookie
behind proxy, deno in data-folder tools found for yt-dlp."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class FakeHandler:
    _cookie_attrs = app.Handler._cookie_attrs
    public_base = app.Handler.public_base
    def __init__(self, headers):
        self.headers = headers
        self.server = type("S", (), {"server_address": ("127.0.0.1", 8772)})()

class HttpsProxyAuthTest(unittest.TestCase):
    def test_public_base_forwarded_https(self):
        h = FakeHandler({"Host": "127.0.0.1:8772",
                         "X-Forwarded-Host": "192.168.11.12:8482",
                         "X-Forwarded-Proto": "https"})
        # configured env wins when set; clear it for this check
        old = os.environ.pop("KIRRAPLAY_PUBLIC_URL", None)
        try:
            self.assertEqual(h.public_base(), "https://192.168.11.12:8482")
        finally:
            if old: os.environ["KIRRAPLAY_PUBLIC_URL"] = old
    def test_cookie_attrs(self):
        self.assertEqual(FakeHandler({"X-Forwarded-Proto": "https"})._cookie_attrs(),
                         "SameSite=None; Secure")
        self.assertEqual(FakeHandler({})._cookie_attrs(), "SameSite=Lax")
    def test_js_runtime_data_tools(self):
        tools = os.path.join(app.HOME, "tools"); os.makedirs(tools, exist_ok=True)
        fake = os.path.join(tools, "deno")
        created = not os.path.exists(fake)
        if created:
            open(fake, "w").write("#!/bin/sh\n"); os.chmod(fake, 0o755)
        try:
            name, path = app.js_runtime_path()
            self.assertEqual(name, "deno"); self.assertTrue(path)
            self.assertIn("--js-runtimes", app.ytdlp_common_args())
        finally:
            if created: os.remove(fake)
    def test_status_reports_js_runtime(self):
        st = app.ytdlp_status()
        self.assertIn("js_runtime", st)

if __name__ == "__main__":
    unittest.main()
