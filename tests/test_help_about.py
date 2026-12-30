#!/usr/bin/env python3
"""Help -> About standard (Rasel, 30 Dec 2026) — KirraPlaySuite /
KirraPlay / KirraMedia / KirraCast.

No separate About tab: About lives inside Help with version/build,
mode-aware GitHub repo + KirraSyncAU org, releases/updates, changelog,
issue link, credit (founder/concept/project management Rasel Mahmud;
developers Ashi + Arizrah), MIT, KirraSyncAU@gmail.com, Copy system
info (no secrets), and a small header/footer version that opens it.
This file is synced into each app repo, so it checks whichever of the
suite/client/server/docs surfaces the repo carries.
"""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts):
    path = os.path.join(ROOT, *parts)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return f.read()


NEEDLES = ("⭐ About", "Rasel Mahmud", "Ashi", "Arizrah", "MIT",
           "KirraSyncAU@gmail.com", "Copy system info",
           "github.com/KirraSyncAU", "/releases", "CHANGELOG",
           "/issues", "0.7.7", "0.7.7+20261230")


class HelpAboutTest(unittest.TestCase):
    def check_surface(self, name, text):
        if text is None:
            return
        for needle in NEEDLES:
            self.assertIn(needle, text, "%s missing %r" % (name, needle))

    def test_app_surface(self):
        # Suite static/ or KirraPlay client/: Help area + About inside it.
        html = read("static", "index.html") or read("client", "index.html")
        if html is not None:
            self.check_surface("index.html", html)
            self.assertIn('id="area-help"', html)
            self.assertIn('id="about"', html)
            self.assertIn('id="versionChip"', html)   # header version
            self.assertIn('id="footerVersion"', html)  # footer version
            self.assertIn("Help → About", html)
            # No separate About tab/area.
            self.assertNotIn('data-area="about"', html)
            self.assertNotIn('id="area-about"', html)
            js = read("static", "app.js") or read("client", "app.js")
            self.assertIn("openAbout", js)
            self.assertIn("copySystemInfo", js)
            self.assertIn("no passwords", js.lower())
            for repo in ("KirraPlaySuite", "KirraPlay", "KirraMedia",
                         "KirraCast"):
                self.assertIn(repo, js)  # mode-aware repo map

    def test_server_surface(self):
        app = read("app.py")
        if app is not None:
            self.check_surface("app.py", app)
            self.assertIn("def about_info", app)
            self.assertIn('"about": about_info()', app)
            out = subprocess.run(
                [sys.executable, os.path.join(ROOT, "app.py"), "--about"],
                capture_output=True, text=True, timeout=30,
                env=dict(os.environ, KIRRAPLAY_MODE="media"))
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIn("KirraMedia 0.7.7 (build 0.7.7+20261230)",
                          out.stdout)
            self.assertIn("github.com/KirraSyncAU/KirraMedia", out.stdout)

    def test_docs_surface(self):
        docs = read("docs", "index.html")
        if docs is not None and "⭐ About" in docs:
            self.check_surface("docs/index.html", docs)
            self.assertIn('href="#about"', docs)  # version click -> About
            self.assertIn("❓ Help", docs)

    def test_mock_renderer_about(self):
        mock = read("tools", "mock_renderer.py")
        if mock is not None:
            out = subprocess.run(
                [sys.executable,
                 os.path.join(ROOT, "tools", "mock_renderer.py"),
                 "--about"],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIn("KirraCast", out.stdout)
            self.assertIn("KirraSyncAU@gmail.com", out.stdout)


if __name__ == "__main__":
    unittest.main()
