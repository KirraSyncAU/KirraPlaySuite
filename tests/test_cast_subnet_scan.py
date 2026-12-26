#!/usr/bin/env python3
"""KirraCast wide-network subnet scan tests (mocked probing, no real LAN)."""
import http.cookiejar, json, os, shutil, subprocess, sys, tempfile
import time, unittest, urllib.error, urllib.request
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import app  # noqa: E402

APP_PORT = 18779
BASE = "http://127.0.0.1:%d" % APP_PORT


def dev(name, url):
    return {"id": "uuid:" + name, "name": name, "model": "Mock",
            "kind": "speaker", "description_url": url,
            "avtransport_url": url + "/avt", "rendering_url": "",
            "connection_url": "", "sink_protocols": ""}


class ParseTest(unittest.TestCase):
    def test_blank_is_default(self):
        self.assertEqual(app.parse_scan_subnets(""), ([], []))
        self.assertEqual(app.parse_scan_subnets(None), ([], []))
        self.assertEqual(app.parse_scan_subnets("  , "), ([], []))

    def test_two_subnets_and_single_address(self):
        nets, hosts = app.parse_scan_subnets(
            "192.168.11.0/24, 192.168.22.0/24")
        self.assertEqual([str(n) for n in nets],
                         ["192.168.11.0/24", "192.168.22.0/24"])
        self.assertEqual(len(hosts), 508)
        self.assertIn("192.168.22.110", hosts)
        nets, hosts = app.parse_scan_subnets("10.0.0.5")
        self.assertEqual(hosts, ["10.0.0.5"])
        # Overlapping entries dedupe.
        _, hosts = app.parse_scan_subnets("192.168.11.0/30, 192.168.11.1")
        self.assertEqual(len(hosts), 2)

    def test_rejects_public_wide_and_garbage(self):
        for bad in ("8.8.8.0/24", "192.168.0.0/16", "not-a-subnet",
                    "192.168.11.0/33", "::1/128"):
            with self.assertRaises(ValueError, msg=bad):
                app.parse_scan_subnets(bad)


class WideScanTest(unittest.TestCase):
    def run_scan(self, hosts, probe, multicast, cancelled=False):
        state = {"id": "t", "status": "running", "subnets": "x",
                 "total": len(hosts), "checked": 0, "found": 0,
                 "percent": 0, "devices": [], "error": "",
                 "cancelled": cancelled}
        remembered = []
        with mock.patch.object(app, "probe_host", side_effect=probe), \
                mock.patch.object(app, "ssdp_discover",
                                  return_value=multicast), \
                mock.patch.object(app, "remember_device",
                                  side_effect=remembered.append):
            app._run_cast_scan(hosts, state)
        return state, remembered

    def test_merges_and_dedupes_with_multicast(self):
        wide = dev("Den", "http://192.168.22.110:1400/xml/device_description.xml")
        other = dev("Kitchen", "http://192.168.11.50:1400/xml/device_description.xml")
        def probe(host):
            return [wide] if host == "192.168.22.110" else []
        state, remembered = self.run_scan(
            ["192.168.22.109", "192.168.22.110"], probe, [wide, other])
        self.assertEqual(state["status"], "done")
        self.assertEqual(state["percent"], 100)
        self.assertEqual(state["checked"], 2)
        self.assertEqual(state["found"], 2)          # Den not doubled
        self.assertEqual(len(remembered), 2)

    def test_cancel_stops_and_reports(self):
        def probe(host):
            time.sleep(0.05)
            return []
        state, _ = self.run_scan(["192.168.22.%d" % i for i in range(1, 40)],
                                 probe, [], cancelled=True)
        self.assertEqual(state["status"], "cancelled")

    def test_ui_ids_present(self):
        html = open(os.path.join(ROOT, "static/index.html")).read()
        js = open(os.path.join(ROOT, "static/app.js")).read()
        for marker in ("scanSubnets", "scanSettingsForm", "castScanProgress",
                       "castScanBar", "castScanCancel",
                       "192.168.22.0/24", "Leave blank for this network only"):
            self.assertIn(marker, html)
        for marker in ("/api/cast/scan-settings", "/api/cast/discover/",
                       "loadScanSettings", "pollCastScan"):
            self.assertIn(marker, js)


class Client:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar))

    def call(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(BASE + path, data=data, method=method)
        if data:
            req.add_header("Content-Type", "application/json")
        try:
            with self.opener.open(req, timeout=20) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")


class EndpointTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kirracast-subnet-")
        env = dict(os.environ, KIRRAPLAY_HOME=os.path.join(cls.tmp, "data"))
        cls.server = subprocess.Popen(
            [sys.executable, os.path.join(ROOT, "app.py"),
             "--port", str(APP_PORT), "--host", "127.0.0.1"],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        cls.client = Client()
        for _ in range(60):
            try:
                cls.client.call("GET", "/api/status")
                break
            except Exception:
                time.sleep(0.25)
        cls.client.call("POST", "/api/setup",
                        {"username": "rasel", "password": "test-password-1"})

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_settings_save_validate_and_scan_job(self):
        c = self.client
        status, data = c.call("GET", "/api/cast/scan-settings")
        self.assertEqual((status, data["subnets"]), (200, ""))
        status, data = c.call("POST", "/api/cast/scan-settings",
                              {"subnets": "8.8.8.0/24"})
        self.assertEqual(status, 400)
        self.assertIn("private", data["error"])
        # Tiny private subnet: real probing of 2 unroutable-ish hosts,
        # bounded by short timeouts; job must finish with progress.
        status, data = c.call("POST", "/api/cast/discover",
                              {"subnets": "192.168.99.0/30"})
        self.assertEqual(status, 200, data)
        self.assertEqual(data["total"], 2)
        for _ in range(80):
            status, state = c.call("GET", "/api/cast/discover/" + data["scan_id"])
            if state["status"] != "running":
                break
            time.sleep(0.25)
        self.assertEqual(state["status"], "done", state)
        self.assertEqual(state["percent"], 100)
        self.assertEqual(state["checked"], 2)
        status, data = c.call("GET", "/api/cast/scan-settings")
        self.assertEqual(data["subnets"], "192.168.99.0/30")  # saved
        # Clearing returns to default scan settings.
        status, data = c.call("POST", "/api/cast/scan-settings",
                              {"subnets": ""})
        self.assertEqual((status, data["subnets"], data["hosts"]), (200, "", 0))


if __name__ == "__main__":
    unittest.main()
