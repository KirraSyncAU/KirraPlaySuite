#!/usr/bin/env python3
"""Split KirraPlay Suite into its four KirraSyncAU repos.

KirraPlaySuite is the source of truth (the bundle that installs all
three apps together). This script regenerates the three app repos
beside it from the suite tree so shared code never drifts:

  KirraPlay/   the player client (PWA in static/)
  KirraMedia/  the library server (app.py + docs + tests)
  KirraCast/   discovery/casting (mock renderer + cast docs + API)
  KirraPlaySuite/  this repo — bundle, installer, KirraNAS manifest

Run from the suite repo:  python3 tools/sync_repos.py
Then commit/push each repo. PNG icons stay local (GitHub snapshot
pushes are text-only); each repo carries its Style B SVG icon.

Concept, idea and project management — Rasel Mahmud (founder,
KirraSyncAU). Developers: Ashi and Arizrah. MIT licence.
Copyright contact: KirraSyncAU@gmail.com
"""
import os, re, shutil, sys

SUITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARENT = os.path.dirname(SUITE)
VERSION = open(os.path.join(SUITE, "VERSION")).read().strip()
_m = re.search(r'BUILD = "([^"]+)"',
               open(os.path.join(SUITE, "app.py")).read())
BUILD = _m.group(1) if _m else VERSION

CREDIT = ("Concept, idea, product vision and project management — "
          "**Rasel Mahmud** (founder, KirraSyncAU). Developers: Ashi and "
          "Arizrah on his team.\n\nKirraSyncAU builds open, secure, "
          "subscription-free software. Copyright contact: "
          "KirraSyncAU@gmail.com\n")

ICONS = {
"play": ('#2de6be', '''<rect x="150" y="400" width="70" height="224" rx="35" fill="#2de6be"/>
<rect x="300" y="320" width="70" height="384" rx="35" fill="#f5c451"/>
<rect x="450" y="255" width="70" height="514" rx="35" fill="#2de6be"/>
<rect x="600" y="320" width="70" height="384" rx="35" fill="#f5c451"/>
<rect x="750" y="400" width="70" height="224" rx="35" fill="#2de6be"/>
<polygon points="430,350 430,674 700,512" fill="#0a1018" stroke="#ffffff" stroke-width="26" stroke-linejoin="round"/>'''),
"media": ('#be82ff', '''<rect x="180" y="210" width="190" height="540" rx="40" fill="none" stroke="#785ac8" stroke-width="42"/>
<rect x="415" y="210" width="190" height="540" rx="40" fill="none" stroke="#be82ff" stroke-width="42"/>
<rect x="650" y="210" width="190" height="540" rx="40" fill="none" stroke="#f5c451" stroke-width="42"/>
<ellipse cx="475" cy="600" rx="46" ry="40" fill="#ffffff"/>
<path d="M515 600 V360 L615 400" fill="none" stroke="#f5c451" stroke-width="40" stroke-linecap="round"/>
<line x1="130" y1="820" x2="890" y2="820" stroke="#be82ff" stroke-width="38" stroke-linecap="round"/>'''),
"cast": ('#ffb042', '''<path d="M190 550 L512 210 L512 210 L834 550" fill="none" stroke="#ffffff" stroke-width="48" stroke-linecap="round" stroke-linejoin="round"/>
<path d="M262 480 V822 H762 V480" fill="none" stroke="#ffb042" stroke-width="48" stroke-linecap="round" stroke-linejoin="round"/>
<rect x="320" y="580" width="95" height="140" rx="28" fill="#ffffff"/>
<polygon points="400,580 552,470 552,830 400,720" fill="#ffffff"/>
<path d="M610 570 A150 150 0 0 1 610 730" fill="none" stroke="#f5c451" stroke-width="44" stroke-linecap="round"/>
<path d="M690 510 A240 240 0 0 1 690 790" fill="none" stroke="#ffb042" stroke-width="44" stroke-linecap="round"/>'''),
}

def icon_svg(key):
    accent, glyph = ICONS[key]
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">'
            '<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0" stop-color="#1a2230"/>'
            '<stop offset="1" stop-color="#080c14"/></linearGradient></defs>'
            '<rect x="12" y="12" width="1000" height="1000" rx="238" '
            'fill="url(#g)" stroke="%s" stroke-width="10"/>%s</svg>\n'
            % (accent, glyph))

