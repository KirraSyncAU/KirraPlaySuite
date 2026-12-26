#!/usr/bin/env python3
"""YouTube watch & download, with a mocked yt-dlp (no real downloads)."""
import http.cookiejar, http.server, json, os, stat, subprocess, sys, tempfile, threading
import time, unittest, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 18793
BASE = "http://127.0.0.1:%d" % PORT

FAKE_YTDLP = r'''#!/usr/bin/env python3
import json, os, sys, time
args = sys.argv[1:]
if "--version" in args:
    print("2026.01.01"); sys.exit(0)
url = args[-1]
if "--dump-single-json" in args:
    if "list=" in url and "watch" not in url:
        print(json.dumps({"title": "My Playlist", "entries": [
            {"id": "aaaaaaaaaaa", "title": "First Song", "duration": 61,
             "uploader": "Tester"},
            {"id": "bbbbbbbbbbb", "title": "Second Song", "duration": 62,
             "uploader": "Tester"}]}))
    else:
        print(json.dumps({
            "id": "dQw4w9WgXcQ", "title": "Test Video", "duration": 213,
            "uploader": "Tester",
            "thumbnail": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
            "formats": [
                {"format_id": "140", "vcodec": "none", "acodec": "mp4a.40.2",
                 "ext": "m4a", "protocol": "https", "abr": 128,
                 "url": os.environ.get("KP_TEST_UPSTREAM", "") + "/audio",
                 "filesize": 3000000},
                {"format_id": "22", "vcodec": "avc1.64001F",
                 "acodec": "mp4a.40.2", "ext": "mp4", "protocol": "https",
                 "height": 720,
                 "url": os.environ.get("KP_TEST_UPSTREAM", "") + "/combined",
                 "filesize_approx": 23000000},
                {"format_id": "136", "vcodec": "avc1", "acodec": "none",
                 "height": 720, "filesize_approx": 20000000},
                {"format_id": "137", "vcodec": "avc1.640028",
                 "acodec": "none", "ext": "mp4", "protocol": "https",
                 "height": 1080,
                 "url": os.environ.get("KP_TEST_UPSTREAM", "") + "/video",
                 "filesize": 40000000},
                {"format_id": "248", "vcodec": "vp9", "acodec": "none",
                 "height": 1080, "filesize_approx": 30000000},
                {"format_id": "313", "vcodec": "vp9", "acodec": "none",
                 "height": 2160}]}))
    sys.exit(0)
# download mode
out = args[args.index("-o") + 1]
vid = url.split("v=")[-1]
if vid.startswith("SLOW"):
    print("[download]   5.0% of ~10.00MiB at 1.00MiB/s ETA 00:09", flush=True)
    time.sleep(60)
ext = "mp4"
if "--audio-format" in args:
    ext = args[args.index("--audio-format") + 1]
path = out.replace("%(title).180B", "Test Video").replace(
    "%(title)s", "Test Video").replace("%(id)s", vid).replace(
    "%(ext)s", ext)
print("[download]  50.0% of ~10.00MiB at 2.00MiB/s ETA 00:03", flush=True)
with open(path, "wb") as f:
    f.write(b"\x00" * 2048)
print("[download] 100.0% of ~10.00MiB at 2.00MiB/s ETA 00:00", flush=True)
print(path, flush=True)
'''


def read(*parts):
    with open(os.path.join(ROOT, *parts)) as f:
        return f.read()


class StaticYouTubeTest(unittest.TestCase):
    def test_ui_present_no_competitor_branding(self):
        html = read("static", "index.html")
        for el in ("youtubeCard", "ytUrlInput", "ytFormat", "ytLibrary",
                   "ytDownloads", "ytFrame", "ytEstimate", "ytFilename",
                   "addLibraryBtn", "addLibraryBtnTop",
                   "addLibraryBtnHome"):
            self.assertIn('id="%s"' % el, html)
        for opt in ("2160", "1440", "1080", "720", "480", "360",
                    "audio-mp3", "audio-m4a", "audio-opus"):
            self.assertIn('value="%s"' % opt, html)
        self.assertIn("Only download content you have the right to keep",
                      html)
        for name in ("app.py", "static/app.js", "static/index.html",
                     "README.md", "docs/USER-GUIDE.md"):
            self.assertNotIn("metube", read(name).lower(), name)
        self.assertIn("kirraplay-suite-shell-v17", read("static", "sw.js"))
        js = read("static", "app.js")
        self.assertIn("/api/youtube/stream", js)   # stream first
        self.assertIn("ytWatchEmbed", js)          # embed fallback only
        self.assertIn("data-add-library", js)      # empty-state CTA


