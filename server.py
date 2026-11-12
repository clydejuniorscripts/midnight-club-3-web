"""
mc3-browser — serves the Midnight Club 3: DUB Edition site (index.html).

The game itself no longer runs here: Play opens the in-browser (WebAssembly) build,
which each player runs in their own tab, served by the port's own server on port 8099.
Localhost only; expose online with the Cloudflare tunnel (tunnel-config.yml).

Open to everyone — no login and no password. Every visitor gets the full site; Play
still runs only on localhost / the hosted build (the Play screen handles that client-side).

Security headers are set on every response (HSTS, nosniff, Referrer-Policy, a CSP that
allows exactly what the page uses, etc.). Requests that reached us over plain HTTP through
the Cloudflare tunnel are redirected to HTTPS (belt-and-suspenders with "Always Use HTTPS").
"""
import os
from aiohttp import web

HERE = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(HERE, "index.html")
SKYLINE = os.path.join(HERE, "assets", "skyline.jpg")

# Content-Security-Policy — self, plus the exact external origins the page uses:
#   scripts: inline + qrcodejs on cdnjs · styles: inline + Google Fonts CSS · fonts: gstatic
#   images: self + data: (favicon/QR) + the language-menu flags on cdnjs · connect: the relay (prod wss + local dev :8090)
#   and the game host (its /cars list for the Vehicle picker)
# No upgrade-insecure-requests, so the localhost dev relay (http/ws :8090) keeps working.
CSP = (
    "default-src 'self'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'; "
    "object-src 'none'; "
    # the game, started behind the page once the player has a username (index.html preloadGame)
    "frame-src https://game.dubedition.xyz http://localhost:8099 http://127.0.0.1:8099; "
    "img-src 'self' data: https://cdnjs.cloudflare.com; "
    "font-src 'self' https://fonts.gstatic.com; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "script-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com https://static.cloudflareinsights.com; "
    "connect-src 'self' https://cloudflareinsights.com https://relay.dubedition.xyz wss://relay.dubedition.xyz "
    "https://game.dubedition.xyz http://localhost:8099 http://127.0.0.1:8099 "   # the game host's car list (/cars)
    "http://localhost:8090 ws://localhost:8090 http://127.0.0.1:8090 ws://127.0.0.1:8090"
)
SECURITY_HEADERS = {
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
    # the game frame needs the microphone (voice chat), gamepads and full screen; nothing else does
    "Permissions-Policy": 'camera=(), geolocation=(), browsing-topics=(), '
                          'microphone=(self "https://game.dubedition.xyz" "http://localhost:8099"), '
                          'gamepad=(self "https://game.dubedition.xyz" "http://localhost:8099"), '
                          'fullscreen=(self "https://game.dubedition.xyz" "http://localhost:8099")',
    # Cross-origin isolated (credentialless: the fonts/CDN keep working) so the game -- which needs
    # SharedArrayBuffer -- can run in a frame of this page and start before Play Online is pressed.
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Embedder-Policy": "credentialless",
    "Content-Security-Policy": CSP,
}

@web.middleware
async def security(request, handler):
    # If a visitor reached the tunnel over plain HTTP, send them to HTTPS.
    if request.headers.get("X-Forwarded-Proto", "").lower() == "http":
        host = request.headers.get("Host", "dubedition.xyz")
        raise web.HTTPMovedPermanently("https://" + host + request.rel_url.human_repr())
    resp = await handler(request)
    for k, v in SECURITY_HEADERS.items():
        resp.headers.setdefault(k, v)
    return resp

async def index(request):
    return web.FileResponse(INDEX, headers={"Cache-Control": "no-cache"})

async def skyline(request):
    return web.FileResponse(SKYLINE, headers={"Cache-Control": "public, max-age=86400"})

# Country flags for the Play Online driver card: the same 40 px flagpedia.net PNGs the game
# shows over players' cars (mc3-web-port web/flags), served from here because the game host
# marks its copies Cross-Origin-Resource-Policy: same-origin (its page is cross-origin isolated).
FLAGS = os.path.join(HERE, "assets", "flags")

async def flag(request):
    p = os.path.join(FLAGS, request.match_info["cc"] + ".png")
    if not os.path.isfile(p):
        raise web.HTTPNotFound()
    return web.FileResponse(p, headers={"Cache-Control": "public, max-age=604800"})

def main():
    app = web.Application(middlewares=[security])
    app.router.add_get("/", index)
    if os.path.exists(SKYLINE):
        app.router.add_get("/skyline.jpg", skyline)
    app.router.add_get("/flags/{cc:[a-z]{2}}.png", flag)
    print("serving on http://127.0.0.1:8088  (localhost only · open · security headers on)")
    web.run_app(app, host="127.0.0.1", port=8088, print=None)

if __name__ == "__main__":
    main()
