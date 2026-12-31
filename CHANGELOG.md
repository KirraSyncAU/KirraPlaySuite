# Changelog

## 0.7.9 — 31 Dec 2026
- HTTPS/Gatekeeper loading + YouTube download batch fix: public base now trusts X-Forwarded-Host/Proto from the KirraNAS HTTPS proxy (was building http://127.0.0.1:8772 redirect/stream URLs, SSO loop); session + OIDC-state cookies use SameSite=None; Secure behind forwarded HTTPS so the Gatekeeper iframe keeps the session (direct LAN HTTP keeps Lax); yt-dlp JS runtime finder now also checks the data-folder tools and system deno/node locations (PATH-only missed the bundle deno, fetch/download failed 'format not available' on hub12), status reports the JS runtime, downloader install uses yt-dlp[default]. Shell v20. Embedded KirraNAS bundle synced to 0.7.9 (was stale 0.7.7).

## 0.7.8 — 31 Dec 2026
- Login SOP standard applied (Rasel approved): password eye + strength on every password field, Essential Eight recommendation, fixed Good/Caution/Bad/Info status colours, Forgot password help, Continue with KirraNAS (SSO) hint, theme selector, favicon, confirm password on setup, in-app modal + recovery-codes copy/download/print. No browser alert/confirm/prompt popups.


## 0.7.7
- Help → About standard (Rasel, 30 Dec 2026; build 0.7.7+20261230, shell v19): About inside Help (no separate tab) with version/build, mode-aware GitHub repo + KirraSyncAU org, releases/updates, changelog, issue link, credit (founder/concept/project management Rasel Mahmud; developers Ashi + Arizrah), MIT, KirraSyncAU@gmail.com, 📋 Copy system info (no secrets); small header/footer version click opens Help → About. `app.py --about` and mock renderer `--about` print the same. Synced to KirraPlay/KirraMedia/KirraCast repos.
- KirraCast Edit group: after creating a room/group, **✎ Edit group** renames it and adds/removes members from a checkbox list (newly scanned devices included, online/offline + coordinator shown), ↑↓ reorders members and groups, ★ preset and delete in the ⋮ menu; group list shows member names, count and online status. Order is saved (first member = coordinator). Shell v18.

## 0.7.6
- KirraCast discovery fix: SSDP now searches ZonePlayer + AVTransport explicitly (Sonos speakers often ignore MediaRenderer/ssdp:all), sends M-SEARCH on every local interface (multi-homed/Docker hosts), longer timeout, dedupe by UDN; unicast subnet probing uses same targets.

## 0.7.5 — Edit library on every surface
- Library action labelled **Edit** (not Modify) with **Remove** beside it on Home cards, Media folders cards and the catalog header (select a library there to edit/remove it). Non-admins see a plain note instead of the buttons. Shell v17.
- **Browse by folder** in Media folders: folder grid + breadcrumbs inside a library, search/type filter within library/folder, ▶ Play All / Shuffle folder (including subfolders).

## 0.7.4 — Music Videos, Play/Shuffle All, sorts, audio-only cast, mini player
- KirraMedia Music Videos tab/library kind (poster wall, detail, home count; clips excluded from Movies).
- Play all / Shuffle all on Movies/Shows/Music Videos/Albums/Artists catalogs, detail pages and playlists.
- Sort title A-Z/Z-A, year, recently added, duration, most-played/favourite, favourites first; watched/unwatched filter.
- Play on… from cards, detail, queue rows, playlists, music videos; video to speaker = "Play audio on speaker" (FFmpeg audio extraction stream), video to TV full; rooms as targets; cast now-playing prev/next/pause.
- Autoplay next fixed for audio+video; mini player with prev/play-pause/next everywhere.
- File Browser preview embed contract (?embed=1&path=..., POST /api/embed/open) documented in docs/KIRRANAS-BUNDLE.md.

## 0.7.3 — KirraCast TV scan, 3-dot menus, plain subnet scan

- Explicit **Scan for speakers**, **Scan for TVs** and combined scan;
  results report speaker/TV counts separately, and the extra-subnet
  wide scan covers TVs as well as speakers. Devices are labelled
  🔊 Speaker / 📺 TV everywhere.
- Every device card has a **⋮** menu: Add to room, Create room with
  this device, Rename, Volume, Diagnostics, Forget. Every room card
  has **⋮**: Rename, Members, preset, Delete.
- Subnet field is plain: **Scan extra subnets (optional)** — "Leave
  blank for this network only. Example for second network:
  192.168.22.0/24" — with distinct **Save** and **Scan now** buttons,
  the saved value shown, and the last scan result count kept.
  Shell v15.

## 0.7.2 — Modify / Remove library

- Every KirraMedia library card (Home and Media folders) now has
  **Modify** and **Remove** for admins. Modify renames, re-types
  (mixed/music/movies/shows) or re-points the library at a folder
  chosen browse-and-select, then rescans; tracks at the same relative
  path in the new folder keep favourites/resume/playlists.
- Remove asks first, in plain words: files are NOT deleted — only the
  library entry and its indexed tracks/state are cleaned.
  `PUT/DELETE /api/libraries/<id>` (admin). Shell v14.

## 0.7.1 — SVG icons, JS-runtime status, KirraCast subnet scan

- App icons ship as SVG (icon-play/media/cast/suite.svg) and
  index/manifest/service-worker reference them: PNG icons never
  reached the KirraNAS embedded bundle, so hub12 showed missing
  icons for the Suite and all three apps.
- KirraCast **Scan subnets**: leave blank for the default network
  scan, or enter subnets (e.g. 192.168.11.0/24, 192.168.22.0/24) and
  Discover also probes every address in them directly (unicast SSDP +
  description addresses, progress %, cancel), merged and deduped with
  the default results — speakers on another subnet/VLAN are found if
  the server can route to them. Saved on the server; private ranges
  only, capped at 4,096 addresses. Shell v13.
- YouTube status now reports the JS runtime (deno/node) yt-dlp
  will use for challenge checks; KirraNAS bundle installs
  yt-dlp + deno/node + ffmpeg (Docker and native).

## 0.7.0 — Jellyfin-compatible API layer for KirraMedia

- Media-client apps that speak the Jellyfin client API can sign in
  with KirraPlay accounts, browse libraries/movies/episodes/music,
  search, view artwork, direct-play with Range seeking, and sync
  resume/favourites/watched with the web app. Reference only, no
  branding/fork; honest limits in docs/JELLYFIN-COMPAT.md (direct
  play only, no transcoding profiles/Live TV/plugins, not yet
  tested against real client apps).

## 0.6.1 — YouTube playback/download fixes, Add library

- Watch here now streams through the KirraPlay player via the server
  (yt-dlp-resolved direct media, Range proxy for combined formats,
  live FFmpeg mux for separate video+audio up to 1080p, expired-link
  re-resolve keeping position); embedded player is fallback only.
  Fixes "This video is unavailable" for embedding-disabled videos.
- Downloads: selectors prefer AVC+AAC (MP4-mergeable) with wide
  fallbacks, yt-dlp calls pass a JavaScript runtime (deno/node) +
  EJS solver for YouTube challenge checks, one automatic retry with
  a simpler combined format, and the exact yt-dlp error is shown in
  the job log.
- KirraMedia: prominent ＋ Add library buttons (tab header, Home
  libraries card, empty states) opening the browse-and-select picker.

## 0.6.0 — YouTube watch & download

- Paste a YouTube video/playlist link in KirraPlay: metadata
  (title/thumbnail/duration/entries) via yt-dlp when present, public
  oEmbed fallback otherwise; watch in the embedded (no-cookie) player.
- Download queue: quality presets best/2160p/1440p/1080p/720p/480p/
  360p and audio-only MP3/M4A/Opus, estimated size per quality before
  downloading, free-space check with warning, custom file-name
  pattern, progress %/speed/ETA, cancel, history; downloads land in a
  chosen library folder (browse-and-select) and are scanned into
  KirraMedia automatically. Playlist download-all or per-video.
- yt-dlp is optional and never installed silently: an admin can
  install it into the data folder from the app, with progress, or
  install it on the server and restart. Plain errors for private /
  age-restricted / blocked / DRM content; no bypass, no cookies.
- Shell cache v9.

## Unreleased — landing/auth loading fix

- Fixed stuck “Loading rooms…” / “Loading folders…” modals before
  sign-in: `[hidden]` now always wins over modal `display:flex`.
- Before setup / when signed out, only the landing shows (setup
  wizard, KirraNAS SSO, or app login); any API 401 closes modals,
  clears loading states and returns to landing with a plain message.
- Rooms/folders loading always resolves to content, empty or error
  within its timeout. Shell cache v8.

## 0.5.0 — Phase 2 step 4: Suite bundle & standalone apps

- Standalone modes: `KIRRAPLAY_MODE=play|media|cast|suite` (or
  `--mode`, `install.sh --mode`); single-app installs open on their
  app, hide other nav, share the same data/engine.
- Installer: `--mode`/`--port`, config preserved across updates in
  `kirraplaysuite.env` (mode, port, OIDC/SSO), health check before
  success, progress in plain words.
- Docker/compose: mode env, healthcheck, OIDC CA wiring, host
  networking kept for discovery.
- KirraNAS bundle contract: ports 8772/8482, Gatekeeper, OIDC incl.
  `KIRRAPLAY_OIDC_CA_FILE`, native+Docker choice, never installed by
  default, update preserves data+config.
- README/USER-GUIDE/REPOS refresh; packaging + mode tests.

All notable changes to KirraPlay Suite are recorded here.

## 0.4.0 — Phase 2 step 3: KirraCast TVs, grouping, now-playing (unreleased)

- TV renderer support: discovery asks each device what it can play
  (ConnectionManager sink protocols), so TVs are recognised as 📺 TV
  and speakers as 🔊 Speaker. Video + audio cast to TVs with artwork;
  video to a speaker is refused plainly and greyed out in Play on….
- Cast from detail pages, poster cards, track rows, playlists and the
  current queue; your rooms are Play on… targets too.
- Grouping polish: ★ room presets with Apply preset (group only),
  group previous/next/pause/resume/stop, sync-state display with
  coordinator, joined-in-sync vs same-stream members, online count.
- Rich now-playing: artwork, title, artist/album, progress, queue
  position; signed artwork URLs for devices that cannot log in.
- Device rename survives rediscovery; Forget removes a device and its
  room membership; remembered devices auto-reconnect/repair control
  URLs when they come back.
- Diagnostics: Network check card (online/TV/speaker counts, offline
  remembered devices, Docker host-networking) plus VLAN/mDNS, guest
  Wi-Fi, AP-isolation and TV-awake hints in plain words.
- Honest limits unchanged: no proprietary phone-to-TV casting protocol
  claims (research-gated Phase 4); speakers remain audio-only.
- Tests 22/22 (17 previous + 5 KirraCast with mock TV + mock speaker).

## 0.3.0 — Phase 2 step 2: KirraMedia library GUI (unreleased)

- Home: Continue watching / Continue listening with resume progress,
  Recently added, Favourites, library counts by type.
- Poster/card walls for Movies, Shows, Albums and Artists with
  search, sort (title/recent/year/artist), favourites/unwatched filter
  and per-library filter; libraries carry a type (music/movies/shows/mixed).
- Detail pages for movie, show (seasons/episodes), album and artist
  with play-all / queue-all / Play on… (audio).
- Global search across tracks, shows, albums and artists.
- Per-user favourites and watched/played marking (♥ / ✓), auto-marked
  watched at 90% progress; every user keeps their own state.
- Offline artwork from folder poster/cover/folder images; online
  metadata lookup remains off by default.
- Tests 17/17 (7 Phase 1 + 5 video + 5 library GUI).

## 0.2.0 — Phase 2 step 1: KirraPlay video (unreleased)

- Video library scan (MP4/MKV/WebM/AVI/MOV/WMV/FLV/MPG/TS/3GP/OGV) in the
  same media folders, with ffprobe codecs/size/duration, thumbnails,
  All / Music / Video filter and search including show names.
- Movies & shows grouping from folder/filename (folder = show, SxxExx and
  1x02 parsing, movie year); online metadata remains off.
- Video player: play/pause/seek/speed/full screen/next/previous, resume,
  sidecar .srt/.vtt subtitles served as WebVTT.
- Transcode-on-demand for browser-incompatible video with progress,
  cached converted MP4 with range streaming.
- Play on… stays audio-cast honest: speakers refuse video plainly.
- Landing sign-in: setup-wizard button for app-only users before setup;
  after setup only KirraNAS SSO or app-user sign-in.
- Tests 12/12 (7 Phase 1 + 5 video).

## 0.1.0 — Phase 1 (unreleased)

First phase of the three-app bundle: KirraPlay (player), KirraMedia (music
library server) and KirraCast (discover/cast to network speakers and TVs).

### Added

- Music library: add folders with a browse-and-select first-run wizard,
  scan, browse and search.
- In-app playback with queue, playlists (including `.m3u` import/export)
  and resume where you left off.
- Casting to network speakers and TVs that accept UPnP/DLNA, with manual
  add-by-address when discovery cannot see a device.
- Own user accounts, plus optional KirraNAS single sign-on via OIDC
  environment variables.
- Optional FFmpeg audio conversion for speakers with limited format
  support; optional mutagen for richer tag reading.
- Packaging: native installer (`install.sh`, systemd service), Dockerfile
  and `docker-compose.yml` (host networking for discovery), KirraNAS bundle
  manifest (`kirranas-bundle.json`) and integration notes.
- Documentation: README, plain-words user guide, bundle integration doc.

### Honest status

- **Verified locally 25 December 2026:** integration test suite 6/6
  (setup/auth, browse/scan/search, signed stream + range + tamper
  rejection + transcode, playlist m3u round-trip + resume, mock-speaker
  cast/queue-ownership/Take-over, lockout + PWA shell) and a fresh-session
  walkthrough (wizard → library → scan → search → play → playlist →
  diagnostics → logout/login). Docker build not verified (no Docker on the
  build machine); native installer syntax-checked only.
- **Pending verification on real speakers and real home networks.** Phase 1
  has not yet been proven across a wide range of speaker models, routers
  and network layouts. Discovery, casting and format conversion may behave
  differently on your hardware — reports are welcome.
- Music-first scope: this is not yet a full video library.
- Network-share credentials (SMB/NFS sign-in inside the app) are designed
  and documented but **not yet built** — for now, use folders already
  mounted on the machine.
- Not published anywhere yet; install from a local copy of the folder.

### Credit

Concept, idea, product vision and project management — Rasel Mahmud
(founder, KirraSyncAU). Developers Ashi and Arizrah, on his team.
Copyright contact: KirraSyncAU@gmail.com.

## Unreleased
- Style B icons (midnight glass, line icons) chosen by Rasel 25 Dec 2026 and wired into the app, PWA manifest and KirraNAS bundle manifest; bundle name confirmed as KirraPlay Suite.
- Your rooms: create your own rooms in KirraCast, group speakers into them (Sonos members join the coordinator in true sync via x-rincon; other speakers get the same stream), group volume, ungroup, rename/delete rooms, and rename speakers (Sonos: set on the speaker itself). Tests 7/7.
- Split into four KirraSyncAU repos (KirraPlay, KirraMedia, KirraCast, KirraPlaySuite); suite is source of truth, tools/sync_repos.py regenerates app repos; Style B SVG icons added for text-only pushes.
- Landing sign-in: setup-wizard button for app-only users before setup; after setup only KirraNAS SSO or app-user sign-in (Rasel 26 Dec 2026).