class _UpstreamHandler(http.server.BaseHTTPRequestHandler):
    BODY = b"\x00\x00\x00\x18ftypmp42" + b"x" * 5000
    def log_message(self, *args):
        pass
    def do_GET(self):
        rng = self.headers.get("Range") or ""
        if rng.startswith("bytes="):
            lo, _, hi = rng[6:].partition("-")
            start = int(lo or 0)
            end = int(hi) if hi else len(self.BODY) - 1
            body = self.BODY[start:end + 1]
            self.send_response(206)
            self.send_header("Content-Range", "bytes %d-%d/%d"
                             % (start, end, len(self.BODY)))
        else:
            body = self.BODY
            self.send_response(200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        self.wfile.write(body)


class LiveYouTubeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = tempfile.mkdtemp(prefix="kp-yt-home-")
        cls.lib = tempfile.mkdtemp(prefix="kp-yt-lib-")
        fake = os.path.join(cls.home, "fake-yt-dlp")
        with open(fake, "w") as f:
            f.write(FAKE_YTDLP)
        os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
        cls.upstream = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), _UpstreamHandler)
        threading.Thread(target=cls.upstream.serve_forever,
                         daemon=True).start()
        env = dict(os.environ, KIRRAPLAY_HOME=cls.home,
                   KIRRAPLAY_YTDLP=fake, KIRRAPLAY_YT_STREAM_ALLOW_LOCAL="1",
                   KP_TEST_UPSTREAM="http://127.0.0.1:%d"
                   % cls.upstream.server_address[1])
        cls.proc = subprocess.Popen(
            [sys.executable, os.path.join(ROOT, "app.py"),
             "--port", str(PORT), "--host", "127.0.0.1"],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.jar = http.cookiejar.CookieJar()
        cls.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(cls.jar))
        for _ in range(50):
            try:
                cls.call("GET", "/api/status")
                break
            except Exception:
                time.sleep(0.2)
        cls.call("POST", "/api/setup",
                 {"username": "admin", "password": "password123"})
        cls.library = cls.call("POST", "/api/libraries",
                               {"name": "Downloads", "path": cls.lib,
                                "kind": "mixed"})

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:
            cls.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.proc.kill()

    @classmethod
    def call(cls, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            BASE + path, data=data, method=method,
            headers={"Content-Type": "application/json"})
        with cls.opener.open(req, timeout=30) as resp:
            return json.loads(resp.read().decode() or "{}")

    def wait_status(self, job_id, wanted, timeout=30):
        deadline = time.time() + timeout
        while time.time() < deadline:
            jobs = self.call("GET", "/api/youtube/downloads")
            job = [j for j in jobs if j["id"] == job_id][0]
            if job["status"] in wanted:
                return job
            time.sleep(0.3)
        self.fail("job %s never reached %s (last: %s)"
                  % (job_id, wanted, job["status"]))

    def test_status_and_info_with_estimates(self):
        status = self.call("GET", "/api/youtube/status")
        self.assertTrue(status["available"])
        self.assertEqual(status["version"], "2026.01.01")
        info = self.call("POST", "/api/youtube/info",
                         {"url": "https://youtu.be/dQw4w9WgXcQ"})
        self.assertEqual(info["title"], "Test Video")
        self.assertEqual(info["duration"], 213)
        self.assertIn("youtube-nocookie.com/embed/dQw4w9WgXcQ",
                      info["embed_url"])
        # 720p video 20MB + audio 3MB; 1080p tallest = max(40,30)+3;
        # audio-only = 3MB; up-to-2160 falls back to best available.
        self.assertEqual(info["estimates"]["720"], 23000000)
        self.assertEqual(info["estimates"]["1080"], 43000000)
        self.assertEqual(info["estimates"]["audio-mp3"], 3000000)
        self.assertEqual(info["estimates"]["2160"], 43000000)
        libs = self.call("GET", "/api/libraries")
        self.assertIsInstance(libs[0]["free_bytes"], int)

    def test_invalid_url_rejected(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.call("POST", "/api/youtube/info",
                      {"url": "https://example.com/watch?v=dQw4w9WgXcQ"})
        self.assertEqual(ctx.exception.code, 400)

    def test_download_lands_in_library_and_scans(self):
        data = self.call("POST", "/api/youtube/downloads", {
            "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "title": "Test Video", "format": "720",
            "library_id": self.library["id"]})
        job = self.wait_status(data["jobs"][0]["id"], ("done", "error"))
        self.assertEqual(job["status"], "done", job.get("error"))
        self.assertEqual(job["progress"], 100)
        self.assertTrue(os.path.isfile(job["file_path"]))
        self.assertTrue(job["file_path"].startswith(self.lib))
        # auto-scan makes it appear in the library
        deadline = time.time() + 20
        titles = []
        while time.time() < deadline:
            tracks = self.call("GET", "/api/tracks")
            rows = tracks["tracks"] if isinstance(tracks, dict) else tracks
            titles = [t["title"] for t in rows]
            if titles:
                break
            time.sleep(0.5)
        self.assertTrue(titles, "downloaded file never scanned in")

    def test_playlist_entries_and_audio_download(self):
        info = self.call("POST", "/api/youtube/info", {
            "url": "https://www.youtube.com/playlist?list=PLtest123456"})
        self.assertEqual(len(info["entries"]), 2)
        data = self.call("POST", "/api/youtube/downloads", {
            "items": [{"url": e["url"], "title": e["title"]}
                      for e in info["entries"]],
            "format": "audio-mp3", "library_id": self.library["id"],
            "filename_template": "%(title)s.%(ext)s"})
        self.assertEqual(len(data["jobs"]), 2)
        for queued in data["jobs"]:
            job = self.wait_status(queued["id"], ("done", "error"))
            self.assertEqual(job["status"], "done", job.get("error"))
            self.assertTrue(job["file_path"].endswith(".mp3"))

    def test_template_traversal_rejected_and_cancel(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.call("POST", "/api/youtube/downloads", {
                "url": "https://youtu.be/dQw4w9WgXcQ", "format": "best",
                "library_id": self.library["id"],
                "filename_template": "../%(title)s.%(ext)s"})
        self.assertEqual(ctx.exception.code, 400)
        data = self.call("POST", "/api/youtube/downloads", {
            "url": "https://www.youtube.com/watch?v=SLOWvideo01",
            "title": "Slow", "format": "best",
            "library_id": self.library["id"]})
        job_id = data["jobs"][0]["id"]
        self.wait_status(job_id, ("downloading",))
        self.call("POST", "/api/youtube/downloads/%d/cancel" % job_id, {})
        job = self.wait_status(job_id, ("cancelled",))
        self.assertEqual(job["status"], "cancelled")

    def test_watch_stream_proxy_range(self):
        data = self.call("POST", "/api/youtube/stream", {
            "url": "https://youtu.be/dQw4w9WgXcQ", "format": "720"})
        self.assertEqual(data["mode"], "direct")
        self.assertEqual(data["height"], 720)
        self.assertTrue(data["stream_url"].startswith("/yt-stream/"))
        req = urllib.request.Request(
            BASE + data["stream_url"], headers={"Range": "bytes=10-99"})
        with self.opener.open(req, timeout=30) as resp:
            self.assertEqual(resp.status, 206)
            self.assertIn("bytes 10-", resp.headers["Content-Range"])
            self.assertEqual(len(resp.read()), 90)
        bad = self.call("POST", "/api/youtube/stream", {
            "url": "https://www.youtube.com/playlist?list=PLtest123456",
            "format": "720"}) if False else None
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.call("POST", "/api/youtube/stream", {
                "url": "https://example.com/watch?v=dQw4w9WgXcQ"})
        self.assertEqual(ctx.exception.code, 400)

    def test_clear_history(self):
        self.call("DELETE", "/api/youtube/downloads")
        jobs = self.call("GET", "/api/youtube/downloads")
        self.assertTrue(all(j["status"] in ("queued", "downloading",
                                            "converting") for j in jobs))


if __name__ == "__main__":
    unittest.main()
