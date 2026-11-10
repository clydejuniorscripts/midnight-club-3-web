"""
mc3-browser — serves the Midnight Club 3: DUB Edition site (index.html).

The game itself no longer runs here: Play opens the in-browser (WebAssembly) build,
which each player runs in their own tab, served by the port's own server on port 8099.
Localhost only; expose online with the Cloudflare tunnel (tunnel-config.yml).

Open to everyone — no login and no password (removed at the owner's request). Every
visitor gets the full site; Play still runs only on localhost (through the tunnel the
Play screen shows "in development", handled client-side in index.html).
"""
import os
from aiohttp import web

HERE = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(HERE, "index.html")
SKYLINE = os.path.join(HERE, "assets", "skyline.jpg")

async def index(request):
    return web.FileResponse(INDEX, headers={"Cache-Control": "no-cache"})

async def skyline(request):
    return web.FileResponse(SKYLINE, headers={"Cache-Control": "public, max-age=86400"})

def main():
    app = web.Application()
    app.router.add_get("/", index)
    if os.path.exists(SKYLINE):
        app.router.add_get("/skyline.jpg", skyline)
    print("serving on http://127.0.0.1:8088  (localhost only · open, no password)")
    web.run_app(app, host="127.0.0.1", port=8088, print=None)

if __name__ == "__main__":
    main()
