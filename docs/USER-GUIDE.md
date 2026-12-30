# KirraPlay Suite — user guide

Plain words, no jargon where we can help it. This guide covers the three
apps in the bundle:

- **KirraPlay** — the player (play in the app, queues, playlists, resume).
- **KirraMedia** — your music library (folders, scanning, search).
- **KirraCast** — play on network speakers and TVs around the house.

No subscription, no cloud account. Your music stays on your own machine and
your own network. Online metadata lookup is off by default.

## First run

1. Open the suite in your browser: `http://<your-server-ip>:8771/`
   (the installer prints the exact address; if you started it by hand on
   the same computer, `http://127.0.0.1:8771/` works too).
2. **Create your account.** This is the suite's own login — pick a username
   and a good password. If your KirraNAS administrator has set up KirraNAS
   single sign-on (SSO), you may instead see a "Continue with KirraNAS SSO"
   option; either login is fine.
3. **Add your music.** The wizard lets you **browse and select** folders by
   clicking through them — you do not need to type paths. Tick the folders
   that hold your music and confirm.
4. **Let the first scan finish.** A progress indicator shows what is
   happening. A small collection takes moments; a very large one on an
   older machine can take a while. You can start browsing what has been
   found so far.
5. Press play — in the app, or choose a speaker (see "Play on speakers").

## Adding music folders

- Go to the library settings and choose **Add folder**. Browse to the
  folder, select it, and confirm. Add as many folders as you like — for
  example one for albums, one for recordings.
- **Network shares:** if your music lives on another machine or a NAS,
  mount that share on this computer first (so it appears as an ordinary
  folder), then browse-and-select it like any other folder. Mounted shares
  work today.
- **Signing in to shares from inside the app** (typing a share username and
  password into KirraPlay Suite, stored in a credential vault) is designed
  and documented, but **not yet built**. We say that plainly rather than
  pretend: for now, mounted paths are the way.
- Each library card has **Edit** and **Remove** (admin only). Edit
  renames the library, changes what it mostly holds (mixed / music /
  movies / shows), or points it at a different folder chosen with the
  browse-and-select picker, then rescans; tracks found at the same place
  in the new folder keep their favourites and resume points.
- Removing a library does not delete your files. It only removes the
  library entry and its indexed tracks, favourites and resume points
  from the catalogue.

## Scanning

- A scan reads each file's tags (artist, album, title, track number and so
  on) and builds the searchable library. Your files themselves are never
  changed.
- After adding new music to a folder, run **Rescan** for that folder (or
  the whole library). New and changed files are picked up; removed files
  drop out of the catalogue.
- If some tracks show as "Unknown artist", their files probably have no
  tags. Installing the optional `mutagen` package helps the suite read more
  tag formats, but it cannot invent tags that are not there.

## Searching and browsing

- Use the search box to find artists, albums and tracks by name. Search
  looks only in your own library, on your own machine.
- Browse by artist, album or folder, whichever suits how you think about
  your collection.

## Playlists

- Create a playlist, give it a name, and add tracks, albums or artists.
- Reorder tracks by dragging, remove tracks you no longer want, and rename
  or delete playlists at any time. Deleting a playlist never deletes music.
- **Import/export:** playlists can be exported as standard `.m3u` files and
  `.m3u` files from elsewhere can be imported, so your lists are never
  locked in.

## Playing in the app

- Press play on any track, album, artist or playlist. The **queue** shows
  what is coming next; add tracks to it, reorder it, or clear it.
- Shuffle and repeat are on the player bar.
- **Resume:** close the app mid-album and come back later — playback picks
  up where you left off, including your place in the track where the
  browser allows it.

## YouTube — watch & download

In **KirraPlay → YouTube**, paste a video or playlist link and tap
**Fetch details** (title, thumbnail, duration, and playlist entries).

- **Watch here** streams it in the KirraPlay player via your server
  (up to 1080p), so videos with embedding switched off still play.
  Combined audio+video streams seek normally; separate streams are
  combined live and seeking restarts at that point. The embedded
  player is only a fallback if streaming is unavailable. Expired
  stream links refresh automatically once, keeping your place.
- **Download** saves it into a library folder you choose (browse and
  select with **Add folder…**, or use the Downloads folder). Choose
  quality: best, 2160p/1440p/1080p/720p/480p/360p, or audio-only
  MP3/M4A/Opus. The estimated size is shown before you download
  (~MB/GB, or "unknown size" when YouTube does not report it), along
  with the free space in the chosen folder and a warning if the
  estimate will not fit. An optional file-name pattern
  (e.g. `%(title)s [%(id)s].%(ext)s`) names the saved file.
- Playlists download all at once or one video at a time. The queue
  shows progress %, speed and ETA; any download can be cancelled.
  Finished downloads are scanned into KirraMedia automatically, and
  history stays until you clear it.
- If a download fails, the job shows the exact yt-dlp error in its
  log. Current YouTube also needs a JavaScript runtime (**deno** or
  **node**) on the server for its challenge checks; without one,
  formats can come back missing even for ordinary videos.
