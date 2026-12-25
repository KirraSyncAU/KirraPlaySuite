#!/usr/bin/env python3
"""YouTube streaming picker + download selector/args unit tests."""
import os, sys, tempfile, unittest

os.environ.setdefault("KIRRAPLAY_HOME",
                      tempfile.mkdtemp(prefix="kp-yt-unit-"))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import app  # noqa: E402

GV = "https://rr1---sn-example.googlevideo.com/videoplayback?expire=9999999999"


def fmt(**kw):
    base = {"url": GV, "protocol": "https", "ext": "mp4",
            "vcodec": "avc1.640028", "acodec": "none", "height": 1080}
    base.update(kw)
    return base


class PickStreamTest(unittest.TestCase):
    def test_mux_when_separate_taller_than_combined(self):
        formats = [fmt(height=720, acodec="mp4a.40.2"),
                   fmt(height=1080),
                   fmt(vcodec="none", acodec="mp4a.40.2", height=None,
                       ext="m4a", abr=128)]
        picked = app.pick_youtube_stream(formats, 1080)
        if app.ffmpeg_path():
            self.assertEqual(picked["mode"], "mux")
            self.assertEqual(picked["height"], 1080)
        else:
            self.assertEqual(picked["mode"], "direct")
            self.assertEqual(picked["height"], 720)

    def test_direct_combined_and_cap(self):
        formats = [fmt(height=720, acodec="mp4a.40.2"), fmt(height=1080)]
        picked = app.pick_youtube_stream(formats, 720)
        self.assertEqual(picked["mode"], "direct")
        self.assertEqual(picked["height"], 720)

    def test_rejects_non_googlevideo_and_hls(self):
        formats = [fmt(url="https://evil.example.com/v.mp4",
                       acodec="mp4a.40.2"),
                   fmt(protocol="m3u8_native", acodec="mp4a.40.2")]
        self.assertIsNone(app.pick_youtube_stream(formats, 1080))

    def test_watch_cap(self):
        self.assertEqual(app._yt_watch_cap("best"), 1080)
        self.assertEqual(app._yt_watch_cap("2160"), 1080)
        self.assertEqual(app._yt_watch_cap("720"), 720)
        self.assertEqual(app._yt_watch_cap("audio-mp3"), 1080)


class DownloadArgsTest(unittest.TestCase):
    def test_selectors_prefer_avc_aac_with_fallbacks(self):
        for preset, (_, selector) in app.DOWNLOAD_FORMATS.items():
            if preset.startswith("audio-"):
                continue
            self.assertIn("vcodec^=avc1", selector, preset)
            self.assertIn("acodec^=mp4a", selector, preset)
            self.assertTrue(selector.endswith("/b"), preset)
        self.assertIn("height<=1080", app.DOWNLOAD_FORMATS["1080"][1])

    def test_common_args_js_runtime_when_present(self):
        args = app.ytdlp_common_args()
        if args:
            self.assertIn("--js-runtimes", args)
            self.assertIn("--remote-components", args)
            self.assertIn("ejs:github", args)

    def test_download_cmd_fallback_and_merge(self):
        job = {"format_choice": "1080", "dest_path": "/tmp",
               "filename_template": "", "url": "https://youtu.be/x"}
        cmd = app._download_cmd(job)
        self.assertIn("--merge-output-format", cmd)
        self.assertIn("mp4", cmd)
        fb = app._download_cmd(job, fallback=True)
        self.assertIn("b[ext=mp4]/b", fb)
        self.assertNotIn("--merge-output-format", fb)

    def test_exact_error_detail_kept(self):
        err = "WARNING: x\nERROR: [youtube] abc: Requested format is not available\n"
        self.assertIn("Requested format is not available",
                      app.ytdlp_error_detail(err))
        self.assertIn("JavaScript runtime",
                      app._plain_ytdlp_error(err))


if __name__ == "__main__":
    unittest.main()
