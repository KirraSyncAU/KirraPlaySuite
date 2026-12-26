#!/usr/bin/env python3
"""Phase 2 step 3 KirraCast tests — TV renderer, grouping polish,
rich now-playing, presets, forget, diagnostics, auto-reconnect.

Mock TV + mock speaker run side by side; no real device is touched.
Run: python3 -m unittest discover -s tests -v
"""
import http.cookiejar, json, os, shutil, subprocess, sys, tempfile
import time, unittest, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import mock_renderer  # noqa: E402

APP_PORT = 18774
TV_PORT = 14101
SPK_PORT = 14102
BASE = "http://127.0.0.1:%d" % APP_PORT


class ClassifyTest(unittest.TestCase):
    def test_classify_and_didl(self):
        import app
        self.assertEqual(app.classify_device(
            "Living Room TV", "Mock TV", "", ""), "tv")
        self.assertEqual(app.classify_device(
            "Kitchen", "Play:1", "", "",
            "http-get:*:audio/mpeg:*"), "speaker")
        # Protocol info beats the name: video sink means TV.
        self.assertEqual(app.classify_device(
            "Den", "Renderer", "", "",
            "http-get:*:video/mp4:*"), "tv")
        self.assertTrue(app.device_supports_video(
            {"kind": "tv", "sink_protocols": ""}))
        self.assertFalse(app.device_supports_video(
            {"kind": "speaker", "sink_protocols": "http-get:*:audio/mpeg:*"}))
        meta = app.didl_metadata(
            {"id": 7, "title": "Film", "media_type": "video",
             "duration": 90}, "http://x/stream/7", "video/mp4",
            "http://x/cast-art/7")
        self.assertIn("object.item.videoItem.movie", meta)
        self.assertIn("albumArtURI", meta)
        parsed = app.parse_didl(
            "<DIDL-Lite><item><dc:title>Song</dc:title>"
            "<upnp:artist>Singer</upnp:artist><upnp:album>Alb</upnp:album>"
            "<upnp:albumArtURI>http://x/a.jpg</upnp:albumArtURI>"
            "</item></DIDL-Lite>")
        self.assertEqual(parsed, {"title": "Song", "artist": "Singer",
                                  "album": "Alb",
                                  "art_url": "http://x/a.jpg"})
        # Video to a speaker becomes audio-only cast (a=1 stream).
        calls = []
        import tempfile as _tf; app.DB_PATH = os.path.join(_tf.mkdtemp(), 't.db'); app.init_db()
        orig, orig_url, orig_sign = app.soap_call, app.stream_url, app.sign_stream
        app.sign_stream = lambda i, t=False: (9999999999, 'sig')
        app.soap_call = lambda u, svc, a, args: calls.append((a, args))
        app.stream_url = lambda b, i, t=False, audio_only=False: b + '/stream/%s?a=1' % i if audio_only else b + '/stream/%s' % i
        try:
            uri = app.cast_play({"id": "s", "kind": "speaker",
                                 "avtransport_url": "http://x"},
                                {"id": 1, "media_type": "video",
                                 "title": "Clip", "duration": 5},
                                "http://127.0.0.1", 1)
        finally:
            app.soap_call = orig
            app.stream_url, app.sign_stream = orig_url, orig_sign
        self.assertIn("a=1", uri)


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
            payload = e.read()
            try:
                return e.code, json.loads(payload or b"{}")
            except Exception:
                return e.code, {}


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg needed for samples")
class CastTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kirracast-test-")
        media = os.path.join(cls.tmp, "media")
        os.makedirs(os.path.join(media, "Movies"))
        os.makedirs(os.path.join(media, "Music"))
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi",
             "-i", "testsrc=duration=3:size=320x180:rate=10",
             "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
             "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
             "-shortest", "-y",
             os.path.join(media, "Movies", "Sample Film 2024.mp4")],
            check=True)
        for name, freq in (("01 - Alpha.mp3", 440), ("02 - Beta.mp3", 523)):
            subprocess.run(
                ["ffmpeg", "-v", "error", "-f", "lavfi",
                 "-i", "sine=frequency=%d:duration=3" % freq,
                 "-metadata", "title=" + name[5:-4],
                 "-metadata", "artist=Cast Artist",
                 "-metadata", "album=Cast Album",
                 "-y", os.path.join(media, "Music", name)], check=True)
        cls.tv = mock_renderer.serve(TV_PORT, "Living Room TV", kind="tv",
                                     udn="uuid:kirra-mock-tv-0001")
        cls.spk = mock_renderer.serve(SPK_PORT, "Kitchen Speaker",
                                      kind="speaker",
                                      udn="uuid:RINCON_KIRRAMOCK0002")
        env = dict(os.environ, KIRRAPLAY_HOME=os.path.join(cls.tmp, "data"))
        cls.server = subprocess.Popen(
            [sys.executable, os.path.join(ROOT, "app.py"),
             "--port", str(APP_PORT), "--host", "127.0.0.1"],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        cls.client = Client()
        for _ in range(60):
            try:
                status, _ = cls.client.call("GET", "/api/status")
                break
            except Exception:
                time.sleep(0.25)
        cls.client.call("POST", "/api/setup",
                        {"username": "rasel", "password": "test-password-1"})
        status, lib = cls.client.call("POST", "/api/libraries",
                                      {"name": "Media", "path": media})
        status, scan = cls.client.call(
            "POST", "/api/libraries/%d/scan" % lib["id"], {})
        for _ in range(80):
            status, state = cls.client.call("GET",
                                            "/api/scans/" + scan["scan_id"])
            if state.get("done"):
                break
            time.sleep(0.25)
        status, data = cls.client.call("GET", "/api/tracks?limit=20")
        cls.tracks = data["tracks"]
        cls.video = next(t for t in cls.tracks
                         if t["media_type"] == "video")
        cls.audio = [t for t in cls.tracks if t["media_type"] == "audio"]

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        cls.tv.shutdown()
        cls.spk.shutdown()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def add(self, port):
        status, data = self.client.call(
            "POST", "/api/cast/rooms/manual",
            {"address": "http://127.0.0.1:%d/xml/device_description.xml"
             % port})
        self.assertEqual(status, 200, data)
        return data

    def rooms(self):
        status, data = self.client.call("GET", "/api/cast/rooms")
        self.assertEqual(status, 200)
        return data

    def test_01_tv_and_speaker_discovery_kinds(self):
        data = self.add(TV_PORT)
        self.assertEqual(data["devices"][0]["kind"], "tv")
        data = self.add(SPK_PORT)
        self.assertEqual(data["devices"][0]["kind"], "speaker")
        rooms = {r["name"]: r for r in self.rooms()["rooms"]}
        self.assertEqual(rooms["Living Room TV"]["kind"], "tv")
        self.assertTrue(rooms["Living Room TV"]["supports_video"])
        self.assertEqual(rooms["Kitchen Speaker"]["kind"], "speaker")
        self.assertFalse(rooms["Kitchen Speaker"]["supports_video"])
        type(self).tv_id = rooms["Living Room TV"]["id"]
        type(self).spk_id = rooms["Kitchen Speaker"]["id"]
        diag = self.rooms()["diagnostics_detail"]
        self.assertEqual((diag["online"], diag["tvs"]), (2, 1))
        self.assertTrue(any("VLAN" in h for h in diag["hints"]))

    def test_02_video_to_tv_and_audio_only_to_speaker(self):
        c = self.client
        tv = urllib.request.quote(self.tv_id, safe="")
        spk = urllib.request.quote(self.spk_id, safe="")
        # Video to speaker: audio-only cast (extracted audio track).
        status, data = c.call("POST", "/api/cast/rooms/%s/play" % spk,
                              {"track_id": self.video["id"]})
        self.assertEqual(status, 200, data)
        self.assertEqual(data["room"]["state"], "playing")
        c.call("POST", "/api/cast/rooms/%s/stop" % spk, {})
        # Video to TV: plays, rich now-playing.
        status, data = c.call("POST", "/api/cast/rooms/%s/play" % tv,
                              {"track_ids": [self.video["id"],
                                             self.audio[0]["id"]]})
        self.assertEqual(status, 200, data)
        room = data["room"]
        self.assertEqual(room["state"], "playing")
        self.assertEqual(room["now_playing"]["media_type"], "video")
        self.assertEqual(room["now_playing"]["track_id"], self.video["id"])
        self.assertIn("thumb", room["now_playing"]["art_url"])
        # Group-style queue next/prev on the TV.
        status, data = c.call("POST", "/api/cast/rooms/%s/next" % tv, {})
        self.assertEqual(data["room"]["now_playing"]["title"], "Alpha")
        self.assertEqual(data["room"]["now_playing"]["artist"],
                         "Cast Artist")
        status, data = c.call("POST", "/api/cast/rooms/%s/prev" % tv, {})
        self.assertEqual(data["room"]["now_playing"]["media_type"], "video")
        status, data = c.call("POST", "/api/cast/rooms/%s/pause" % tv, {})
        self.assertEqual(data["room"]["state"], "paused")
        c.call("POST", "/api/cast/rooms/%s/stop" % tv, {})

    def test_03_room_preset_apply_group_transport(self):
        c = self.client
        status, data = c.call("POST", "/api/cast/kirra-rooms",
                              {"name": "Downstairs"})
        krid = data["id"]
        for device_id in (self.spk_id, self.tv_id):
            c.call("POST", "/api/cast/kirra-rooms/%d/members" % krid,
                   {"device_id": device_id, "add": True})
        status, data = c.call("POST",
                              "/api/cast/kirra-rooms/%d/preset" % krid,
                              {"preset": True})
        self.assertTrue(data["kirra_rooms"][0]["preset"])
        status, data = c.call("POST",
                              "/api/cast/kirra-rooms/%d/apply" % krid, {})
        self.assertEqual(status, 200, data)
        room = data["kirra_rooms"][0]
        self.assertEqual(room["sync_state"], "grouped")
        self.assertEqual(room["online_count"], 2)
        # Group play audio, then group next/prev/pause/stop.
        ids = [t["id"] for t in self.audio]
        status, data = c.call("POST", "/api/cast/kirra-rooms/%d/play" % krid,
                              {"track_ids": ids})
        self.assertEqual(status, 200, data)
        room = self.rooms()["kirra_rooms"][0]
        self.assertEqual(room["sync_state"], "playing-together")
        self.assertEqual(room["queue_length"], len(ids))
        status, data = c.call("POST", "/api/cast/kirra-rooms/%d/next" % krid,
                              {})
        self.assertEqual(data["room"]["now_playing"]["title"], "Beta")
        status, data = c.call("POST", "/api/cast/kirra-rooms/%d/prev" % krid,
                              {})
        self.assertEqual(data["room"]["now_playing"]["title"], "Alpha")
        status, data = c.call("POST",
                              "/api/cast/kirra-rooms/%d/pause" % krid, {})
        self.assertEqual(data["room"]["state"], "paused")
        c.call("POST", "/api/cast/kirra-rooms/%d/stop" % krid, {})
        type(self).krid = krid

    def test_04_rename_survives_rediscovery_and_forget(self):
        c = self.client
        spk = urllib.request.quote(self.spk_id, safe="")
        status, data = c.call("POST", "/api/cast/rooms/%s/rename" % spk,
                              {"name": "Kitchen"})
        self.assertEqual(data["room"]["name"], "Kitchen")
        self.add(SPK_PORT)  # rediscovery must not wipe the custom name
        names = [r["name"] for r in self.rooms()["rooms"]]
        self.assertIn("Kitchen", names)
        status, data = c.call("POST", "/api/cast/rooms/%s/forget" % spk, {})
        self.assertTrue(data["forgotten"])
        data = self.rooms()
        self.assertNotIn("Kitchen", [r["name"] for r in data["rooms"]])
        self.assertNotIn(self.spk_id, data["kirra_rooms"][0]["members"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
