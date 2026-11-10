# Midnight Club 3: DUB Edition — Web

The website for playing **Midnight Club 3: DUB Edition** in a browser. The game itself
is the Xbox version recompiled to WebAssembly (see `PORT_PLAN.md`): each player runs
their own copy in their own browser tab. This repo is the site around it — the game
menu, controls help, settings, support and credits — in a single `index.html`.

> **No game files are included.** You bring your own legally-owned copy. Nothing in
> this repo contains the game, its data, or anything derived from it.

## How it works

- **Front-end** — a single `index.html` (2000s Midnight Club look), gated by login.
- **Play** — opens the browser build's own page (`web/serve.py` from the port, on
  port 8099) in a new tab. It needs its own top-level tab: cross-origin isolation for
  its threads, and a 4 GB memory reservation.
- **Settings › Game** — passed to the game as `?NAME=value` on its URL (resolution,
  4:3/16:9, FXAA and sharpening, sound and volumes, skip intros, custom keys).
- **Local only for now** — Play works only when the site is opened on this computer.
- **Coming-soon page** — visitors through the Cloudflare tunnel (play.dubedition.xyz)
  get `coming_soon.html` instead of the site; this computer (127.0.0.1) gets the full
  site. Set `MC3_PUBLIC_FULL=1` before starting `server.py` to serve the full site publicly.
- **Password entry** — the coming-soon page has a password box. The right password sets
  a 30-day cookie (shared across dubedition.xyz, www. and play.) that opens the full
  site. The password is the one line in `site-password.txt` (git-ignored; or set
  `MC3_ENTER_PASS`). It's re-read on every request: edit the file to change it, and
  everyone who entered the old one is signed out. Delete the file to turn entry off.
- **Stays online** — `keep-site-up.ps1` restarts `server.py` and the tunnel whenever
  either stops (checked every 30 s; log in `site-watchdog.log`). "MC3 site.vbs" in the
  Windows Startup folder starts it hidden at logon; delete that file to stop autostart.

## Run it

```
python -m venv venv
venv\Scripts\activate
pip install aiohttp
python server.py
```

Then open http://127.0.0.1:8088. Start the game's server (see the port's `STATUS.md`)
before pressing Play. Expose the site publicly (optional) with a Cloudflare tunnel —
see `tunnel-config.yml`.

## Before you go public

- **Set a login**: `MC3_AUTH_USER` / `MC3_AUTH_PASS` in the environment before
  starting `server.py` — the built-in values are placeholders.
- Keep the game out of the repo (the `.gitignore` already blocks `*.iso` / game data).

## Credits

Built by **clydejuniorscripts** — [GitHub](https://github.com/clydejuniorscripts) ·
[X](https://x.com/clydejuniordev) · [itch.io](https://clydejuniorscripts.itch.io)

Controller photos: Evan-Amos, public domain (Wikimedia Commons). Keyboard: original
SVG illustration (this project).

Not affiliated with Rockstar Games or Take-Two. Midnight Club is their trademark;
this is a personal fan project.
