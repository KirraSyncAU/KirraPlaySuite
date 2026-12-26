# KirraPlay Suite — KirraNAS bundle integration

How KirraPlay Suite plugs into KirraNAS as one App Store bundle. This
document and `kirranas-bundle.json` are the integration contract, ready to
wire into KirraNAS. Nothing here modifies KirraNAS itself.

## Positioning

KirraPlay Suite becomes the **default media bundle** offered in the
KirraNAS App Store, taking the place of the previous default media bundle
in that slot. The previous option remains available as an alternative in
the App Store; user-facing strings simply present KirraPlay Suite as the
recommended media bundle, without naming or comparing against anything
else.

- **Never installed by default.** The bundle appears in the App Store and
  is installed only when the user chooses it. A fresh KirraNAS has no
  media bundle until the user picks one.
- **One bundle, three apps.** Installing KirraPlay Suite installs all
  three together: KirraPlay (player), KirraMedia (music library server)
  and KirraCast (discover/cast to network speakers and TVs). They are one
  service on one port, presented as three apps.
- **No subscription, no cloud.** Online metadata lookup is off by default.

## App Store entry

| Field | Value |
|---|---|
| Name | KirraPlay Suite |
| Tagline | Your music, played anywhere in the house — player, library and casting in one bundle. |
| Category | Media |
| Version | 0.7.0 |
| Port | 8772 (HTTPS 8482 via KirraNAS proxy) |
| Health endpoint | `GET /api/status` |
| Installed by default | No — user chooses it |
| Install choices | Native or Docker (user picks, plain words — see below) |

Full machine-readable entry: `kirranas-bundle.json`.

## Gatekeeper pages (one per app)

Each of the three apps gets its own Gatekeeper landing page in front of it,
following the house pattern for every integrated/App Store app:

- The app's icon and name (KirraPlay / KirraMedia / KirraCast).
- **Continue with KirraNAS SSO** — sign in once with the KirraNAS account.
- **Continue with the app's own login** — the suite's own accounts, for
  people who prefer them or when SSO is not configured.

Both paths land in the same suite, opened at the chosen app. Nobody is
forced through SSO, and nobody hits a double-login surprise: choosing SSO
at the Gatekeeper signs the user straight in.

- **Admin rights carry through.** A KirraNAS administrator signing in via
  SSO is an administrator in the suite. Ordinary users get ordinary access.
- **Home folder and pools/shares are visible as library sources.** The
  first-run wizard's browse-and-select starts from places the user already
  knows: their home folder and the NAS pools/shares they have access to,
  so adding music is clicking, not path-typing.

## Native-or-Docker choice, in plain words

At install time the user is offered both, explained without jargon:

- **Native (recommended):** "Installed directly on this machine. Best for
  finding speakers around the house."
- **Docker:** "Installed in a container. Also set up to find speakers —
  it shares this machine's network so speakers can be discovered."

Either way the result is the same three apps on port 8772, with HTTPS
on 8482 through the KirraNAS proxy (standalone installs default to 8771). Docker uses
host networking specifically so speaker discovery announcements are heard
and speakers can reach the stream address; the bundle manifest records
this so KirraNAS does not silently fall back to ordinary port mapping,
which would break discovery.

## Install / start / stop / uninstall

All lifecycle actions show **progress, status and logs**, with **retry** on
failure — the user is never left staring at a spinner wondering what is
happening.

- **Install:** fetch/copy the bundle, create the data directory, write
  configuration (including OIDC wiring below), register the service
  (native: systemd unit `kirraplaysuite.service`; Docker: the supplied
  compose definition), start it, and wait for `GET /api/status` to answer
  healthy before reporting success. Each step is named in the progress UI.
- **Start / stop / restart:** service controls in the portal, with current
  status shown (running/stopped, version, port, health).
- **Uninstall:** removes the app and its service/container. **Data is
  kept** by default (library database, playlists, settings) so reinstalling
  picks up where the user left off; deleting data is a separate, clearly
  labelled choice.
- **Repair/retry:** re-running install is idempotent — it repairs missing
  pieces and preserves data. A failed step can be retried from the same
  screen, with the log visible.

## Networking, port and health

- **Port:** 8772 on KirraNAS (one port for all three apps), HTTPS 8482.
- **Health:** `GET /api/status` — KirraNAS polls this for status icons and
  to confirm install/start success.