- Downloads need the **yt-dlp** tool on the server. If it is missing,
  an admin sees an **Install downloader** button that installs it into
  the KirraPlay data folder with progress — never silently. You can
  also install it yourself (`pip install --user yt-dlp`) and restart.
- Only download content you have the right to keep (your own uploads,
  Creative Commons, or where the owner allows it). Private,
  age-restricted, region-blocked or DRM-protected videos cannot be
  fetched, and KirraPlay never bypasses those protections.

## Play on speakers & TVs (KirraCast)

1. Open **KirraCast** and tap **Scan for speakers & TVs** (or **Scan for speakers** / **Scan for TVs** on their own). Tap **⋮** on a device to add it to a room or create a room with it. Devices on your
   network that accept casting are listed as 🔊 Speaker or 📺 TV — the
   suite asks each device what it can play, so a TV is recognised by the
   video formats it advertises.
2. Use **Play on…** on any track, movie, episode, detail page, playlist
   or the current queue, then choose a room, speaker or TV. Music plays
   anywhere; **video plays on a TV** — speakers are audio-only and are
   greyed out for video rather than failing silently.
3. Each device card shows artwork, title, artist/album, progress and
   queue position, with pause, previous/next, seek, volume and mute.
4. Some devices accept only certain formats. If FFmpeg is installed, the
   suite quietly converts into a format the device understands.
   Conversion can take a few seconds to start on slower machines.
5. **Rename** remembers your name even after rediscovery (for Sonos it is
   also set on the speaker itself). **Forget** removes a device you no
   longer use. Remembered devices **reconnect automatically** when they
   come back online.

Honest limits: KirraCast uses the standard local-network media-renderer
protocol. It does not claim the proprietary phone-to-TV casting
protocols — those are research-gated for a later phase.

### Your own rooms & presets

In KirraCast, **Your rooms** lets you create a room of your own (for
example "Downstairs") and tick which speakers/TVs belong in it. **Group &
play** joins Sonos speakers together so they play in true sync; other
devices receive the same stream directly. Save a room as a **★ preset**
and **Apply preset** regroups it any time without changing what is
playing. Each room shows its sync state (playing together / grouped /
not grouped / offline), its coordinator, and its queue, with group
previous/next/pause/stop and one volume slider for the whole room.
**Ungroup** splits speakers back to standalone.

### Network check & no devices found

The **Network check** card at the top of KirraCast shows what is
answering now, which remembered devices are offline, and whether the
server can hear the local network. If nothing appears:

- **Same network?** The server and devices must be on the same home
  network. Guest Wi-Fi is deliberately walled off.
- **Network segments (VLANs) / other subnets?** Discovery announcements
  usually do not cross between segments. Enter those subnets under
  KirraCast **Scan extra subnets (optional)** (for example `192.168.22.0/24`), Save, then Scan
  checks every address there directly — blank means the default scan.
  Adding by address (below) can also work across segments.
- **TV awake?** Many TVs only announce themselves while on, and some
  need network media sharing / DLNA enabled in network settings.
- **Running in Docker?** Discovery needs host networking; the supplied
  `docker-compose.yml` already does this.
- **AP/client isolation** on the router stops devices seeing each other.

### Add a device manually by address