APPS = {
"KirraPlay": dict(key="play", tag="the player",
  desc="Play your music in the app: queues, playlists, shuffle/repeat, "
       "resume where you left off, local files, drag & drop and open "
       "streams. Installable PWA, dark/light, keyboard shortcuts, and "
       "“Play on…” hand-off to any KirraCast room.",
  files=[("static/index.html","client/index.html"),
         ("static/app.js","client/app.js"),
         ("static/style.css","client/style.css"),
         ("static/manifest.webmanifest","client/manifest.webmanifest"),
         ("static/sw.js","client/sw.js"),
         ("tests/test_help_about.py","tests/test_help_about.py")],
  note="KirraPlay is the client half of the suite: it talks to a "
       "KirraMedia server (see the KirraMedia repo), or install all "
       "three apps together from KirraPlaySuite."),
"KirraMedia": dict(key="media", tag="the library server",
  desc="Point it at your music folders on your NAS or computer — "
       "browse-and-select, never type a path — and it scans with "
       "progress, reads tags offline, and makes everything searchable "
       "by title, artist, album and genre. Playlists with m3u "
       "import/export, resume/recent, signed expiring stream URLs, "
       "HTTP range, and on-demand transcoding for speakers. Online "
       "metadata lookup is off by default.",
  files=[("app.py","app.py"),("docs/USER-GUIDE.md","docs/USER-GUIDE.md"),
         ("tests/test_phase1.py","tests/test_phase1.py"),
         ("tools/mock_renderer.py","tools/mock_renderer.py"),
         ("tests/test_help_about.py","tests/test_help_about.py")],
  note="KirraMedia is the server core of the suite (library, auth/SSO, "
       "streaming, and the KirraCast endpoints). For the full bundle "
       "with installer and KirraNAS integration, see KirraPlaySuite."),
"KirraCast": dict(key="cast", tag="discover & cast",
  desc="Find network speakers and TVs on your home network (Sonos "
       "first, via local UPnP/DLNA — no vendor app, no cloud), group "
       "them into your own rooms, and play your KirraMedia library to "
       "them. Sonos members join a room coordinator in true sync; "
       "group volume, ungroup, rename speakers on the speaker itself, "
       "queue ownership detection with explicit Take over, and "
       "plain-words diagnostics when no speakers are found.",
  files=[("tools/mock_renderer.py","tools/mock_renderer.py"),
         ("docs/USER-GUIDE.md","docs/USER-GUIDE.md"),
         ("tests/test_help_about.py","tests/test_help_about.py")],
  note="KirraCast ships inside the KirraMedia server (see that repo) "
       "and the KirraPlaySuite bundle. This repo carries the cast "
       "design, the mock renderer used to test without real speakers, "
       "and the room/grouping behaviour."),
}

def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)

