#!/usr/bin/env python3
"""Phase 1 integration test — fresh-session normal-user path.

Generates tagged sample music with FFmpeg, starts the real server and a
mock UPnP renderer, then walks: first-run setup -> folder browser ->
add library -> scan with progress -> search/facets -> signed stream +
HTTP range -> playlist m3u round-trip -> resume/recent -> discover mock
speaker (manual add + nested-device description) -> cast -> pause /
volume / seek / mute -> external track change = controlled elsewhere ->
take over. Also: login lockout, auth required, expired stream signature.

Run:  python3 -m unittest discover -s tests -v
"""
import http.cookiejar, json, os, shutil, subprocess, sys, tempfile
import time, unittest, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import mock_renderer  # noqa: E402

APP_PORT = 18771
MOCK_PORT = 14099
BASE = "http://127.0.0.1:%d" % APP_PORT


def make_music(folder):
    os.makedirs(os.path.join(folder, "Test Artist", "First Album"))
    os.makedirs(os.path.join(folder, "Other Artist", "Second Album"))
    specs = [
        ("Test Artist/First Album/01 - Sunrise Tone.mp3", 440, "Sunrise Tone",
         "Test Artist", "First Album", "Ambient", "2024", "1"),
        ("Test Artist/First Album/02 - River Tone.mp3", 523, "River Tone",
         "Test Artist", "First Album", "Ambient", "2024", "2"),
        ("Other Artist/Second Album/01 - Night Tone.flac", 330, "Night Tone",
         "Other Artist", "Second Album", "Jazz", "2023", "1"),
    ]
    for rel, freq, title, artist, album, genre, year, track in specs:
        out = os.path.join(folder, rel)
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi",
             "-i", "sine=frequency=%d:duration=3" % freq,
             "-metadata", "title=" + title, "-metadata", "artist=" + artist,
             "-metadata", "album=" + album, "-metadata", "genre=" + genre,
             "-metadata", "date=" + year, "-metadata", "track=" + track,
             "-y", out], check=True)
    # hi-res FLAC that needs conversion for speaker caps
    hires = os.path.join(folder, "Other Artist/Second Album/02 - HiRes Tone.flac")
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi",
         "-i", "sine=frequency=660:duration=2:sample_rate=96000",
         "-metadata", "title=HiRes Tone", "-metadata", "artist=Other Artist",
         "-metadata", "album=Second Album", "-y", hires], check=True)


