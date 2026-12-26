#!/usr/bin/env python3
"""Phase 2 step 1: KirraPlay video support.

Generates sample videos with FFmpeg, starts the real server, walks:
setup -> add media folder -> scan (audio+video counts) -> type filter /
search -> shows grouping (SxxExx) -> thumbnail -> sidecar subtitles
(.srt served as WebVTT) -> direct stream + range -> transcode job with
progress -> converted stream. Plus unit checks: name parsing and the
honest audio-only speaker refusal for video.

Run:  python3 -m unittest discover -s tests -v
"""
import http.cookiejar, json, os, shutil, subprocess, sys, tempfile
import time, unittest, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
APP_PORT = 18772
BASE = "http://127.0.0.1:%d" % APP_PORT


def make_media(folder):
    show = os.path.join(folder, "Test Show", "Season 1")
    movies = os.path.join(folder, "Movies")
    os.makedirs(show)
    os.makedirs(movies)

    def clip(out, seconds=3):
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi",
             "-i", "testsrc=duration=%d:size=320x180:rate=10" % seconds,
             "-f", "lavfi", "-i", "sine=frequency=440:duration=%d" % seconds,
             "-codec:v", "libx264", "-pix_fmt", "yuv420p",
             "-codec:a", "aac", "-shortest", "-y", out], check=True)

    clip(os.path.join(show, "Test Show S01E01 Pilot.mp4"))
    clip(os.path.join(show, "Test Show S01E02 Second.mkv"))  # needs convert
    clip(os.path.join(movies, "Sample Movie (2024).mp4"))
    with open(os.path.join(show, "Test Show S01E01 Pilot.en.srt"), "w") as f:
        f.write("1\n00:00:00,500 --> 00:00:02,000\nHello from KirraPlay.\n")
    # one audio file so type counts are meaningful
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi",
         "-i", "sine=frequency=523:duration=2",
         "-metadata", "title=Video Test Song", "-y",
         os.path.join(folder, "song.mp3")], check=True)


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
            with self.opener.open(req, timeout=20) as r:
                payload = r.read()
                return r.status, (payload if raw else json.loads(payload or b"{}")), r.headers
        except urllib.error.HTTPError as e:
            payload = e.read()
            try:
                return e.code, json.loads(payload or b"{}"), e.headers
            except Exception:
                return e.code, payload, e.headers


