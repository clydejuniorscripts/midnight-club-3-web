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
  Anywhere else (e.g. through the tunnel) the Play screen says it's in development.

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

Controller photos: Evan-Amos, public domain (Wikimedia Commons). Keyboard photo:
"Apple Magic Keyboard – US" by Fletcher (remix by AGreuet), CC BY 4.0.

Not affiliated with Rockstar Games or Take-Two. Midnight Club is their trademark;
this is a personal fan project.
