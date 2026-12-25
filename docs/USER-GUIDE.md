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
- Removing a folder from the library does not delete your music files. It
  only removes them from the catalogue.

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

## Play on speakers (KirraCast)

1. Open the speakers view. Speakers and TVs on your network that accept
   casting are discovered automatically and listed by room/name.
2. Choose a speaker, then play something — or start playing first and then
   choose where it should come out.
3. Volume, pause, skip and stop control the speaker from the app.
4. Some speakers accept only certain audio formats. If the optional FFmpeg
   tool is installed, the suite quietly converts a track into a format the
   speaker understands. Conversion can take a few seconds to start on
   slower machines.

### Your own rooms

In KirraCast, **Your rooms** lets you create a room of your own (for
example "Downstairs") and tick which speakers belong in it. **Group &
play** joins Sonos speakers together so they play in true sync; other
speakers receive the same stream directly. One volume slider controls
the whole room, **Ungroup** splits speakers back to standalone, and you
can rename or delete rooms any time. Each speaker card also has a
**Rename** button — for Sonos the new name is set on the speaker
itself, so no vendor app is needed for room setup.

### No speakers found? Checklist

Work through these in order — one of them is almost always the answer:

- **Same network?** The server and the speakers must be on the same home
  network. A speaker on the **guest Wi-Fi** is deliberately walled off and
  will not be found. Move it to the main Wi-Fi.
- **Network segments (VLANs)?** If your router separates devices into
  segments, discovery announcements usually do not cross between them.
  Put the server and speakers in the same segment, or ask whoever set the
  network up about allowing discovery traffic between segments.
- **Speaker awake and set up?** The speaker must be powered, finished its
  own setup in its own app, and not in a deep sleep that ignores the
  network. Play something on it once from its own app to wake it.
- **Running in Docker?** Discovery needs the container to share the
  computer's network ("host networking"). The supplied
  `docker-compose.yml` already does this. If you wrote your own Docker
  setup with ordinary port mapping, discovery will not work — switch to
  host networking, or add speakers manually by address (below).
- **Firewall?** If the server machine runs a strict firewall, allow the
  suite's port (8771) and local-network discovery traffic.
- **Give it a minute, then refresh.** Discovery announcements are periodic;
  a speaker that just joined the network can take a short while to appear.

### Add a speaker manually by address

If discovery cannot see a speaker (different segment, Docker without host
networking, unusual router), you can add it by hand: choose **Add speaker
manually** and enter the speaker's network address (its IP address, which
your router's device list will show). The suite will try to talk to it
directly. Manual add cannot fix a speaker that is unreachable or that does
not accept casting at all — it only skips the discovery step.

### "Controlled elsewhere" and taking over

Sometimes a speaker is already being controlled by someone else's phone or
app. The suite will tell you it is **controlled elsewhere** rather than
fighting silently. If it is your speaker and you want control, choose
**Take over** — playback control moves to you. Be polite in a shared house:
taking over stops whatever the other person was doing with that speaker.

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
| `KIRRAPLAY_PORT` | Port the suite listens on | `8771` |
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
