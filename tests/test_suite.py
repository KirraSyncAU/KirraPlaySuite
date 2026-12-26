#!/usr/bin/env python3
"""Phase 2 step 4 Suite tests — standalone modes, bundle contract,
packaging syntax. No real device or network beyond localhost."""
import json, os, subprocess, sys, tempfile, time, unittest
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts):
    with open(os.path.join(ROOT, *parts)) as f:
        return f.read()


class ModeTest(unittest.TestCase):
    def run_mode(self, mode, port):
        home = tempfile.mkdtemp(prefix="kp-mode-")
        env = dict(os.environ, KIRRAPLAY_HOME=home, KIRRAPLAY_MODE=mode)
        proc = subprocess.Popen(
            [sys.executable, os.path.join(ROOT, "app.py"),
             "--port", str(port)],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(50):
                try:
                    with urllib.request.urlopen(
                            "http://127.0.0.1:%d/api/status" % port,
                            timeout=2) as r:
                        return json.loads(r.read().decode())
                except Exception:
                    time.sleep(0.2)
            self.fail("server did not start in mode %s" % mode)
        finally:
            proc.terminate()
            proc.wait(timeout=10)

    def test_suite_mode(self):
        st = self.run_mode("suite", 18781)
        self.assertEqual(st["mode"], "suite")
        self.assertEqual(st["areas"], ["play", "media", "cast"])
        self.assertEqual(st["default_area"], "play")
        self.assertEqual(st["version"], "0.7.7")

    def test_standalone_cast_mode(self):
        st = self.run_mode("cast", 18782)
        self.assertEqual(st["app"], "KirraCast")
        self.assertEqual(st["areas"], ["cast"])
        self.assertEqual(st["default_area"], "cast")

    def test_bad_mode_falls_back_to_suite(self):
        st = self.run_mode("bogus", 18783)
        self.assertEqual(st["mode"], "suite")


class PackagingTest(unittest.TestCase):
    def test_version_consistent(self):
        self.assertEqual(read("VERSION").strip(), "0.7.7")
        self.assertIn('VERSION = "0.7.7"', read("app.py"))
        bundle = json.loads(read("kirranas-bundle.json"))
        self.assertEqual(bundle["version"], "0.7.7")

    def test_bundle_contract(self):
        b = json.loads(read("kirranas-bundle.json"))
        self.assertEqual(b["port"], 8772)
        self.assertEqual(b["httpsPort"], 8482)
        self.assertFalse(b["installedByDefault"])
        env = b["environment"]
        for key in ("KIRRAPLAY_OIDC_ISSUER", "KIRRAPLAY_OIDC_CLIENT_ID",
                    "KIRRAPLAY_OIDC_CLIENT_SECRET",
                    "KIRRAPLAY_OIDC_REDIRECT_URI",
                    "KIRRAPLAY_OIDC_CA_FILE", "KIRRAPLAY_MODE"):
            self.assertIn(key, env)
        self.assertIn("8482", env["KIRRAPLAY_OIDC_REDIRECT_URI"])
        choices = [c["id"] for c in b["install"]["choices"]]
        self.assertEqual(choices, ["native", "docker"])
        self.assertTrue(b["install"]["updatePreservesDataAndConfig"])
        self.assertIn("update", b["lifecycle"]["actions"])
        for app in b["apps"]:
            self.assertTrue(app["gatekeeper"]["page"])
            self.assertIn("Continue with KirraNAS SSO",
                          app["gatekeeper"]["options"])

    def test_installer_syntax_and_options(self):
        subprocess.run(["bash", "-n", os.path.join(ROOT, "install.sh")],
                       check=True)
        out = subprocess.run(
            ["bash", os.path.join(ROOT, "install.sh"), "--help"],
            capture_output=True, text=True, check=True).stdout
        self.assertIn("--mode", out)
        src = read("install.sh")
        self.assertIn("kirraplaysuite.env", src)
        self.assertIn("EnvironmentFile", src)
        self.assertIn("/api/status", src)  # health check before success

    def test_docker_host_networking_and_health(self):
        compose = read("docker-compose.yml")
        self.assertIn("network_mode: host", compose)
        self.assertIn("KIRRAPLAY_MODE", compose)
        self.assertIn("KIRRAPLAY_OIDC_CA_FILE", compose)
        dockerfile = read("Dockerfile")
        self.assertIn("HEALTHCHECK", dockerfile)
        self.assertIn("KIRRAPLAY_MODE=suite", dockerfile)

    def test_docs_cover_modes_and_ports(self):
        for doc in ("README.md", "docs/USER-GUIDE.md",
                    "docs/KIRRANAS-BUNDLE.md"):
            self.assertIn("KIRRAPLAY_MODE", read(doc), doc)
        self.assertIn("8772", read("docs/KIRRANAS-BUNDLE.md"))
        self.assertIn("8482", read("docs/KIRRANAS-BUNDLE.md"))


if __name__ == "__main__":
    unittest.main()
