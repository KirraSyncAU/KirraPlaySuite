#!/usr/bin/env python3
"""Phase 2 step 2: KirraMedia library GUI backend.

Walks: setup -> add typed libraries -> scan (folder poster/cover art) ->
home (continue watching/listening, recently added, favourites, counts) ->
catalog walls (movies/shows/albums/artists, sort/filter/search) ->
detail pages (movie/show/album/artist) -> global search ->
favourite + watched marking, per-user isolation, progress auto-watched.

Run:  python3 -m unittest discover -s tests -v
"""
import http.cookiejar, json, os, shutil, sqlite3, subprocess, sys, tempfile
import time, unittest, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
APP_PORT = 18773
BASE = "http://127.0.0.1:%d" % APP_PORT


def make_media(folder):
    show = os.path.join(folder, "Harbour Lights", "Season 1")
    movies = os.path.join(folder, "Movies")
    album = os.path.join(folder, "Music", "Test Artist", "First Album")
    for d in (show, movies, album):
        os.makedirs(d)

    def clip(out, seconds=4):
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi",
             "-i", "testsrc=duration=%d:size=320x180:rate=10" % seconds,
             "-f", "lavfi", "-i", "sine=frequency=440:duration=%d" % seconds,
             "-codec:v", "libx264", "-pix_fmt", "yuv420p",
             "-codec:a", "aac", "-shortest", "-y", out], check=True)

    def song(out, title, track_no):
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi",
             "-i", "sine=frequency=523:duration=3",
             "-metadata", "title=%s" % title,
             "-metadata", "artist=Test Artist",
             "-metadata", "album=First Album",
             "-metadata", "track=%d" % track_no,
             "-metadata", "date=2024", "-y", out], check=True)

    def art(out, colour):
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi",
             "-i", "color=c=%s:size=200x300" % colour,
             "-frames:v", "1", "-y", out], check=True)

    clip(os.path.join(movies, "Sample Movie (2024).mp4"))
    art(os.path.join(movies, "poster.jpg"), "teal")
    clip(os.path.join(show, "Harbour Lights S01E01 Arrival.mp4"))
    clip(os.path.join(show, "Harbour Lights S01E02 Departure.mp4"))
    song(os.path.join(album, "01 Opening.mp3"), "Opening", 1)
    song(os.path.join(album, "02 Closing.mp3"), "Closing", 2)
    art(os.path.join(album, "cover.jpg"), "purple")


