#!/usr/bin/env python3
"""Library folder view: browse by folders, search/filter within,
Play All folder (recursive ids)."""
import http.cookiejar, json, os, shutil, subprocess, sys, tempfile
import time, unittest, urllib.error, urllib.request, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 18783
BASE = "http://127.0.0.1:%d" % PORT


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


class LibraryFoldersTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kirramedia-folders-")
        cls.lib = os.path.join(cls.tmp, "lib")
        for rel in ("root-song.mp3", "Rock/anthem.mp3", "Rock/Live/gig.mp3",
                    "Movies/film.mp4"):
            p = os.path.join(cls.lib, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(b"not-real-media-" + rel.encode())
        env = dict(os.environ, KIRRAPLAY_HOME=os.path.join(cls.tmp, "data"))
        cls.server = subprocess.Popen(
            [sys.executable, os.path.join(ROOT, "app.py"),
             "--port", str(PORT), "--host", "127.0.0.1"],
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
        status, lib = cls.c.call("POST", "/api/libraries",
                                 {"name": "Mixed", "path": cls.lib,
                                  "kind": "mixed"})
        assert status in (200, 201), lib
        cls.lib_id = lib["id"]
        status, data = cls.c.call("POST",
                                  "/api/libraries/%d/scan" % cls.lib_id, {})
        assert status == 200, data
        for _ in range(80):
            _, state = cls.c.call("GET", "/api/scans/" + data["scan_id"])
            if state["done"]:
                break
            time.sleep(0.25)

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def folders(self, **kw):
        kw.setdefault("library_id", self.lib_id)
        return self.c.call("GET", "/api/library-folders?" +
                           urllib.parse.urlencode(kw))

    def test_root_folders_and_play_all(self):
        status, d = self.folders()
        self.assertEqual(status, 200, d)
        names = {f["name"]: f["count"] for f in d["folders"]}
        self.assertEqual(names, {"Rock": 2, "Movies": 1})
        self.assertEqual(len(d["tracks"]), 1)
        self.assertEqual(d["total"], 4)
        self.assertEqual(len(d["play_all_ids"]), 4)
        self.assertEqual(d["breadcrumbs"][0]["folder"], "")

    def test_subfolder_breadcrumbs(self):
        status, d = self.folders(folder="Rock")
        self.assertEqual(status, 200, d)
        self.assertEqual([f["folder"] for f in d["folders"]], ["Rock/Live"])
        self.assertEqual(len(d["tracks"]), 1)
        self.assertEqual(len(d["play_all_ids"]), 2)
        self.assertEqual([c["name"] for c in d["breadcrumbs"]],
                         ["Mixed", "Rock"])

    def test_search_and_type_filter(self):
        status, d = self.folders(q="gig")
        self.assertEqual(status, 200, d)
        self.assertEqual(d["total"], 1)
        self.assertEqual(d["folders"][0]["name"], "Rock")
        status, d = self.folders(type="video")
        self.assertEqual(d["total"], 1)
        self.assertEqual([f["name"] for f in d["folders"]], ["Movies"])
        status, d = self.folders(folder="Rock", type="video")
        self.assertEqual(d["total"], 0)

    def test_traversal_and_missing_library(self):
        status, _ = self.folders(folder="../etc")
        self.assertEqual(status, 400)
        status, _ = self.folders(library_id=99999)
        self.assertEqual(status, 404)

    def test_ui_present(self):
        html = open(os.path.join(ROOT, "static/index.html")).read()
        js = open(os.path.join(ROOT, "static/app.js")).read()
        for marker in ("folderViewLibrary", "folderViewSearch",
                       "folderViewPlayAll", "Browse by folder"):
            self.assertIn(marker, html)
        for marker in ("loadFolderView", "/api/library-folders",
                       "data-folder-playall", "folderViewShuffleAll"):
            self.assertIn(marker, js)


if __name__ == "__main__":
    unittest.main()