- **IP/host auto-repair:** if the NAS address changes, KirraNAS is expected
  to repair the bundle's advertised address the same way it does for other
  integrated apps: update the portal links, the OIDC redirect URI and
  `KIRRAPLAY_PUBLIC_URL` (the address speakers fetch streams from) to the
  new host/IP, then restart or signal the service. The suite must not be
  left pointing speakers or SSO at a dead address after a network change.

## Data directory

- Native: `/opt/kirraplaysuite-data` (app in `/opt/kirraplaysuite`),
  passed as `KIRRAPLAY_HOME`.
- Docker: `/data` volume inside the container, backed by a KirraNAS-managed
  folder on the host.
- The data directory holds the SQLite library database, settings and
  playlists. It survives updates, repair installs and uninstall (unless
  the user explicitly deletes it). Music files themselves stay wherever
  the user keeps them — home folder, pools and shares.

## Environment variables / OIDC wiring

KirraNAS sets these when installing the bundle:

| Variable | Set by KirraNAS to |
|---|---|
| `KIRRAPLAY_HOME` | The bundle data directory (above) |
| `KIRRAPLAY_PORT` | `8772` |
| `KIRRAPLAY_PUBLIC_URL` | `http://<nas-host-or-ip>:8772` — kept current by IP/host auto-repair |
| `KIRRAPLAY_OIDC_ISSUER` | `https://<nas-host-or-ip>:8768` |
| `KIRRAPLAY_OIDC_CLIENT_ID` | `kirranas-kirraplaysuite` |
| `KIRRAPLAY_OIDC_CLIENT_SECRET` | Client secret KirraNAS registers for this bundle |
| `KIRRAPLAY_OIDC_REDIRECT_URI` | `https://<nas-host-or-ip>:8482/auth/oidc/callback` — kept current by IP/host auto-repair |

| `KIRRAPLAY_OIDC_CA_FILE` | Path to the KirraNAS CA certificate, so OIDC calls trust KirraNAS HTTPS |
| `KIRRAPLAY_MODE` | `suite` for the bundle (standalone: `play`/`media`/`cast`) |

With the OIDC variables present, "Continue with KirraNAS SSO" appears
on each Gatekeeper page. The suite's own login remains available
regardless. Before setup, the landing screen also offers the setup
wizard for app-only users; after setup, only SSO or app-user sign-in.

**Update path:** updating refreshes app code only. The data directory,
OIDC client secret, mode and port config are preserved, progress/status
is shown, and success is reported only after `GET /api/status` answers
with the new version.

## Honest notes for the portal copy

- Music + video: library GUI with poster walls, in-app play, casting
  to speakers and TVs, playlists, resume, standalone app modes.
- Plays the user's own files and open streams only; no subscription-service
  unlocking, no copy-protection bypass.
- Speaker discovery needs the NAS and speakers on the same network segment
  (not guest Wi-Fi); manual add-by-address is the fallback.
- Real Sonos cast and KirraNAS SSO verified on the founder's network
  (26 Dec 2026); other speaker/TV models still being verified — portal
  copy should not promise more than that.

## Credit

Concept, idea, product vision and project management — **Rasel Mahmud**
(founder, KirraSyncAU). Developers Ashi and Arizrah, on his team.
Copyright contact: **KirraSyncAU@gmail.com**. MIT licence.


## File Browser preview embed (contract for KirraNAS portal)

For audio/video files, KirraNAS File Browser preview should embed KirraPlay:

- URL: `https://<host>:8482/?embed=1&path=<url-encoded absolute path>`
  (standalone: `http://<host>:8771/?embed=1&path=...`), in an iframe or
  floating window. The user must already be signed in (Gatekeeper SSO or
  app login); KirraPlay waits for the session, then opens the file.
- KirraPlay calls `POST /api/embed/open {path}` (authenticated), which
  validates audio/video extension + file exists and returns
  `{title, media_type, url}` where `url` is a 1-hour token stream
  (`/embed-stream/<token>`, HTTP Range supported).
- Player gives prev/next/pause/seek/speed/fullscreen; autoplay-next applies
  to the queue. Non-media files get a plain 400 — portal should only offer
  preview for audio/video extensions.
