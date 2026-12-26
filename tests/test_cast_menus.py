#!/usr/bin/env python3
"""KirraCast TV scan + 3-dot menus + plain subnet UI tests."""
import os, sys, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import app  # noqa: E402


def dev(name, kind):
    return {"id": "uuid:" + name, "name": name, "model": "Mock",
            "kind": kind, "description_url": "http://x/" + name}


class KindCountsTest(unittest.TestCase):
    def test_counts_split_tv_speaker(self):
        counts = app.kind_counts([dev("Den", "speaker"), dev("Lounge", "tv"),
                                  dev("Kitchen", "speaker")])
        self.assertEqual(counts, {"found": 3, "found_tvs": 1,
                                  "found_speakers": 2})
        self.assertEqual(app.kind_counts([])["found_tvs"], 0)

    def test_wide_scan_covers_tvs_and_records_last_scan(self):
        tv = dev("Lounge TV", "tv")
        state = {"id": "t", "status": "running", "subnets": "192.168.22.0/24",
                 "total": 1, "checked": 0, "found": 0, "percent": 0,
                 "focus": "tvs", "found_tvs": 0, "found_speakers": 0,
                 "devices": [], "error": "", "cancelled": False}
        recorded = {}
        with mock.patch.object(app, "probe_host", return_value=[tv]), \
                mock.patch.object(app, "ssdp_discover", return_value=[]), \
                mock.patch.object(app, "remember_device"), \
                mock.patch.object(app, "record_last_scan",
                                  side_effect=lambda f, d, s: recorded.update(
                                      focus=f, kinds=[x["kind"] for x in d],
                                      subnets=s) or {"found": 1}):
            app._run_cast_scan(["192.168.22.50"], state)
        self.assertEqual(state["status"], "done")
        self.assertEqual((state["found_tvs"], state["found_speakers"]), (1, 0))
        self.assertEqual(state["devices"][0]["kind"], "tv")
        self.assertEqual(recorded, {"focus": "tvs", "kinds": ["tv"],
                                    "subnets": "192.168.22.0/24"})


class UiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = open(os.path.join(ROOT, "static/index.html")).read()
        cls.js = open(os.path.join(ROOT, "static/app.js")).read()
        cls.css = open(os.path.join(ROOT, "static/style.css")).read()

    def test_explicit_speaker_and_tv_scan(self):
        for marker in ("scanSpeakersBtn", "Scan for speakers",
                       "scanTvsBtn", "Scan for TVs",
                       "Scan for speakers &amp; TVs"):
            self.assertIn(marker, self.html)
        for marker in ("runCastScan('speakers'", "runCastScan('tvs'",
                       "scanFocusResult", "found_tvs", "found_speakers"):
            self.assertIn(marker, self.js)

    def test_plain_subnet_field_save_scan_saved_last(self):
        for marker in ("Scan extra subnets (optional)",
                       "Leave blank for this network only. Example for "
                       "second network: 192.168.22.0/24",
                       'id="scanNowBtn"', ">Scan now</button>",
                       'id="lastScanResult"'):
            self.assertIn(marker, self.html)
        self.assertIn(">Save</button>", self.html)
        for marker in ("showScanSettings", "Saved: blank — this network only.",
                       "scanResultText", "Last scan"):
            self.assertIn(marker, self.js)

    def test_device_three_dot_menu(self):
        for marker in ("data-menu-toggle", "⋮", "data-device-add-room",
                       "Add to ", "data-device-create-room",
                       "Create room with this device", "data-device-volume",
                       "data-device-diagnostics", "data-room-rename",
                       "data-room-forget"):
            self.assertIn(marker, self.js)

    def test_room_three_dot_menu(self):
        for marker in ("data-kroom-members", "Members", "data-kroom-preset",
                       "Save as preset", "data-kroom-delete", "Delete room",
                       "data-kroom-rename"):
            self.assertIn(marker, self.js)
        self.assertIn(".menu-item", self.css)
        self.assertIn("min-height: 2.75rem", self.css)  # touch friendly


if __name__ == "__main__":
    unittest.main()
