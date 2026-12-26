#!/usr/bin/env python3
"""Regression: unauthenticated landing must not show app shell/modals.

Rasel screenshot 26 Dec 2026 (v0.5.0): "Play on... Loading rooms..."
and "Loading folders..." stuck over the app while needs_setup=true,
user=null and the APIs returned 401 instantly. Root cause: author
display:flex on .modal-backdrop overrode the UA [hidden] rule, and
401s were only handled when state.user was already set.
"""
import json, os, subprocess, sys, tempfile, time, unittest
import urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 18791
BASE = "http://127.0.0.1:%d" % PORT


def read(*parts):
    with open(os.path.join(ROOT, *parts)) as f:
        return f.read()


class StaticLandingTest(unittest.TestCase):
    def test_hidden_always_wins_over_display_flex(self):
        css = read("static", "style.css")
        self.assertIn("[hidden]{display:none!important}", css)
        # modals start hidden in markup
        html = read("static", "index.html")
        for modal in ("folderModal", "playlistModal", "playOnModal"):
            self.assertIn('id="%s" class="modal-backdrop" hidden' % modal, html)
        self.assertIn('id="appView" hidden', html)
        self.assertIn('id="landingMessage"', html)

    def test_boot_and_401_return_to_landing(self):
        js = read("static", "app.js")
        self.assertIn("if (!state.user || status.needs_setup) { showLogin(); }", js)
        self.assertIn("res.status === 401 && !authAttempt", js)
        self.assertIn("showLogin('Please sign in first", js)
        self.assertIn("function closeAllModals()", js)
        # loading states resolve to error, not spin forever
        self.assertIn("Could not load rooms: ", js)
        self.assertIn("result === null", js)
        self.assertIn("timeout: 10000", js)  # folder browse


class LiveUnauthenticatedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = tempfile.mkdtemp(prefix="kp-landing-")
        env = dict(os.environ, KIRRAPLAY_HOME=cls.home)
        cls.proc = subprocess.Popen(
            [sys.executable, os.path.join(ROOT, "app.py"),
             "--port", str(PORT), "--host", "127.0.0.1"],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try:
                with urllib.request.urlopen(BASE + "/api/status", timeout=2) as r:
                    cls.status = json.loads(r.read().decode())
                    return
            except Exception:
                time.sleep(0.2)
        raise RuntimeError("server did not start")

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(timeout=10)

    def get(self, path):
        try:
            with urllib.request.urlopen(BASE + path, timeout=5) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def test_fresh_server_needs_setup_no_user(self):
        self.assertTrue(self.status["needs_setup"])
        self.assertIsNone(self.status["user"])

    def test_rooms_and_browse_401_immediately(self):
        for path in ("/api/cast/rooms", "/api/browse?path="):
            start = time.time()
            code, _ = self.get(path)
            self.assertEqual(code, 401, path)
            self.assertLess(time.time() - start, 5, path)

    def test_served_shell_has_hidden_fix(self):
        code, css = self.get("/style.css")
        self.assertEqual(code, 200)
        self.assertIn("[hidden]{display:none!important}", css)
        code, sw = self.get("/sw.js")
        self.assertIn("kirraplay-suite-shell-v12", sw)


if __name__ == "__main__":
    unittest.main()
