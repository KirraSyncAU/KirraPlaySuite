#!/usr/bin/env python3
"""KirraCast room/group edit: rename, members bulk, reorder, UI markers."""
import http.cookiejar, json, os, shutil, sqlite3, subprocess, sys, tempfile
import time, unittest, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import app  # noqa: E402


class RoomEditTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        app.HOME = self.tmp.name
        app.DB_PATH = os.path.join(self.tmp.name, "t.db")
        app.init_db()
        with app.db() as c:
            for i, name in enumerate(("Den", "Kitchen", "LinuxTV")):
                c.execute("INSERT INTO devices(id,name,description_url,kind)"
                          " VALUES(?,?,?,?)",
                          ("uuid:" + name, name, "http://x/" + name,
                           "tv" if name == "LinuxTV" else "speaker"))
            for i, name in enumerate(("Downstairs", "Upstairs")):
                c.execute("INSERT INTO kirra_rooms(name,created_at,sort_order)"
                          " VALUES(?,?,?)", (name, 1, i))

    def tearDown(self):
        self.tmp.cleanup()

    def room(self, name):
        return [r for r in app.kirra_rooms() if r["name"] == name][0]

    def test_bulk_members_order_and_reorder(self):
        rid = self.room("Downstairs")["id"]
        # Simulate bulk edit endpoint logic via direct ordered inserts is
        # covered live below; here verify ordering reads back.
        with app.db() as c:
            for i, d in enumerate(("uuid:Kitchen", "uuid:Den", "uuid:LinuxTV")):
                c.execute("INSERT INTO kirra_room_members VALUES(?,?,?)",
                          (rid, d, i))
        self.assertEqual(self.room("Downstairs")["members"],
                         ["uuid:Kitchen", "uuid:Den", "uuid:LinuxTV"])
        enriched = app.kirra_rooms_enriched([])
        down = [r for r in enriched if r["id"] == rid][0]
        self.assertEqual(down["online_count"], 0)
        self.assertEqual(len(down["member_names"]), 3)

    def test_group_list_order_by_sort_order(self):
        with app.db() as c:
            c.execute("UPDATE kirra_rooms SET sort_order=1 WHERE name='Downstairs'")
            c.execute("UPDATE kirra_rooms SET sort_order=0 WHERE name='Upstairs'")
        self.assertEqual([r["name"] for r in app.kirra_rooms()],
                         ["Upstairs", "Downstairs"])


class UiTest(unittest.TestCase):
    def test_edit_group_ui_markers(self):
        js = open(os.path.join(ROOT, "static/app.js")).read()
        for marker in ("Edit group", "data-kroom-edit", "data-kroom-edit-save",
                       "Save group", "data-kroom-move", "Move group up",
                       "Move group down", "data-kroom-member-move",
                       "coordinator", "device_ids", "'reorder'",
                       "Members: ", "online_count"):
            self.assertIn(marker, js)


class LiveRoomEditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kirracast-roomedit-")
        env = dict(os.environ, KIRRAPLAY_HOME=os.path.join(cls.tmp, "data"))
        cls.db_path = os.path.join(cls.tmp, "data", "kirraplaysuite.db")
        cls.server = subprocess.Popen(
            [sys.executable, os.path.join(ROOT, "app.py"),
             "--port", "18783", "--host", "127.0.0.1"],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        cls.jar = http.cookiejar.CookieJar()
        cls.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(cls.jar))
        for _ in range(60):
            try:
                cls.call("GET", "/api/status"); break
            except Exception:
                time.sleep(0.25)
        status, _ = cls.call("POST", "/api/setup",
                             {"username": "rasel", "password": "test-password-1"})
        assert status == 200, status
        with sqlite3.connect(cls.db_path) as c:
            for name in ("Den", "Kitchen", "LinuxTV"):
                c.execute("INSERT INTO devices(id,name,description_url,kind)"
                          " VALUES(?,?,?,?)",
                          ("uuid:" + name, name, "http://127.0.0.1/" + name,
                           "tv" if name == "LinuxTV" else "speaker"))

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def call(cls, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request("http://127.0.0.1:18783" + path,
                                     data=data, method=method)
        if data:
            req.add_header("Content-Type", "application/json")
        try:
            with cls.opener.open(req, timeout=20) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def test_create_edit_reorder_delete_group(self):
        _, a = self.call("POST", "/api/cast/kirra-rooms", {"name": "Downstairs"})
        _, b = self.call("POST", "/api/cast/kirra-rooms", {"name": "Upstairs"})
        rid, other = a["id"], b["id"]
        # Bulk members in chosen order, incl. TV; unknown id dropped.
        status, data = self.call(
            "POST", "/api/cast/kirra-rooms/%d/members" % rid,
            {"device_ids": ["uuid:Kitchen", "uuid:Den", "uuid:LinuxTV",
                            "uuid:Nope"]})
        self.assertEqual(status, 200, data)
        room = [r for r in data["kirra_rooms"] if r["id"] == rid][0]
        self.assertEqual(room["members"],
                         ["uuid:Kitchen", "uuid:Den", "uuid:LinuxTV"])
        # Rename + preset.
        self.call("POST", "/api/cast/kirra-rooms/%d/rename" % rid,
                  {"name": "Ground floor"})
        _, data = self.call("POST", "/api/cast/kirra-rooms/%d/preset" % rid,
                            {"preset": True})
        room = [r for r in data["kirra_rooms"] if r["id"] == rid][0]
        self.assertEqual(room["name"], "Ground floor")
        self.assertTrue(room["preset"])
        # Member reorder: Den up to coordinator.
        _, data = self.call("POST", "/api/cast/kirra-rooms/%d/reorder" % rid,
                            {"direction": "up", "device_id": "uuid:Den"})
        room = [r for r in data["kirra_rooms"] if r["id"] == rid][0]
        self.assertEqual(room["members"][0], "uuid:Den")
        # Remove member via bulk edit.
        _, data = self.call("POST", "/api/cast/kirra-rooms/%d/members" % rid,
                            {"device_ids": ["uuid:Den", "uuid:LinuxTV"]})
        room = [r for r in data["kirra_rooms"] if r["id"] == rid][0]
        self.assertEqual(room["members"], ["uuid:Den", "uuid:LinuxTV"])
        # Group reorder: Upstairs up to first.
        _, data = self.call("POST", "/api/cast/kirra-rooms/%d/reorder" % other,
                            {"direction": "up"})
        self.assertEqual(data["kirra_rooms"][0]["id"], other)
        # Delete.
        _, data = self.call("POST", "/api/cast/kirra-rooms/%d/delete" % other, {})
        self.assertNotIn(other, [r["id"] for r in data["kirra_rooms"]])


if __name__ == "__main__":
    unittest.main()
