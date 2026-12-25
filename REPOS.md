# KirraPlay Suite repos

Four KirraSyncAU repos, one product:

- **KirraPlaySuite** (this repo) — source of truth and the bundle that
  installs all three apps together (installer, Docker, KirraNAS
  bundle manifest).
- **KirraPlay** — the player client (PWA).
- **KirraMedia** — the library server core.
- **KirraCast** — discovery/casting design, rooms/grouping, mock
  renderer.

Edit the suite, then run `python3 tools/sync_repos.py` to regenerate
the three app repos beside this one, and commit/push each. PNG icons
stay local (snapshot pushes are text-only); every repo carries its
Style B SVG icon.

Credit: concept, idea, product vision and project management —
Rasel Mahmud (founder, KirraSyncAU); developers Ashi and Arizrah.
Copyright contact: KirraSyncAU@gmail.com

Version 0.5.0 (Phase 2 step 4): suite bundle polish — standalone
modes (`KIRRAPLAY_MODE=play|media|cast|suite`), update path preserving
data+config, KirraNAS ports 8772/8482, OIDC CA wiring.