class ParseUnitTest(unittest.TestCase):
    def test_parse_video_name(self):
        import app
        ep = app.parse_video_name("/media/Test Show/Season 1/Test.Show.S02E03.The.Return.1080p.mkv")
        self.assertEqual((ep["show"], ep["season"], ep["episode"]),
                         ("Test Show", 2, 3))
        self.assertEqual(ep["title"], "The Return")
        alt = app.parse_video_name("/media/Other Show/1x02 - Beginnings.mp4")
        self.assertEqual((alt["season"], alt["episode"]), (1, 2))
        movie = app.parse_video_name("/media/Movies/Sample.Movie.2024.1080p.mp4")
        self.assertEqual((movie["title"], movie["year"], movie["show"]),
                         ("Sample Movie", 2024, ""))
        self.assertTrue(app.srt_to_vtt(
            "1\n00:00:01,000 --> 00:00:02,000\nHi\n").startswith("WEBVTT"))
        self.assertIn("00:00:01.000", app.srt_to_vtt(
            "1\n00:00:01,000 --> 00:00:02,000\nHi\n"))

    def test_cast_video_to_speaker_is_audio_only(self):
        import app
        calls = []
        import tempfile as _tf; app.DB_PATH = os.path.join(_tf.mkdtemp(), 't.db'); app.init_db()
        orig, orig_url, orig_sign = app.soap_call, app.stream_url, app.sign_stream
        app.sign_stream = lambda i, t=False: (9999999999, 'sig')
        app.soap_call = lambda url, svc, action, args: calls.append((action, args))
        app.stream_url = lambda b, i, t=False, audio_only=False: b + '/stream/%s?a=1' % i if audio_only else b + '/stream/%s' % i
        try:
            uri = app.cast_play({"id": "x", "kind": "speaker",
                                 "avtransport_url": "http://x"},
                                {"id": 1, "media_type": "video",
                                 "title": "Clip", "duration": 10},
                                "http://127.0.0.1", 1)
        finally:
            app.soap_call = orig
            app.stream_url, app.sign_stream = orig_url, orig_sign
        self.assertIn("a=1", uri)
        self.assertIn("audio/mpeg", calls[0][1]["CurrentURIMetaData"])


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg needed for sample video")
class VideoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kirraplay-video-test-")
        cls.media = os.path.join(cls.tmp, "media")
        make_media(cls.media)
        env = dict(os.environ, KIRRAPLAY_HOME=os.path.join(cls.tmp, "data"))
        cls.server = subprocess.Popen(
            [sys.executable, os.path.join(ROOT, "app.py"),
             "--port", str(APP_PORT), "--host", "127.0.0.1"],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        cls.client = Client()
        for _ in range(50):
            try:
                status, _, _ = cls.client.call("GET", "/api/status")
                if status == 200:
                    break
            except Exception:
                pass
            time.sleep(0.2)
        else:
            raise RuntimeError("server did not start")

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_01_scan_video_and_grouping(self):
        c = self.client
        status, _, _ = c.call("POST", "/api/setup",
                              {"username": "rasel", "password": "test-password-1"})
        self.assertEqual(status, 200)
        status, lib, _ = c.call("POST", "/api/libraries",
                                {"name": "Media", "path": self.media})
        self.assertEqual(status, 200)
        status, scan, _ = c.call("POST", "/api/libraries/%d/scan" % lib["id"], {})
        for _ in range(100):
            _, state, _ = c.call("GET", "/api/scans/" + scan["scan_id"])
            if state["done"]:
                break
            time.sleep(0.2)
        self.assertEqual(state["status"], "complete")
        self.assertEqual((state["found"], state["found_video"],
                          state["found_audio"]), (4, 3, 1))
        # type filter + search
        _, data, _ = c.call("GET", "/api/tracks?type=video")
        self.assertEqual(data["total"], 3)
        _, data, _ = c.call("GET", "/api/tracks?type=audio")
        self.assertEqual(data["total"], 1)
        _, data, _ = c.call("GET", "/api/tracks?q=Pilot")
        self.assertEqual(data["total"], 1)
        pilot = data["tracks"][0]
        self.assertEqual((pilot["media_type"], pilot["show"],
                          pilot["season"], pilot["episode"]),
                         ("video", "Test Show", 1, 1))
        self.assertTrue(pilot["browser_playable"])
        self.assertEqual(len(pilot["subtitles"]), 1)
        self.assertEqual(pilot["subtitles"][0]["lang"], "en")
        type(self).pilot = pilot
        _, data, _ = c.call("GET", "/api/tracks?q=Second")
        second = data["tracks"][0]
        self.assertFalse(second["browser_playable"])   # .mkv container
        self.assertTrue(second["needs_transcode"])
        type(self).second = second
        # grouping
        _, data, _ = c.call("GET", "/api/shows")
        self.assertEqual(len(data["shows"]), 1)
        self.assertEqual(data["shows"][0]["show"], "Test Show")
        self.assertEqual(data["shows"][0]["episode_count"], 2)
        self.assertEqual(data["shows"][0]["seasons"], [1])
        self.assertEqual([t["episode"] for t in data["shows"][0]["episodes"]],
                         [1, 2])
        self.assertEqual(len(data["movies"]), 1)
        self.assertEqual(data["movies"][0]["title"], "Sample Movie")
        self.assertEqual(data["movies"][0]["year"], 2024)

    def test_02_thumb_subtitles_stream(self):
        c = self.client
        tid = self.pilot["id"]
        status, body, headers = c.call("GET", "/api/tracks/%d/thumb" % tid,
                                       raw=True)
        self.assertEqual(status, 200)
        self.assertIn("image/jpeg", headers["Content-Type"])
        self.assertGreater(len(body), 500)
        status, body, headers = c.call(
            "GET", self.pilot["subtitles"][0]["url"], raw=True)
        self.assertEqual(status, 200)
        self.assertIn("text/vtt", headers["Content-Type"])
        self.assertTrue(body.startswith(b"WEBVTT"))
        self.assertIn(b"00:00:00.500", body)
        self.assertIn(b"Hello from KirraPlay.", body)
        # direct stream + range
        _, data, _ = c.call("POST", "/api/tracks/%d/stream-url" % tid, {})
        req = urllib.request.Request(data["url"],
                                     headers={"Range": "bytes=0-99"})
        with urllib.request.urlopen(req, timeout=10) as r:
            self.assertEqual(r.status, 206)
            self.assertIn("video/mp4", r.headers["Content-Type"])
            self.assertEqual(len(r.read()), 100)

    def test_03_transcode_progress_then_stream(self):
        c = self.client
        tid = self.second["id"]
        status, job, _ = c.call("POST", "/api/tracks/%d/transcode" % tid, {})
        self.assertEqual(status, 200)
        self.assertIn(job["status"], ("running", "ready"))
        for _ in range(150):
            _, job, _ = c.call("GET", "/api/tracks/%d/transcode" % tid)
            if job["status"] in ("ready", "error"):
                break
            self.assertGreaterEqual(job["progress"], 0)
            time.sleep(0.2)
        self.assertEqual(job["status"], "ready", job)
        self.assertEqual(job["progress"], 100)
        _, data, _ = c.call("POST", "/api/tracks/%d/stream-url" % tid,
                            {"transcode": True})
        req = urllib.request.Request(data["url"],
                                     headers={"Range": "bytes=0-99"})
        with urllib.request.urlopen(req, timeout=10) as r:
            self.assertEqual(r.status, 206)
            self.assertIn("video/mp4", r.headers["Content-Type"])
            self.assertEqual(len(r.read()), 100)


if __name__ == "__main__":
    unittest.main()
