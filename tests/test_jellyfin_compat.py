#!/usr/bin/env python3
"""Jellyfin-compatible API layer, mocked client requests shaped like
real media-client apps (auth header, token, views, items, stream)."""
import json, os, subprocess, sys, tempfile, time, unittest
import urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 18794
BASE = "http://127.0.0.1:%d" % PORT
AUTH = ('MediaBrowser Client="MockClient", Device="Test", '
        'DeviceId="mock-1", Version="1.0"')


class JellyfinCompatTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = tempfile.mkdtemp(prefix="kp-jf-home-")
        cls.lib = tempfile.mkdtemp(prefix="kp-jf-lib-")
        for name, data in (("Test Movie (2024).mp4", b"\x00" * 4000),
                           ("My Show - S01E02 - Pilot.mp4", b"\x00" * 3000),
                           ("Test Song.mp3", b"\x00" * 2000)):
            with open(os.path.join(cls.lib, name), "wb") as f:
                f.write(data)
        env = dict(os.environ, KIRRAPLAY_HOME=cls.home)
        cls.proc = subprocess.Popen(
            [sys.executable, os.path.join(ROOT, "app.py"),
             "--port", str(PORT), "--host", "127.0.0.1"],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.token = ""
        for _ in range(50):
            try:
                cls.raw("GET", "/System/Info/Public")
                break
            except Exception:
                time.sleep(0.2)
        cls.raw("POST", "/api/setup",
                {"username": "admin", "password": "password123"},
                cookie=True)
        lib = cls.raw("POST", "/api/libraries",
                      {"name": "Media", "path": cls.lib, "kind": "mixed"},
                      cookie=True)
        scan = cls.raw("POST", "/api/libraries/%d/scan" % lib["id"], {},
                       cookie=True)
        deadline = time.time() + 30
        while time.time() < deadline:
            state = cls.raw("GET", "/api/scans/%s" % scan["scan_id"],
                            cookie=True)
            if state.get("done"):
                break
            time.sleep(0.3)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:
            cls.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.proc.kill()

    @classmethod
    def raw(cls, method, path, body=None, cookie=False, headers=None):
        data = json.dumps(body).encode() if body is not None else None
        hdrs = {"Content-Type": "application/json"}
        if cookie and getattr(cls, "cookie", ""):
            hdrs["Cookie"] = cls.cookie
        if headers:
            hdrs.update(headers)
        req = urllib.request.Request(BASE + path, data=data,
                                     method=method, headers=hdrs)
        with urllib.request.urlopen(req, timeout=30) as resp:
            set_cookie = resp.headers.get("Set-Cookie") or ""
            if "kirra_session=" in set_cookie:
                cls.cookie = set_cookie.split(";")[0]
            payload = resp.read()
            return json.loads(payload.decode() or "{}") if payload else {}

    def call(self, method, path, body=None):
        return self.raw(method, path, body, headers={
            "Authorization": AUTH + ', Token="%s"' % self.token})

    def test_client_flow(self):
        info = self.raw("GET", "/System/Info/Public")
        self.assertEqual(info["ServerName"], "KirraMedia")
        self.assertEqual(info["Version"], "0.7.3")
        self.assertTrue(info["Id"])
        # unauthenticated items rejected
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.raw("GET", "/Items")
        self.assertEqual(ctx.exception.code, 401)
        # wrong password rejected, right one returns token + user
        with self.assertRaises(urllib.error.HTTPError):
            self.raw("POST", "/Users/AuthenticateByName",
                     {"Username": "admin", "Pw": "wrong"},
                     headers={"X-Emby-Authorization": AUTH})
        auth = self.raw("POST", "/Users/AuthenticateByName",
                        {"Username": "admin", "Pw": "password123"},
                        headers={"X-Emby-Authorization": AUTH})
        self.token = auth["AccessToken"]
        self.assertTrue(self.token)
        user_id = auth["User"]["Id"]
        self.assertEqual(auth["User"]["Name"], "admin")
        me = self.call("GET", "/Users/Me")
        self.assertEqual(me["Id"], user_id)
        views = self.call("GET", "/Users/%s/Views" % user_id)
        self.assertEqual(views["TotalRecordCount"], 1)
        self.assertEqual(views["Items"][0]["Type"], "CollectionFolder")
        view_id = views["Items"][0]["Id"]
        items = self.call(
            "GET", "/Users/%s/Items?ParentId=%s&Recursive=true"
            "&IncludeItemTypes=Movie,Episode,Audio" % (user_id, view_id))
        self.assertEqual(items["TotalRecordCount"], 3)
        types = {i["Type"] for i in items["Items"]}
        self.assertEqual(types, {"Movie", "Episode", "Audio"})
        movie = [i for i in items["Items"] if i["Type"] == "Movie"][0]
        self.assertIn("Primary", movie["ImageTags"])
        self.assertTrue(movie["MediaSources"][0]["SupportsDirectPlay"])
        detail = self.call("GET", "/Items/%s" % movie["Id"])
        self.assertEqual(detail["Id"], movie["Id"])
        search = self.call("GET", "/Items?SearchTerm=Song")
        self.assertEqual(search["TotalRecordCount"], 1)
        # image + stream with range (api_key style, like players use)
        req = urllib.request.Request(
            BASE + "/Items/%s/Images/Primary?api_key=%s"
            % (movie["Id"], self.token))
        with urllib.request.urlopen(req, timeout=30) as resp:
            self.assertEqual(resp.status, 200)
            self.assertTrue(resp.read())
        req = urllib.request.Request(
            BASE + "/Videos/%s/stream.mp4?api_key=%s"
            % (movie["Id"], self.token),
            headers={"Range": "bytes=0-99"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            self.assertEqual(resp.status, 206)
            self.assertEqual(len(resp.read()), 100)
        # playback info, progress/resume, favourite, played
        pb = self.call("POST", "/Items/%s/PlaybackInfo" % movie["Id"],
                       {"UserId": user_id})
        self.assertTrue(pb["MediaSources"])
        self.call("POST", "/Sessions/Playing",
                  {"ItemId": movie["Id"], "PositionTicks": 0})
        self.call("POST", "/Sessions/Playing/Progress",
                  {"ItemId": movie["Id"],
                   "PositionTicks": 600 * 10_000_000})
        resume = self.call("GET", "/Users/%s/Items/Resume" % user_id)
        self.assertEqual(resume["TotalRecordCount"], 1)
        self.assertEqual(
            resume["Items"][0]["UserData"]["PlaybackPositionTicks"],
            600 * 10_000_000)
        fav = self.call("POST", "/Users/%s/FavoriteItems/%s"
                        % (user_id, movie["Id"]), {})
        self.assertTrue(fav["IsFavorite"])
        played = self.call("POST", "/Users/%s/PlayedItems/%s"
                           % (user_id, movie["Id"]), {})
        self.assertTrue(played["Played"])
        self.call("POST", "/Sessions/Playing/Stopped",
                  {"ItemId": movie["Id"],
                   "PositionTicks": 600 * 10_000_000})
        detail = self.call("GET", "/Items/%s" % movie["Id"])
        self.assertGreaterEqual(detail["UserData"]["PlayCount"], 1)
        hints = self.call("GET", "/Search/Hints?SearchTerm=Movie")
        self.assertGreaterEqual(hints["TotalRecordCount"], 1)


if __name__ == "__main__":
    unittest.main()