class Client:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar))

    def call(self, method, path, body=None, raw=False):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(BASE + path, data=data, method=method)
        if data:
            req.add_header("Content-Type", "application/json")
        try:
            with self.opener.open(req, timeout=20) as r:
                payload = r.read()
                return r.status, (payload if raw else json.loads(payload or b"{}"))
        except urllib.error.HTTPError as e:
            payload = e.read()
            try:
                return e.code, json.loads(payload or b"{}")
            except Exception:
                return e.code, payload


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg needed for sample media")
class MediaGuiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kirramedia-gui-")
        cls.media = os.path.join(cls.tmp, "media")
        os.makedirs(cls.media)
        make_media(cls.media)
        cls.home = os.path.join(cls.tmp, "home")
        env = dict(os.environ, KIRRAPLAY_HOME=cls.home,
                   KIRRAPLAY_PORT=str(APP_PORT))
        cls.proc = subprocess.Popen(
            [sys.executable, os.path.join(ROOT, "app.py")],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        cls.c = Client()
        for _ in range(50):
            try:
                status, _ = cls.c.call("GET", "/api/status")
                if status == 200:
                    break
            except Exception:
                pass
            time.sleep(0.2)
        status, body = cls.c.call("POST", "/api/setup",
                                  {"username": "admin", "password": "testpass123"})
        assert status == 200, body
        status, lib = cls.c.call("POST", "/api/libraries",
                                 {"name": "All media", "path": cls.media,
                                  "kind": "mixed"})
        assert status == 200 and lib["kind"] == "mixed", lib
        cls.lib_id = lib["id"]
        status, scan = cls.c.call("POST", "/api/libraries/%d/scan" % cls.lib_id, {})
        assert status == 200, scan
        for _ in range(100):
            status, state = cls.c.call("GET", "/api/scans/" + scan["scan_id"])
            if state.get("done"):
                break
            time.sleep(0.2)
        assert state["status"] == "complete", state
        status, tracks = cls.c.call("GET", "/api/tracks?limit=100")
        cls.by_title = {t["title"]: t for t in tracks["tracks"]}
        assert len(cls.by_title) == 5, cls.by_title.keys()

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:
            cls.proc.wait(timeout=5)
        except Exception:
            cls.proc.kill()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_01_libraries_typed_counts_and_art(self):
        status, libs = self.c.call("GET", "/api/libraries")
        self.assertEqual(status, 200)
        lib = libs[0]
        self.assertEqual((lib["kind"], lib["movie_count"],
                          lib["episode_count"], lib["song_count"]),
                         ("mixed", 1, 2, 2))
        movie = self.by_title["Sample Movie"]
        self.assertTrue(movie["art_url"].endswith("/art"), movie)
        status, body = self.c.call("GET", movie["art_url"], raw=True)
        self.assertEqual(status, 200)
        self.assertTrue(body[:2] == b"\xff\xd8")  # JPEG poster from folder
        song = self.by_title["Opening"]
        self.assertTrue(song["art_url"].endswith("/art"), song)  # cover.jpg

    def test_02_home_continue_recent_counts(self):
        movie = self.by_title["Sample Movie"]
        song = self.by_title["Opening"]
        self.c.call("POST", "/api/progress",
                    {"track_id": movie["id"], "position": 20, "duration": 40})
        self.c.call("POST", "/api/progress",
                    {"track_id": song["id"], "position": 15, "duration": 30})
        status, home = self.c.call("GET", "/api/home")
        self.assertEqual(status, 200)
        self.assertEqual([t["title"] for t in home["continue_watching"]],
                         ["Sample Movie"])
        self.assertEqual(home["continue_watching"][0]["progress_pct"], 50)
        self.assertEqual([t["title"] for t in home["continue_listening"]],
                         ["Opening"])
        self.assertEqual(len(home["recently_added"]), 5)
        self.assertEqual(home["counts"],
                         {"movies": 1, "shows": 1, "music_videos": 0, "albums": 1, "artists": 1,
                          "songs": 2, "videos": 3})

    def test_03_catalog_walls_sort_filter(self):
        status, movies = self.c.call("GET", "/api/catalog?kind=movies")
        self.assertEqual([i["title"] for i in movies["items"]], ["Sample Movie"])
        status, shows = self.c.call("GET", "/api/catalog?kind=shows")
        show = shows["items"][0]
        self.assertEqual((show["name"], show["episode_count"],
                          show["seasons"], show["unplayed_count"]),
                         ("Harbour Lights", 2, [1], 2))
        status, albums = self.c.call("GET", "/api/catalog?kind=albums")
        self.assertEqual((albums["items"][0]["name"],
                          albums["items"][0]["artist"],
                          albums["items"][0]["track_count"]),
                         ("First Album", "Test Artist", 2))
        status, artists = self.c.call("GET", "/api/catalog?kind=artists")
        self.assertEqual(artists["items"][0]["albums"], ["First Album"])
        status, found = self.c.call("GET", "/api/catalog?kind=shows&q=harbour")
        self.assertEqual(found["total"], 1)
        status, none = self.c.call("GET", "/api/catalog?kind=movies&q=zzz")
        self.assertEqual(none["total"], 0)
        status, bad = self.c.call("GET", "/api/catalog?kind=nope")
        self.assertEqual(status, 400)

    def test_04_detail_pages_and_search(self):
        movie = self.by_title["Sample Movie"]
        status, d = self.c.call("GET", "/api/detail?kind=movie&id=%d" % movie["id"])
        self.assertEqual(d["item"]["title"], "Sample Movie")
        status, d = self.c.call(
            "GET", "/api/detail?kind=show&name=Harbour%20Lights")
        self.assertEqual([e["episode"] for e in d["seasons"][0]["episodes"]],
                         [1, 2])
        status, d = self.c.call(
            "GET", "/api/detail?kind=album&artist=Test%20Artist&name=First%20Album")
        self.assertEqual([t["title"] for t in d["tracks"]],
                         ["Opening", "Closing"])
        self.assertTrue(d["art_url"])
        status, d = self.c.call("GET", "/api/detail?kind=artist&name=Test%20Artist")
        self.assertEqual(d["albums"][0]["name"], "First Album")
        status, r = self.c.call("GET", "/api/search?q=harbour")
        self.assertEqual(r["shows"], ["Harbour Lights"])
        self.assertEqual(len(r["tracks"]), 2)
        status, r = self.c.call("GET", "/api/search?q=first")
        self.assertEqual(r["albums"],
                         [{"artist": "Test Artist", "name": "First Album"}])

    def test_05_favorite_watched_per_user(self):
        movie = self.by_title["Sample Movie"]
        status, r = self.c.call("POST", "/api/tracks/%d/state" % movie["id"],
                                {"favorite": True, "played": True})
        self.assertEqual((r["favorite"], r["played"]), (True, True))
        status, home = self.c.call("GET", "/api/home")
        self.assertEqual([t["title"] for t in home["favorites"]],
                         ["Sample Movie"])
        status, favs = self.c.call("GET", "/api/catalog?kind=movies&only=favorites")
        self.assertEqual(favs["total"], 1)
        status, unplayed = self.c.call(
            "GET", "/api/catalog?kind=movies&only=unplayed")
        self.assertEqual(unplayed["total"], 0)
        # progress near the end auto-marks watched/played
        ep = self.by_title["Arrival"]
        self.c.call("POST", "/api/progress",
                    {"track_id": ep["id"], "position": 3.9, "duration": 4})
        status, shows = self.c.call("GET", "/api/catalog?kind=shows")
        self.assertEqual(shows["items"][0]["unplayed_count"], 1)
        # second user sees none of admin's state
        import app as appmod
        conn = sqlite3.connect(os.path.join(self.home, "kirraplaysuite.db"))
        conn.execute(
            "INSERT INTO users(username,password_hash,is_admin,created_at)"
            " VALUES(?,?,0,?)",
            ("family", appmod.hash_password("familypass123"), int(time.time())))
        conn.commit(); conn.close()
        other = Client()
        status, _ = other.call("POST", "/api/login",
                               {"username": "family",
                                "password": "familypass123"})
        self.assertEqual(status, 200)
        status, home2 = other.call("GET", "/api/home")
        self.assertEqual(home2["favorites"], [])
        self.assertEqual(home2["continue_watching"], [])
        status, movies2 = other.call("GET", "/api/catalog?kind=movies")
        self.assertFalse(movies2["items"][0]["favorite"])
        self.assertFalse(movies2["items"][0]["played"])


if __name__ == "__main__":
    unittest.main()
