# Media-client API compatibility (KirraMedia)

KirraMedia speaks enough of the common media-client API that existing
media-client apps which use that API can sign in, browse and play a
KirraMedia library. This is a compatibility layer built from the
public client-API shapes. KirraMedia is its own project, with its own
name and branding.

Plain credit: those public client-API shapes originate from the
Jellyfin open-source project. That is an interoperability fact only —
KirraMedia does not use that project's name, branding or code.

Point a compatible client at the KirraPlay Suite address
(e.g. `http://<server-ip>:8771`) and sign in with a KirraPlay
app user (the same username/password as the web app; SSO-only users
need an app password set first).

## Supported

- `GET /System/Info/Public`, `GET /System/Info`
- `POST /Users/AuthenticateByName` (KirraPlay accounts, lockout
  applies), token auth via `Authorization: MediaBrowser …, Token="…"`,
  `X-Emby-Token`, or `api_key` query parameter
- `GET /Users/Me`, `GET /Users/{id}`
- `GET /UserViews`, `GET /Users/{id}/Views` (libraries as views,
  collection type from the library kind)
- `GET /Items`, `GET /Users/{id}/Items` — `ParentId`,
  `IncludeItemTypes` (Movie/Episode/Audio), `SearchTerm`,
  `Filters` (IsFavorite/IsUnplayed/IsResumable), `StartIndex`/`Limit`
- `GET /Items/{id}`, `GET /Users/{id}/Items/{itemId}`
- `GET /Users/{id}/Items/Resume`, `GET /Users/{id}/Items/Latest`
- `GET /Search/Hints`
- `GET /Items/{id}/Images/Primary` (folder art, else video thumbnail)
- `GET|POST /Items/{id}/PlaybackInfo`
- `GET /Videos/{id}/stream`, `GET /Audio/{id}/stream` — direct play
  with HTTP Range (seeking)
- `POST /Sessions/Playing`, `/Sessions/Playing/Progress`,
  `/Sessions/Playing/Stopped` — resume position, play count,
  watched at ≥90% (shared with the web app)
- `POST|DELETE /Users/{id}/FavoriteItems/{itemId}`,
  `POST|DELETE /Users/{id}/PlayedItems/{itemId}`

## Honest limits

- **Not tested against real client apps yet** — verified with mocked
  client requests matching the documented call shapes. Some clients
  (especially TV apps) call extra endpoints during startup; anything
  unsupported returns a plain 404 and may make that client refuse or
  degrade. Report which client + version and it can be extended.
- **Direct play only**: no server transcoding profiles/HLS in this
  layer yet. Files the client cannot decode will fail in that client
  (the web app still converts on demand).
- No Live TV, DVR, plugins, SyncPlay, remote control, lyrics,
  subtitles endpoints, trickplay, or admin/dashboard APIs.
- Series/season/album/artist are fields on items, not separate
  browsable folders yet; episodes and tracks appear flat in a library.
- Metadata is KirraMedia's offline metadata (tags/filenames/folder
  art); no online lookup, by design.
- Item IDs are stable per server; moving to a new server/data folder
  changes them, so client-side caches may need a refresh.

Credit: concept, idea and project management — Rasel Mahmud
(founder, KirraSyncAU); Ashi and Arizrah, developers on his team.
Copyright contact: KirraSyncAU@gmail.com.
