# KirraPlay Suite — play, library and cast, in one bundle

**Your music, on your own network, played where you want it — no subscription, no cloud account.**

KirraPlay Suite is three apps in one bundle, made to work together:

- **KirraPlay** — the player. Play music and video in the app, build queues
  and playlists, pick up where you left off.
- **KirraMedia** — the media library server. Point it at your media folders,
  it scans and organises them, and keeps everything searchable.
- **KirraCast** — discover and cast. Find network speakers and TVs on your
  home network and send music to them.

Version **0.7.7** (build 0.7.7+20261230). It runs on a Linux computer, a NAS, or a small
home server. Everything stays on your own machine and your own network.
Online metadata lookup is **off by default** — nothing about your library is
sent anywhere unless you turn that on yourself.


<!-- kirra-e8-security -->
## 🛡 Security first — Essential Eight aligned

![Security first](https://img.shields.io/badge/Security-first-6d28d9) ![Essential Eight aligned](https://img.shields.io/badge/Essential%20Eight-aligned-0f766e) ![Password recovery](https://img.shields.io/badge/Password-recovery%20added-16a34a) ![No backdoor](https://img.shields.io/badge/No-backdoor%20%2F%20no%20default%20password-b91c1c)

**KirraPlay Suite is built security-first, following the Australian Cyber Security Centre (ACSC) Essential Eight.** Security is not an add-on: it is part of the KirraSyncAU Build SOP applied to every project — secure sign-in, least-privilege access, patching, backups, audit logging, and plain-English guidance for normal users. *(Essential Eight aligned/followed — this is a design and build standard, not a formal ACSC certification.)*

- **Secure sign-in by default** — password show/hide (👁) on every password field, live password-strength meter, confirm-password on setup/reset, and an Essential Eight recommendation card on the login and setup screens.
- **Password recovery added** — one-use recovery codes shown once at setup in an in-app modal (copy / download / print, with a “saved securely” tick before you continue), TOTP two-factor authentication with backup codes, KirraNAS SSO admin reset where connected, and local console/SSH or timed one-use USB/share reset-file recovery for the owner. **No backdoor and no default/master password.**
- **Account protection** — failed-login lockout, sessions cleared on reset, and every recovery attempt audit-logged in the Log Viewer / Agent Actions journal.
- **Essential Eight in practice** — application control and patching guidance, restricted admin privileges, multi-factor authentication, regular backups with restore testing, and hardening defaults are built into setup, Pre-Install/Post-Install and Help guidance across KirraSyncAU apps.

![KirraPlay Suite secure sign-in — password eye, strength meter, Essential Eight card and password recovery](docs/screenshots/login-essential-eight.svg)

📖 Full guide: [docs/ACCOUNT-RECOVERY.md](docs/ACCOUNT-RECOVERY.md) — recovery codes, 2FA, SSO/console reset, and what to do if you are locked out.
<!-- /kirra-e8-security -->

## Screenshots

> These are labelled placeholder panels for Phase 1, not photographs of the
> finished screens. Real screenshots will replace them once the interface is
> verified on real hardware.

![KirraPlay player panel](docs/screenshot-play.svg)
![KirraMedia library panel](docs/screenshot-media.svg)
![KirraCast speakers panel](docs/screenshot-cast.svg)

## Video (Phase 2 step 1)

- **Video library** — the same folders scan for video too (MP4, MKV, WebM,
  AVI, MOV and more), with thumbnails, search and an All / Music / Video
  filter.
- **Movies & shows** — episodes grouped by show and season from folder and
  file names (S01E02); movies listed with year. Names come from your files;
  online metadata stays off.
- **Video player** — play/pause, seek, speed, full screen, next/previous
  episode, resume where you stopped, and sidecar subtitles (.srt/.vtt
  beside the video) in the player's subtitle menu.
- **Conversion on demand** — formats a browser cannot play directly are
  converted on the server first, with progress shown; converted copies are
  cached so the next play is instant. Needs FFmpeg on the server.
- **Speakers stay audio-only; TVs get video** — "Play on…" sends music to
  speakers/rooms and music or video to TVs, and says so plainly.

## What it does

- **Music library** — add one or more music folders, scan them, and browse
  and search by artist, album, title and more. Tags are read from your files
  (the optional `mutagen` package improves tag reading when present; the app
  works without it).
- **First-run wizard** — a guided setup that lets you **browse and select**
  your music folders by clicking, instead of typing paths.
- **Play in the app** — play tracks in your browser, with a queue, shuffle,
  repeat, and **resume** — reopen the app and continue where you stopped.
- **Play on speakers & TVs** — discover network speakers and TVs that
  accept UPnP/DLNA casting (each device is asked what it can play, so TVs
  are recognised), send music anywhere and video to TVs, group devices
  into your own rooms with ★ presets and sync-state display, and control
  everything with rich now-playing (artwork, progress, queue).
- **Playlists** — create playlists in the app, and import/export standard
  `.m3u` playlist files.
- **Your own login** — the suite has its own accounts. If you run KirraNAS,
  it can also accept KirraNAS single sign-on (SSO) through standard OIDC
  settings (see the user guide) — your choice, either way.
- **Format conversion when needed** — some speakers only accept certain
  audio formats. If the optional **FFmpeg** tool is installed, the suite can
  convert a track on the fly into a format the speaker understands.

## Standalone apps

Each app also runs on its own — same codebase, same data:

    KIRRAPLAY_MODE=play   python3 app.py --port 8771   # KirraPlay only
    KIRRAPLAY_MODE=media  python3 app.py --port 8771   # KirraMedia only
    KIRRAPLAY_MODE=cast   python3 app.py --port 8771   # KirraCast only
    sudo bash install.sh --mode cast                   # native standalone

A standalone install opens on its app and hides the other apps'
navigation. The bundle (`suite`, the default) shows all three.
On KirraNAS the bundle runs on port 8772 with HTTPS 8482, Gatekeeper
pages and KirraNAS SSO; it is never installed by default — you choose
it in the App Store, native or Docker.

## YouTube — watch & download

Paste a YouTube video or playlist link in KirraPlay: watch it streamed
in the KirraPlay player via your server (up to 1080p; embedding-disabled
videos still play, embedded player is fallback only), or download it
into a library folder you choose
(quality presets best/2160p/1440p/1080p/720p/480p/360p, or audio-only
MP3/M4A/Opus) with estimated file size, free-space check, queue
progress/speed/ETA, cancel, custom file-name pattern and history.
Finished downloads are scanned into KirraMedia automatically. Downloads
use the optional **yt-dlp** tool on the server; if it is missing, an
admin can install it into the KirraPlay data folder from the app —
nothing is installed silently. Only download content you have the right
to keep; private, age-restricted, region-blocked or DRM-protected
videos cannot be fetched and are never bypassed.

## Media-client apps

KirraMedia includes a media-client API compatibility layer: point a
compatible media-client app at the Suite address and sign in with a
KirraPlay app user to browse and direct-play your library, with
resume/favourites/watched shared with the web app. See
[docs/MEDIA-CLIENT-API.md](docs/MEDIA-CLIENT-API.md) for supported
endpoints, the plain API-origin credit, and honest limits (direct
play only; not yet tested against real client apps).

## Honest limits — please read

- **Your files and open streams only.** KirraPlay Suite plays music files you
  own or have on your network, and open streams you add yourself. It does
  **not** unlock or play content locked inside subscription streaming
  services, and it does not bypass any copy protection (DRM).
- **Discovery needs the same network.** Speakers are found by announcements
  on your local network. The server and the speakers must be on the same
  home network — not a guest Wi-Fi network. Speakers on another subnet or
  VLAN segment can be found by entering that subnet under KirraCast
  **Scan extra subnets (optional)** (blank = this network only), if the server can route there.
  If nothing is found, the
  user guide has a plain-words checklist, and you can also add a speaker
  manually by its address.
- **Docker and discovery.** In Docker, the container normally sits behind
  its own little private network, which hides it from speaker announcements.
  That is why the supplied Docker setup uses **host networking** — the
  container shares the computer's own network so it can hear speakers and
  speakers can reach it back. This is explained in plain words in
  `docker-compose.yml` and the user guide.
- **Speaker format caps.** Every speaker model accepts a limited set of
  formats and quality levels. Conversion with FFmpeg covers most gaps, but
  it cannot make a speaker do something its hardware cannot do, and
  converting can take a moment on slower machines.
- **32-bit machines.** The suite is plain Python with no heavy dependencies,
  so it can run on older 32-bit hardware. Scanning a large library and
  converting audio will simply be slower there. Keep expectations gentle on
  very old machines.
- **Phase 1 scope.** This first phase is music-first: library, in-app play,
  casting, playlists and resume. It is not yet a full video library, and
  some polish is still to come. Verification on a wide range of real
  speakers and home networks is still in progress.

## Install

KirraPlay Suite is **not published for download yet**. The instructions below
work from the folder you downloaded or copied onto your machine — there is
no download link to fetch from.

You need: a Linux machine with **Python 3.9 or newer**. Optional but
recommended: **FFmpeg** (audio conversion for speakers) and **mutagen**
(better tag reading).

### Option A — Native install (recommended for speaker discovery)

From the folder you downloaded/copied:

```bash
sudo bash install.sh
```

The installer works on Debian/Ubuntu, Fedora and Arch families. It installs
Python 3 and FFmpeg if needed, copies the app to `/opt/kirraplaysuite`,
creates a dedicated `kirraplay` system user, sets up a service that starts
on boot, and prints the address to open, like `http://<your-server-ip>:8771/`.
Your data is kept in `/opt/kirraplaysuite-data` and is preserved if you run
the installer again to repair or update.

To remove it later (your data is kept):

```bash
sudo bash install.sh --uninstall
```

### Option B — Docker

From the folder you downloaded/copied:

```bash
docker compose up -d --build
```

Then open `http://<your-server-ip>:8771/`. Edit `docker-compose.yml` first
to point the music volume at your own music folder (read-only is fine). The
compose file uses host networking so speaker discovery works — the comments
in the file explain why, in plain words.

### Option C — Run from source (try it, no install)

From the folder you downloaded/copied:

```bash
python3 app.py --port 8771
```

Then open `http://127.0.0.1:8771/` on that machine, or
`http://<your-server-ip>:8771/` from another device on your network. Data is
stored alongside the app by default, or wherever the `KIRRAPLAY_HOME`
environment variable points. Stop it with Ctrl+C.

## First run

Open the address above and follow the wizard: create your account, browse
and select your music folders, let the first scan finish, then press play —
in the app, or on a speaker. The full plain-words walkthrough is in
[docs/USER-GUIDE.md](docs/USER-GUIDE.md).

## How it is built

- Python 3.9+, **standard library only** — no packages required to run.
- SQLite for the library database, stored in your data folder.
- Optional FFmpeg for audio conversion; optional mutagen for richer tags.
- One port: **8771**. Health/status check: `GET /api/status`.
- No subscription, no cloud, no account with anyone else. Online metadata
  lookup is off by default.

## KirraNAS bundle

KirraPlay Suite can also be installed as one bundle from the KirraNAS App
Store, with a choice of native or Docker install and optional KirraNAS SSO.
The integration details are in
[docs/KIRRANAS-BUNDLE.md](docs/KIRRANAS-BUNDLE.md) and
`kirranas-bundle.json`. It is never installed by default — you choose it.

## Help → About

In the app, **Help → ⭐ About** (no separate About tab) shows the version
and build, links to this repo, the
[KirraSyncAU organisation](https://github.com/KirraSyncAU),
[releases/updates](https://github.com/KirraSyncAU/KirraPlaySuite/releases),
the [changelog](CHANGELOG.md) and
[issue reporting](https://github.com/KirraSyncAU/KirraPlaySuite/issues),
plus **📋 Copy system info** (app/version/build/browser only — no
passwords, tokens or secrets). The small version in the header/footer
opens it. Standalone KirraPlay/KirraMedia/KirraCast modes name their own
app and repo there. From a terminal: `python3 app.py --about`.

## Credit

Concept, idea, product vision and project management — **Rasel Mahmud**
(founder, KirraSyncAU). Developers Ashi and Arizrah, on his team.

Upstream tools are credited, never forked or rebranded: FFmpeg (audio
conversion), mutagen (tag reading) and yt-dlp (YouTube downloads)
remain the work of their own projects
under their own licences.

## Licence

MIT licence — see [LICENSE](LICENSE). Copyright and takedown notices: see
[COPYRIGHT.md](COPYRIGHT.md) — contact **KirraSyncAU@gmail.com**.


**Speakers on another subnet?** In KirraCast, **Scan extra subnets (optional)**: leave blank for this network only. Example for second network: `192.168.22.0/24` — tap **Save**, then **Scan now**, and every address there is checked every address in them directly (progress and cancel shown), merged with the default results. Private home-network ranges only, up to 4,096 addresses; the server must be able to route to those subnets.
