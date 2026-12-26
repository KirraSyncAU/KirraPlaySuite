#!/usr/bin/env python3
"""KirraMedia parity: Music Videos, Play/Shuffle All, sorts, Play on surfaces."""
import http.cookiejar, json, os, shutil, subprocess, sys, tempfile
import time, unittest, urllib.error, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
PORT = 18791
BASE = "http://127.0.0.1:%d" % PORT

class Client:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar))
    def call(self, method, path, body=None):
        req = urllib.request.Request(BASE + path, method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Content-Type": "application/json"})
        try:
            with self.op.open(req, timeout=30) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

class ParityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.mv = os.path.join(cls.tmp, "MusicVideos"); os.makedirs(cls.mv)
        cls.mov = os.path.join(cls.tmp, "Movies"); os.makedirs(cls.mov)
        for folder, name, secs in ((cls.mv, "Alpha Clip (2023).mp4", 3),
                                   (cls.mv, "Beta Clip (2025).mp4", 6),
                                   (cls.mov, "Sample Movie (2024).mp4", 4)):
            subprocess.run(["ffmpeg","-v","error","-f","lavfi",
                "-i","testsrc=duration=%d:size=320x180:rate=10" % secs,
                "-f","lavfi","-i","sine=frequency=440:duration=%d" % secs,
                "-codec:v","libx264","-pix_fmt","yuv420p","-codec:a","aac",
                "-shortest","-y",os.path.join(folder,name)], check=True)
        env = dict(os.environ, KIRRAPLAY_HOME=os.path.join(cls.tmp,"data"),
                   KIRRAPLAY_PORT=str(PORT))
        cls.proc = subprocess.Popen([sys.executable, os.path.join(ROOT,"app.py")],
                                    env=env, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL)
        cls.c = Client()
        for _ in range(60):
            try:
                s,_ = cls.c.call("GET","/api/status")
                if s == 200: break
            except Exception: pass
            time.sleep(0.5)
        cls.c.call("POST","/api/setup",{"username":"admin","password":"adminpass1"})
        for name,path,kind in (("Clips",cls.mv,"music_videos"),
                               ("Films",cls.mov,"movies")):
            s,d = cls.c.call("POST","/api/libraries",
                             {"name":name,"path":path,"kind":kind})
            assert s in (200,201), d
            _,scan = cls.c.call("POST","/api/libraries/%d/scan" % d["id"], {})
            for _ in range(60):
                _,st = cls.c.call("GET","/api/scans/" + scan["scan_id"])
                if st.get("status") in ("done","error"): break
                time.sleep(0.5)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate(); shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_music_videos_tab_catalog_and_detail(self):
        s,d = self.c.call("GET","/api/catalog?kind=music_videos")
        self.assertEqual(s,200); self.assertEqual(d["total"],2)
        s,m = self.c.call("GET","/api/catalog?kind=movies")
        self.assertEqual(m["total"],1)  # clips not in Movies
        s,det = self.c.call("GET","/api/detail?kind=music_video&id=%d"
                            % d["items"][0]["id"])
        self.assertEqual(s,200); self.assertEqual(det["kind"],"music_video")
        _,home = self.c.call("GET","/api/home")
        self.assertEqual(home["counts"]["music_videos"],2)

    def test_sorts_and_filters(self):
        _,d = self.c.call("GET","/api/catalog?kind=music_videos&sort=duration")
        self.assertGreaterEqual(d["items"][0]["duration"],
                                d["items"][1]["duration"])
        _,d = self.c.call("GET","/api/catalog?kind=music_videos&sort=year")
        self.assertEqual(d["items"][0]["year"],2025)
        _,d = self.c.call("GET","/api/catalog?kind=music_videos&sort=title_desc")
        self.assertTrue(d["items"][0]["title"].startswith("Beta"))
        tid = d["items"][0]["id"]
        self.c.call("POST","/api/tracks/%d/state" % tid,
                    {"favorite":True,"played":True})
        _,w = self.c.call("GET","/api/catalog?kind=music_videos&only=watched")
        self.assertEqual([i["id"] for i in w["items"]],[tid])
        _,u = self.c.call("GET","/api/catalog?kind=music_videos&only=unwatched")
        self.assertNotIn(tid,[i["id"] for i in u["items"]])
        _,r = self.c.call("GET","/api/catalog?kind=music_videos&sort=rating")
        self.assertEqual(r["items"][0]["id"],tid)

    def test_ui_surfaces(self):
        html = open(os.path.join(ROOT,"static/index.html")).read()
        js = open(os.path.join(ROOT,"static/app.js")).read()
        for needle in ('data-media-tab="music_videos"','id="catalogPlayAll"',
                       'id="catalogShuffleAll"','id="shufflePlaylistBtn"',
                       'value="music_videos"','value="duration"',
                       'value="rating"','value="watched"'):
            self.assertIn(needle, html)
        for needle in ("data-detail-shuffle","data-queue-cast","miniPlayer",
                       "miniNext","embed/open","Play audio in room",
                       "data-playon-kroom","Play audio on speaker",
                       "catalogTracks","shuffled("):
            self.assertIn(needle, js + html)

if __name__ == "__main__":
    unittest.main()


class EmbedTest(ParityTest):
    def test_embed_open(self):
        f = os.path.join(self.mv, "Alpha Clip (2023).mp4")
        s, d = self.c.call("POST", "/api/embed/open", {"path": f})
        self.assertEqual(s, 200, d)
        self.assertEqual(d["media_type"], "video")
        s, d = self.c.call("POST", "/api/embed/open", {"path": "/etc/hosts"})
        self.assertEqual(s, 400)
