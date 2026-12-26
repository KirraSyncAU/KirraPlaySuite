#!/usr/bin/env python3
"""Modify / Remove library (Rasel 26 Dec 2026): rename, re-type,
change folder browse-and-select + rescan, remove with files kept."""
import http.cookiejar, json, os, shutil, sqlite3, subprocess, sys, tempfile
import time, unittest, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import app  # noqa: E402

APP_PORT = 18781
BASE = "http://127.0.0.1:%d" % APP_PORT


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


class LibraryModifyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kirramedia-libmod-")
        cls.old = os.path.join(cls.tmp, "old-lib")
        cls.new = os.path.join(cls.tmp, "new-lib")
        cls.other = os.path.join(cls.tmp, "other-lib")
        for d in (cls.old, cls.new, cls.other):
            os.makedirs(d)
        # Same relative file in old+new (state must survive the move),
        # one only in old (un-indexed), one only in new (found on rescan).
        for folder, names in ((cls.old, ("keep.mp3", "gone.mp3")),
                              (cls.new, ("keep.mp3", "fresh.mp3"))):
            for name in names:
                with open(os.path.join(folder, name), "wb") as f:
                    f.write(b"not-real-audio-" + name.encode())
        env = dict(os.environ, KIRRAPLAY_HOME=os.path.join(cls.tmp, "data"))
        cls.db_path = os.path.join(cls.tmp, "data", "kirraplaysuite.db")
        cls.server = subprocess.Popen(
            [sys.executable, os.path.join(ROOT, "app.py"),
             "--port", str(APP_PORT), "--host", "127.0.0.1"],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        cls.c = Client()
        for _ in range(60):
            try:
                cls.c.call("GET", "/api/status")
                break
            except Exception:
                time.sleep(0.25)
        status, _ = cls.c.call("POST", "/api/setup",
                               {"username": "rasel",
                                "password": "test-password-1"})
        assert status == 200, status

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def scan_and_wait(self, lib_id):
        status, data = self.c.call("POST",
                                   "/api/libraries/%d/scan" % lib_id, {})
        self.assertEqual(status, 200, data)
        for _ in range(80):
            status, state = self.c.call("GET", "/api/scans/" + data["scan_id"])
            if state["done"]:
                return state
            time.sleep(0.25)
        self.fail("scan did not finish")

    def libraries(self):
        status, libs = self.c.call("GET", "/api/libraries")
        self.assertEqual(status, 200, libs)
        return libs

    def test_modify_and_remove_library(self):
        c = self.c
        status, lib = c.call("POST", "/api/libraries",
                             {"name": "Old Music", "path": self.old,
                              "kind": "music"})
        self.assertEqual(status, 200, lib)
        lib_id = lib["id"]
        state = self.scan_and_wait(lib_id)
        self.assertEqual(state["found"], 2, state)
        status, other = c.call("POST", "/api/libraries",
                               {"name": "Other", "path": self.other,
                                "kind": "mixed"})
        self.assertEqual(status, 200, other)

        # Favourite + playlist + progress on the track that will move.
        status, tracks = c.call("GET", "/api/tracks?library_id=%d" % lib_id)
        self.assertEqual(status, 200, tracks)
        rows = tracks["tracks"] if isinstance(tracks, dict) else tracks
        keep = [t for t in rows if t["title"] == "keep"][0]
        status, _ = c.call("POST", "/api/tracks/%d/state" % keep["id"],
                           {"favorite": True})
        self.assertEqual(status, 200)
        status, pl = c.call("POST", "/api/playlists", {"name": "Faves"})
        self.assertEqual(status, 200, pl)
        status, _ = c.call("PUT", "/api/playlists/%d" % pl["id"],
                           {"track_ids": [keep["id"]]})
        self.assertEqual(status, 200)
        status, _ = c.call("POST", "/api/progress",
                           {"track_id": keep["id"], "position": 12,
                            "duration": 100})
        self.assertEqual(status, 200)

        # Validation: bad kind, blank name, missing folder, clash, 404.
        for body, want in (({"kind": "books"}, 400),
                           ({"name": "  "}, 400),
                           ({"path": os.path.join(self.tmp, "nope")}, 400),
                           ({"path": self.other}, 409)):
            status, data = c.call("PUT", "/api/libraries/%d" % lib_id, body)
            self.assertEqual(status, want, (body, data))
        status, _ = c.call("PUT", "/api/libraries/99999", {"name": "X"})
        self.assertEqual(status, 404)
        status, _ = c.call("DELETE", "/api/libraries/99999")
        self.assertEqual(status, 404)

        # Rename + re-type only: path/tracks untouched.
        status, data = c.call("PUT", "/api/libraries/%d" % lib_id,
                              {"name": "Family Music", "kind": "mixed"})
        self.assertEqual(status, 200, data)
        self.assertFalse(data["path_changed"])
        lib = [l for l in self.libraries() if l["id"] == lib_id][0]
        self.assertEqual((lib["name"], lib["kind"], lib["track_count"]),
                         ("Family Music", "mixed", 2))

        # Change folder: keep.mp3 remapped (state kept), gone.mp3 dropped.
        status, data = c.call("PUT", "/api/libraries/%d" % lib_id,
                              {"name": "Family Music", "kind": "music",
                               "path": self.new})
        self.assertEqual(status, 200, data)
        self.assertTrue(data["path_changed"])
        self.assertEqual((data["tracks_remapped"], data["tracks_removed"]),
                         (1, 1))
        state = self.scan_and_wait(lib_id)   # rescan picks up fresh.mp3
        self.assertEqual(state["found"], 2, state)
        lib = [l for l in self.libraries() if l["id"] == lib_id][0]
        self.assertEqual((lib["path"], lib["track_count"]), (self.new, 2))
        status, tracks = c.call("GET", "/api/tracks?library_id=%d" % lib_id)
        rows = tracks["tracks"] if isinstance(tracks, dict) else tracks
        keep2 = [t for t in rows if t["title"] == "keep"][0]
        self.assertEqual(keep2["id"], keep["id"])       # same indexed track
        self.assertTrue(keep2["favorite"])              # favourite kept
        self.assertEqual(keep2["position"], 12)         # resume kept
        status, pls = c.call("GET", "/api/playlists")
        self.assertEqual(status, 200, pls)

        # Non-admin cannot modify or remove.
        conn = sqlite3.connect(self.db_path)
        conn.execute(
            "INSERT INTO users(username,password_hash,is_admin,created_at) "
            "VALUES(?,?,0,?)",
            ("guest", app.hash_password("guest-password-1"), int(time.time())))
        conn.commit()
        conn.close()
        guest = Client()
        status, _ = guest.call("POST", "/api/login",
                               {"username": "guest",
                                "password": "guest-password-1"})
        self.assertEqual(status, 200)
        status, _ = guest.call("PUT", "/api/libraries/%d" % lib_id,
                               {"name": "Hacked"})
        self.assertEqual(status, 403)
        status, _ = guest.call("DELETE", "/api/libraries/%d" % lib_id)
        self.assertEqual(status, 403)

        # Remove: entry + indexed state cleaned, files NOT deleted.
        status, data = c.call("DELETE", "/api/libraries/%d" % lib_id)
        self.assertEqual(status, 200, data)
        self.assertFalse(data["files_deleted"])
        self.assertEqual(data["removed_tracks"], 2)
        self.assertIn("not deleted", data["message"])
        self.assertTrue(os.path.isfile(os.path.join(self.new, "keep.mp3")))
        self.assertTrue(os.path.isfile(os.path.join(self.new, "fresh.mp3")))
        self.assertNotIn(lib_id, [l["id"] for l in self.libraries()])
        conn = sqlite3.connect(self.db_path)
        for table, where in (("tracks", "library_id=%d" % lib_id),
                             ("user_state", "track_id=%d" % keep["id"]),
                             ("progress", "track_id=%d" % keep["id"]),
                             ("playlist_tracks", "track_id=%d" % keep["id"])):
            count = conn.execute("SELECT COUNT(*) FROM %s WHERE %s"
                                 % (table, where)).fetchone()[0]
            self.assertEqual(count, 0, table)
        conn.close()

    def test_ui_modify_remove_present(self):
        html = open(os.path.join(ROOT, "static/index.html")).read()
        js = open(os.path.join(ROOT, "static/app.js")).read()
        self.assertIn("folderSaveOnlyBtn", html)
        self.assertIn("Save name &amp; type only", html)
        for marker in ("data-lib-edit", "data-lib-delete", ">Edit</button>",
                       "Remove", "editLibrary", "removeLibrary",
                       "catalogLibraryActions", "renderCatalogLibraryActions",
                       "Only an admin can edit or remove libraries",
                       "Edit library",
                       "libraryActions", "openFolderPicker('edit'",
                       "method: 'PUT'", "method: 'DELETE'",
                       "Your files will NOT be deleted",
                       "Save with this folder & rescan"):
            self.assertIn(marker, js)


if __name__ == "__main__":
    unittest.main()
