# Midnight Club 3: DUB Edition — Web

A browser front-end for playing **Midnight Club 3: DUB Edition** online. The game
runs in an emulator on a host PC; this server captures the game window and streams
it to any browser, and sends controller/keyboard input back to a virtual gamepad.
Launch is on-demand — the emulator only starts when someone hits **Play**.

> **No game files are included.** You bring your own legally-owned copy. Nothing in
> this repo contains the game, its data, or anything derived from it.

## How it works

- **Video** — Windows Graphics Capture of just the game window → MJPEG at `/stream`.
- **Input** — browser → WebSocket (`/input`) → a virtual Xbox pad the emulator reads.
- **On-demand** — `/play` launches the emulator; it idles out when nobody's playing.
- **Front-end** — a single `index.html` (2000s Midnight Club look), gated by login.

## Run it

```
python -m venv venv
venv\Scripts\activate
pip install aiohttp pillow windows-capture vgamepad
python server.py
```

Then open http://127.0.0.1:8088. Expose it publicly (optional) with a Cloudflare
tunnel — see `tunnel-config.yml`.

## Before you go public

- **Change the login** in `server.py` (`AUTH_USER` / `AUTH_PASS`) — the committed
  values are placeholders.
- Keep the game out of the repo (the `.gitignore` already blocks `*.iso` / game data).

## Credits

Built by **clydejuniorscripts** — [GitHub](https://github.com/clydejuniorscripts) ·
[X](https://x.com/clydejuniordev) · [itch.io](https://clydejuniorscripts.itch.io)

Not affiliated with Rockstar Games or Take-Two. Midnight Club is their trademark;
this is a personal fan project.