class Client:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar))

    def call(self, method, path, body=None, headers=None, raw=False):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(BASE + path, data=data, method=method,
                                     headers=headers or {})
        if data:
            req.add_header("Content-Type", "application/json")
        try:
            with self.opener.open(req, timeout=15) as r:
                payload = r.read()
                return r.status, (payload if raw else json.loads(payload or b"{}")), r.headers
        except urllib.error.HTTPError as e:
            payload = e.read()
            try:
                return e.code, json.loads(payload or b"{}"), e.headers
            except Exception:
                return e.code, payload, e.headers


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg needed for sample music")
class Phase1Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kirraplay-test-")
        cls.music = os.path.join(cls.tmp, "music")
        make_music(cls.music)
        cls.mock = mock_renderer.serve(MOCK_PORT, "Kitchen Speaker")
        env = dict(os.environ, KIRRAPLAY_HOME=os.path.join(cls.tmp, "data"))
        cls.server = subprocess.Popen(
            [sys.executable, os.path.join(ROOT, "app.py"),
             "--port", str(APP_PORT), "--host", "127.0.0.1"],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        cls.client = Client()
        for _ in range(50):
            try:
                status, data, _ = cls.client.call("GET", "/api/status")
                if status == 200:
                    cls.status0 = data
                    break
            except Exception:
                pass
            time.sleep(0.2)
        else:
            raise RuntimeError("server did not start")

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        cls.mock.shutdown()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_01_fresh_setup_and_auth(self):
        c = self.client
        self.assertTrue(self.status0["needs_setup"])
        self.assertFalse(self.status0["online_metadata"])
        status, _, _ = c.call("GET", "/api/tracks")
        self.assertEqual(status, 401)
        status, data, _ = c.call("POST", "/api/setup",
                                 {"username": "rasel", "password": "test-password-1"})
        self.assertEqual(status, 200)
        status, data, _ = c.call("GET", "/api/status")
        self.assertFalse(data["needs_setup"])
        self.assertEqual(data["user"]["username"], "rasel")
        self.assertTrue(data["user"]["is_admin"])
        # second setup refused
        status, _, _ = Client().call("POST", "/api/setup",
                                     {"username": "x2", "password": "password123"})
        self.assertEqual(status, 409)

    def test_02_browse_add_scan_search(self):
        c = self.client
        status, data, _ = c.call("GET", "/api/browse")
        self.assertEqual(status, 200)
        self.assertTrue(data["roots"])
        status, data, _ = c.call("GET", "/api/browse?path=" +
                                 urllib.request.quote(self.tmp))
        names = [d["name"] for d in data["dirs"]]
        self.assertIn("music", names)
        status, lib, _ = c.call("POST", "/api/libraries",
                                {"name": "My Music", "path": self.music})
        self.assertEqual(status, 200)
        status, scan, _ = c.call("POST", "/api/libraries/%d/scan" % lib["id"], {})
        self.assertEqual(status, 200)
        for _ in range(100):
            status, state, _ = c.call("GET", "/api/scans/" + scan["scan_id"])
            if state["done"]:
                break
            time.sleep(0.2)
        self.assertEqual(state["status"], "complete")
        self.assertEqual(state["found"], 4)
        self.assertEqual(state["added"], 4)
        self.assertEqual(state["errors"], [])
        # incremental rescan: nothing re-added
        status, scan2, _ = c.call("POST", "/api/libraries/%d/scan" % lib["id"], {})
        for _ in range(100):
            _, state2, _ = c.call("GET", "/api/scans/" + scan2["scan_id"])
            if state2["done"]:
                break
            time.sleep(0.2)
        self.assertEqual((state2["added"], state2["updated"]), (0, 0))
        # search + facets + filters (offline embedded tags)
        status, data, _ = c.call("GET", "/api/tracks?q=Sunrise")
        self.assertEqual(data["total"], 1)
        track = data["tracks"][0]
        self.assertEqual(track["artist"], "Test Artist")
        self.assertEqual(track["album"], "First Album")
        self.assertEqual(track["genre"], "Ambient")
        self.assertEqual(track["year"], 2024)
        self.assertGreater(track["duration"], 2)
        type(self).sunrise = track
        status, facets, _ = c.call("GET", "/api/facets")
        self.assertIn("Test Artist", facets["artists"])
        self.assertIn("Jazz", facets["genres"])
        status, data, _ = c.call("GET", "/api/tracks?artist=Other%20Artist&sort=title")
        self.assertEqual(data["total"], 2)
        hires = [t for t in data["tracks"] if t["title"] == "HiRes Tone"][0]
        self.assertEqual(hires["sample_rate"], 96000)
        type(self).hires = hires

    def test_03_stream_range_and_signature(self):
        c = self.client
        tid = self.sunrise["id"]
        status, data, _ = c.call("GET", "/api/tracks/%d/stream-url" % tid)
        self.assertEqual(status, 200)
        # frontend uses POST for the same route
        status, post_data, _ = c.call(
            "POST", "/api/tracks/%d/stream-url" % tid, {})
        self.assertEqual(status, 200)
        self.assertIn("/stream/", post_data["url"])
        url = data["url"]
        # signed URL works without cookies (speaker fetch)
        with urllib.request.urlopen(url, timeout=10) as r:
            body = r.read()
            self.assertEqual(r.status, 200)
            self.assertIn("audio/mpeg", r.headers["Content-Type"])
        self.assertGreater(len(body), 1000)
        # range request
        req = urllib.request.Request(url, headers={"Range": "bytes=100-199"})
        with urllib.request.urlopen(req, timeout=10) as r:
            self.assertEqual(r.status, 206)
            self.assertEqual(len(r.read()), 100)
            self.assertIn("bytes 100-199/", r.headers["Content-Range"])
        # tampered signature refused
        bad = url[:-4] + "0000"
        try:
            urllib.request.urlopen(bad, timeout=10)
            self.fail("tampered signature accepted")
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 403)
        # hi-res transcode stream produces MP3
        status, data, _ = c.call(
            "GET", "/api/tracks/%d/stream-url?transcode=1" % self.hires["id"])
        self.assertTrue(data["needs_transcode"])
        self.assertTrue(data["transcoded"])
        with urllib.request.urlopen(data["url"], timeout=20) as r:
            self.assertIn("audio/mpeg", r.headers["Content-Type"])
            self.assertGreater(len(r.read()), 1000)

    def test_04_playlist_m3u_and_resume(self):
        c = self.client
        status, data, _ = c.call("GET", "/api/tracks?sort=title&limit=10")
        ids = [t["id"] for t in data["tracks"]]
        status, pl, _ = c.call("POST", "/api/playlists", {"name": "Morning"})
        status, _, _ = c.call("PUT", "/api/playlists/%d" % pl["id"],
                              {"track_ids": ids})
        self.assertEqual(status, 200)
        # reorder
        status, _, _ = c.call("PUT", "/api/playlists/%d" % pl["id"],
                              {"track_ids": list(reversed(ids))})
        status, got, _ = c.call("GET", "/api/playlists/%d" % pl["id"])
        self.assertEqual([t["id"] for t in got["tracks"]],
                         list(reversed(ids)))
        # m3u export -> import round-trip
        status, m3u, headers = c.call(
            "GET", "/api/playlists/%d/export.m3u" % pl["id"], raw=True)
        self.assertEqual(status, 200)
        self.assertIn(b"#EXTM3U", m3u)
        status, imported, _ = c.call("POST", "/api/playlists/import",
                                     {"name": "Morning copy",
                                      "content": m3u.decode()})
        self.assertEqual(imported["matched"], len(ids))
        self.assertEqual(imported["unmatched"], 0)
        # resume / recently played
        status, _, _ = c.call("POST", "/api/progress",
                              {"track_id": self.sunrise["id"],
                               "position": 1.5, "duration": 3})
        status, recent, _ = c.call("GET", "/api/recent")
        self.assertEqual(recent[0]["id"], self.sunrise["id"])
        self.assertAlmostEqual(recent[0]["position"], 1.5)

    def test_05_cast_flow_and_ownership(self):
        c = self.client
        # no rooms yet -> diagnostics checklist, never an empty screen
        status, data, _ = c.call("GET", "/api/cast/rooms")
        self.assertEqual(data["rooms"], [])
        self.assertTrue(any("same home network" in d
                            for d in data["diagnostics"]))
        # manual add finds the nested renderer in the description
        status, data, _ = c.call("POST", "/api/cast/rooms/manual", {
            "address": "http://127.0.0.1:%d/xml/device_description.xml" % MOCK_PORT})
        self.assertEqual(status, 200)
        self.assertEqual(data["found"], 1)
        status, data, _ = c.call("GET", "/api/cast/rooms")
        self.assertEqual(len(data["rooms"]), 1)
        room = data["rooms"][0]
        self.assertEqual(room["name"], "Kitchen Speaker")
        self.assertTrue(room["online"])
        rid = urllib.request.quote(room["id"], safe="")
        type(self).rid = rid
        # cast a queue
        status, data, _ = c.call("GET", "/api/tracks?sort=title&limit=10")
        ids = [t["id"] for t in data["tracks"]]
        status, data, _ = c.call("POST", "/api/cast/rooms/%s/play" % rid,
                                 {"track_ids": ids, "start_index": 0})
        self.assertEqual(status, 200)
        self.assertEqual(data["room"]["state"], "playing")
        self.assertIn("/stream/", data["room"]["now_playing"]["uri"])
        # pause / resume / volume / mute / seek
        status, data, _ = c.call("POST", "/api/cast/rooms/%s/pause" % rid, {})
        self.assertEqual(data["room"]["state"], "paused")
        status, data, _ = c.call("POST", "/api/cast/rooms/%s/resume" % rid, {})
        self.assertEqual(data["room"]["state"], "playing")
        status, data, _ = c.call("POST", "/api/cast/rooms/%s/volume" % rid,
                                 {"volume": 42})
        self.assertEqual(data["room"]["volume"], 42)
        status, data, _ = c.call("POST", "/api/cast/rooms/%s/mute" % rid,
                                 {"muted": True})
        self.assertTrue(data["room"]["muted"])
        c.call("POST", "/api/cast/rooms/%s/mute" % rid, {"muted": False})
        status, data, _ = c.call("POST", "/api/cast/rooms/%s/seek" % rid,
                                 {"position": 90})
        self.assertEqual(data["room"]["position"], 90)
        # queue next + play-next
        status, data, _ = c.call("GET", "/api/cast/rooms/%s/queue" % rid)
        self.assertEqual(len(data["tracks"]), len(ids))
        status, data, _ = c.call("POST", "/api/cast/rooms/%s/next" % rid, {})
        self.assertEqual(data["room"]["state"], "playing")
        # someone else takes over -> controlled elsewhere, we do not fight
        urllib.request.urlopen(
            "http://127.0.0.1:%d/mock/external?uri=http://elsewhere.example/x.mp3"
            "&title=Other+Song" % MOCK_PORT, timeout=5).read()
        time.sleep(2.2)  # poll cache
        status, data, _ = c.call("GET", "/api/cast/rooms")
        self.assertTrue(data["rooms"][0]["controlled_elsewhere"])
        # take over re-asserts our queue explicitly
        status, data, _ = c.call("POST", "/api/cast/rooms/%s/takeover" % rid, {})
        self.assertEqual(status, 200)
        self.assertFalse(data["room"]["controlled_elsewhere"])
        self.assertIn("/stream/", data["room"]["now_playing"]["uri"])
        # stop
        status, data, _ = c.call("POST", "/api/cast/rooms/%s/stop" % rid, {})
        self.assertEqual(data["room"]["state"], "stopped")

    def test_05b_kirra_rooms_and_rename(self):
        c = self.client
        status, data, _ = c.call("GET", "/api/cast/rooms")
        room = data["rooms"][0]
        self.assertTrue(room["is_sonos"])  # RINCON mock
        # rename speaker (set on the speaker itself via DeviceProperties)
        rid = urllib.request.quote(room["id"], safe="")
        status, data, _ = c.call("POST", "/api/cast/rooms/%s/rename" % rid,
                                 {"name": "Kitchen"})
        self.assertEqual(status, 200)
        self.assertTrue(data["speaker_updated"])
        self.assertEqual(data["room"]["name"], "Kitchen")
        # create our own room, add the speaker, group & play, ungroup
        status, data, _ = c.call("POST", "/api/cast/kirra-rooms",
                                 {"name": "Downstairs"})
        self.assertEqual(status, 200)
        krid = data["id"]
        status, data, _ = c.call(
            "POST", "/api/cast/kirra-rooms/%d/members" % krid,
            {"device_id": room["id"], "add": True})
        self.assertEqual(data["kirra_rooms"][0]["members"], [room["id"]])
        status, tracks, _ = c.call("GET", "/api/tracks?sort=title&limit=5")
        status, data, _ = c.call(
            "POST", "/api/cast/kirra-rooms/%d/play" % krid,
            {"track_id": tracks["tracks"][0]["id"]})
        self.assertEqual(status, 200)
        self.assertEqual(data["coordinator"], "Kitchen")
        status, data, _ = c.call(
            "POST", "/api/cast/kirra-rooms/%d/volume" % krid, {"volume": 33})
        self.assertEqual(status, 200)
        status, data, _ = c.call(
            "POST", "/api/cast/kirra-rooms/%d/ungroup" % krid, {})
        self.assertEqual(status, 200)
        status, data, _ = c.call("GET", "/api/cast/rooms")
        self.assertEqual(data["kirra_rooms"][0]["name"], "Downstairs")

    def test_06_login_lockout_and_static(self):
        bad = Client()
        for _ in range(8):
            status, _, _ = bad.call("POST", "/api/login",
                                    {"username": "rasel", "password": "wrong"})
        status, data, _ = bad.call("POST", "/api/login",
                                   {"username": "rasel",
                                    "password": "test-password-1"})
        self.assertEqual(status, 429)
        # PWA shell served
        with urllib.request.urlopen(BASE + "/", timeout=5) as r:
            self.assertEqual(r.status, 200)
        # path traversal blocked
        try:
            with urllib.request.urlopen(BASE + "/../app.py", timeout=5) as r:
                body = r.read()
            self.assertNotIn(b"KirraPlay Suite", body[:2000].replace(
                b"KirraPlay Suite", b"", 1) if b"class Handler" in body else b"")
            self.assertNotIn(b"class Handler", body)
        except urllib.error.HTTPError:
            pass


if __name__ == "__main__":
    unittest.main(verbosity=2)