If discovery cannot see a speaker or TV, enter its IP address (your
router's device list shows it) under **Add a speaker or TV by address**.
Manual add skips discovery only — it cannot fix a device that is
unreachable or does not accept casting.

### "Controlled elsewhere" and taking over

If someone else's app is controlling a device, KirraCast says
**controlled elsewhere** rather than fighting silently. **Take over**
moves control to you — be polite in a shared house.

## Keyboard shortcuts

When the player is open and you are not typing in a box:

| Key | Action |
|---|---|
| Space | Play / pause |
| → / ← | Next / previous track |
| ↑ / ↓ | Volume up / down |
| M | Mute / unmute |
| S | Shuffle on/off |
| R | Repeat mode |
| / | Jump to search |
| Esc | Close the open panel |

## Settings and environment variables

Most settings live in the app's settings screens. A few are set by whoever
installed the suite, through environment variables:

| Variable | What it does | Default |
|---|---|---|
| `KIRRAPLAY_HOME` | Folder where data (database, settings) is stored | Alongside the app; `/opt/kirraplaysuite-data` in native installs, `/data` in Docker |
| `KIRRAPLAY_PORT` | Port the suite listens on | `8771` (8772 on KirraNAS) |
| `KIRRAPLAY_MODE` | `suite` (all three apps) or standalone `play`/`media`/`cast` | `suite` |
| `KIRRAPLAY_OIDC_CA_FILE` | KirraNAS CA certificate path, so SSO trusts KirraNAS HTTPS | Not set |
| `KIRRAPLAY_YTDLP` | Path to the yt-dlp tool for YouTube downloads | Data-folder install, then `yt-dlp` on PATH |
| `KIRRAPLAY_PUBLIC_URL` | The address speakers should use to fetch music streams, e.g. `http://192.168.1.20:8771`. Set this if speakers cannot reach the server at the address your browser uses | Worked out automatically |
| `KIRRAPLAY_OIDC_ISSUER` | KirraNAS SSO issuer address (enables "Continue with KirraNAS SSO") | Not set — own login only |
| `KIRRAPLAY_OIDC_CLIENT_ID` | SSO client ID issued by KirraNAS | Not set |
| `KIRRAPLAY_OIDC_CLIENT_SECRET` | SSO client secret issued by KirraNAS | Not set |
| `KIRRAPLAY_OIDC_REDIRECT_URI` | Address KirraNAS sends you back to after sign-in, e.g. `http://<server>:8771/auth/oidc/callback` | Not set |

All four OIDC variables must be set together for SSO to appear. Your own
suite login keeps working either way, so you are never locked out.

## SMB/NFS network shares — where things stand

- **Today:** mount the share on the server machine (SMB or NFS) so it looks
  like a local folder, then browse-and-select it. This works and is the
  recommended path.
- **Designed, not yet built:** signing in to a share from inside the app,
  with credentials kept in a protected vault. It is on the roadmap and
  documented in the design notes, but it is **not in Phase 1**. Anyone
  telling you otherwise is ahead of the code.

## Troubleshooting

- **The page will not open.** Is the service running? Native install:
  `systemctl status kirraplaysuite`. Docker: `docker compose ps`. Running
  by hand: check the terminal you started it in. Then confirm the address
  and port (8771) and that you are on the same network.
- **Library is empty after scanning.** Check the folder you selected
  actually contains music files, and that the suite's user can read them
  (file permissions). For mounted shares, confirm the share is still
  mounted.
- **A track plays in the app but not on a speaker.** The speaker probably
  cannot handle that format and FFmpeg conversion is not installed, or the
  speaker cannot reach the server to fetch the stream. Install FFmpeg, and
  if needed set `KIRRAPLAY_PUBLIC_URL` to an address the speaker can reach.
- **Playback stops when the browser closes (in-app play).** In-app play
  comes from your browser tab. Casting to a speaker keeps going without
  the tab, because the speaker fetches the music itself.
- **Everything is slow on an old machine.** Scanning and converting are the
  heavy jobs. Let the first scan finish, avoid converting many tracks at
  once, and remember 32-bit hardware works but takes its time.
- **Health check.** `GET /api/status` on port 8771 reports whether the
  suite is up — handy for whoever looks after the server.

## Honest limits, repeated briefly

Your files and open streams only — no unlocking subscription-service
content, no bypassing copy protection. Discovery needs the same network.
Speaker format support varies by model. Phase 1 is music-first and still
being verified on real speakers and networks.

## Credit

Concept, idea, product vision and project management — **Rasel Mahmud**
(founder, KirraSyncAU). Developers Ashi and Arizrah, on his team.
Copyright contact: **KirraSyncAU@gmail.com**. MIT licence — see
[../LICENSE](../LICENSE).

## Watching video

Add a folder that contains videos the same way as music — one scan finds
both. In KirraMedia, **Movies & shows** groups episodes by show and season
from your folder and file names (for example `Test Show S01E02`), and lists
movies with their year. Use the **All / Music / Video** buttons to filter
the library, and search works across titles and show names.

Tap **Play** and the video plays in KirraPlay: seek bar, speed choice,
full screen, next/previous, and resume where you stopped. Subtitle files
sitting beside the video with the same name (`.srt` or `.vtt`, optionally
with a language like `.en.srt`) appear in the player's subtitle menu.

Some formats (for example many `.mkv` files) cannot play directly in a
browser. KirraPlay Suite converts those on the server first and shows the
conversion progress; the converted copy is kept, so the next play starts
straight away. Conversion needs FFmpeg on the server.

Speakers play **audio only**: "Play on…" is for music. Video stays on the
screen you are watching, and the app says so instead of pretending.


**Speakers on another subnet?** In KirraCast, **Scan extra subnets (optional)**: leave blank for this network only. Example for second network: `192.168.22.0/24` — tap **Save**, then **Scan now**, and every address there is checked every address in them directly (progress and cancel shown), merged with the default results. Private home-network ranges only, up to 4,096 addresses; the server must be able to route to those subnets.

## Help → About

Open **Help** in the app and scroll to **⭐ About** — there is no
separate About tab. It shows the version and build (0.7.7, build
0.7.7+20261230), links to the GitHub repository and the KirraSyncAU
organisation, releases/updates, the changelog and issue reporting, the
credit (concept, idea, product vision and project management — Rasel
Mahmud, founder; developers Ashi and Arizrah), the MIT licence and the
contact KirraSyncAU@gmail.com. **📋 Copy system info** copies
app/version/build/browser details only — no passwords, tokens or
secrets — ready to paste into an issue report. The small version number
in the header and footer opens Help → About too. In a standalone
KirraPlay, KirraMedia or KirraCast install, About names that app and
its own repository.