def main():
    for repo, app in APPS.items():
        dest = os.path.join(PARENT, repo)
        os.makedirs(dest, exist_ok=True)
        for src, dst in app["files"]:
            target = os.path.join(dest, dst)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copyfile(os.path.join(SUITE, src), target)
        for name in ("LICENSE", "COPYRIGHT.md"):
            shutil.copyfile(os.path.join(SUITE, name),
                            os.path.join(dest, name))
        write(os.path.join(dest, "VERSION"), VERSION + "\n")
        write(os.path.join(dest, "icon.svg"), icon_svg(app["key"]))
        write(os.path.join(dest, ".gitignore"),
              "__pycache__/\n*.pyc\n*.png\n")
        base = "https://github.com/KirraSyncAU/" + repo
        write(os.path.join(dest, "CHANGELOG.md"),
              "# Changelog\n\n## %s (build %s)\n"
              "- Help → About standard (Rasel, 30 Dec 2026): About "
              "inside Help (no separate tab) with version/build, this "
              "repo + KirraSyncAU org, releases/updates, changelog, "
              "issue link, credit (founder/concept/project management "
              "Rasel Mahmud; developers Ashi + Arizrah), MIT, "
              "KirraSyncAU@gmail.com, Copy system info (no secrets); "
              "small header/footer version click opens Help → About.\n"
              "- Synced from KirraPlaySuite %s (source of truth) by "
              "tools/sync_repos.py — edit the suite, then re-sync. "
              "Full history: https://github.com/KirraSyncAU/"
              "KirraPlaySuite/blob/main/CHANGELOG.md\n"
              % (VERSION, BUILD, VERSION))
        write(os.path.join(dest, "README.md"),
              "# %s — %s\n\n"
              "![%s icon](icon.svg)\n\n"
              "**Part of the [KirraPlay Suite](https://github.com/"
              "KirraSyncAU/KirraPlaySuite)** — KirraPlay (player), "
              "KirraMedia (library) and KirraCast (speakers), bundled "
              "as one. No subscription, no cloud account.\n\n"
              "## What it does\n\n%s\n\n"
              "## How it fits\n\n%s\n\n"
              "Version **%s** (build %s). Sibling repos: "
              "[KirraPlay](https://github.com/KirraSyncAU/KirraPlay) · "
              "[KirraMedia](https://github.com/KirraSyncAU/KirraMedia) · "
              "[KirraCast](https://github.com/KirraSyncAU/KirraCast) · "
              "[KirraPlaySuite](https://github.com/KirraSyncAU/"
              "KirraPlaySuite)\n\n"
              "## Help → About\n\n"
              "In the app, **Help → ⭐ About %s** (no separate About "
              "tab) shows version/build, links to "
              "[this repo](%s), the "
              "[KirraSyncAU organisation](https://github.com/KirraSyncAU), "
              "[releases/updates](%s/releases), the "
              "[changelog](CHANGELOG.md) and "
              "[issue reporting](%s/issues), plus **Copy system info** "
              "(no passwords, tokens or secrets). The small version in "
              "the header/footer opens it.\n\n"
              "## Credit\n\n%s\nMIT licence — see LICENSE.\n"
              % (repo, app["tag"], repo, app["desc"], app["note"],
                 VERSION, BUILD, repo, base, base, base, CREDIT))
        write(os.path.join(dest, "docs", "index.html"),
              "<!DOCTYPE html><html lang=\"en\"><head><meta charset="
              "\"utf-8\"><meta name=\"viewport\" content=\"width=device-"
              "width,initial-scale=1\"><title>%s — KirraSyncAU</title>"
              "<style>body{font-family:system-ui,sans-serif;background:"
              "#0a0e14;color:#e8eef2;margin:0;padding:2rem 1.5rem;"
              "text-align:center}img{width:120px}main{max-width:640px;"
              "margin:auto}a{color:#7dd8c3}header,footer{font-size:.8rem}"
              "textarea{width:100%%;box-sizing:border-box}</style></head>"
              "<body><header><a href=\"#about\" title=\"Help → About\">"
              "%s v%s</a></header><main>"
              "<img src=\"../icon.svg\" alt=\"%s icon\"><h1>%s</h1>"
              "<p>%s</p><p>Part of the <a href=\"https://github.com/"
              "KirraSyncAU/KirraPlaySuite\">KirraPlay Suite</a> by "
              "KirraSyncAU — no subscription, no cloud.</p>"
              "<h2>❓ Help</h2><p>Guides live in the app under "
              "<strong>Help</strong> and in the "
              "<a href=\"%s\">repository</a>.</p>"
              "<h2 id=\"about\">⭐ About %s</h2>"
              "<p>Version <strong>%s</strong> · build %s<br>"
              "Concept, idea, product vision and project management "
              "— <strong>Rasel Mahmud</strong> (founder, KirraSyncAU)."
              "<br>Developers — <strong>Ashi</strong> and "
              "<strong>Arizrah</strong>, on his team.<br>"
              "Licence: <strong>MIT</strong> · Copyright contact: "
              "<a href=\"mailto:KirraSyncAU@gmail.com\">"
              "KirraSyncAU@gmail.com</a></p>"
              "<p><a href=\"%s\">GitHub repository</a> "
              "(<a href=\"https://github.com/KirraSyncAU\">KirraSyncAU "
              "organisation</a>) · "
              "<a href=\"%s/releases\">Releases / updates</a> · "
              "<a href=\"%s/blob/main/CHANGELOG.md\">Changelog</a> · "
              "<a href=\"%s/issues\">Report an issue</a></p>"
              "<p><button type=\"button\" onclick=\"copySysInfo()\">"
              "📋 Copy system info</button> "
              "<span>No passwords, tokens or secrets.</span></p>"
              "<textarea id=\"sysInfoBox\" rows=\"5\" readonly hidden>"
              "</textarea>"
              "<script>function copySysInfo(){var t='%s %s (build %s)"
              "\\nGitHub: %s\\nBrowser: '+navigator.userAgent+"
              "'\\nPlatform: '+(navigator.platform||'unknown')+"
              "' · Language: '+(navigator.language||'unknown');"
              "function show(){var b=document.getElementById("
              "'sysInfoBox');b.hidden=false;b.value=t;b.select();}"
              "if(navigator.clipboard&&navigator.clipboard.writeText){"
              "navigator.clipboard.writeText(t).catch(show);}else{show();}"
              "}</script>"
              "</main><footer><a href=\"#about\" "
              "title=\"Help → About\">%s v%s · KirraSyncAU"
              "</a></footer></body></html>\n"
              % (repo, repo, VERSION, repo, repo, app["desc"], base,
                 repo, VERSION, BUILD, base, base, base, base,
                 repo, VERSION, BUILD, base, repo, VERSION))
        print("synced", repo, "->", dest)
    # suite icon svgs for text-only pushes
    for key in ICONS:
        write(os.path.join(SUITE, "docs", "icon-%s.svg" % key),
              icon_svg(key))
    print("suite icons written")

if __name__ == "__main__":
    main()
