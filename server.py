"""
mc3-browser — serves the Midnight Club 3: DUB Edition site (index.html) behind a login.

The game itself no longer runs here: Play opens the in-browser (WebAssembly) build,
which each player runs in their own tab, served by the port's own server on port 8099.
Localhost only; expose online with the Cloudflare tunnel (tunnel-config.yml).
"""
import base64, os
from aiohttp import web

HERE = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(HERE, "index.html")

# --- login gate: OFF unless a real password is set in the environment ---
# Set before a public launch, e.g.  $env:MC3_AUTH_USER='you'; $env:MC3_AUTH_PASS='...'
# With no MC3_AUTH_PASS (or the placeholder) the site is open — fine for localhost.
AUTH_USER = os.environ.get("MC3_AUTH_USER", "play")
AUTH_PASS = os.environ.get("MC3_AUTH_PASS", "")
AUTH_ON = bool(AUTH_PASS) and AUTH_PASS != "change-me-before-launch"

@web.middleware
async def auth_mw(request, handler):
    if not AUTH_ON:
        return await handler(request)
    hdr = request.headers.get("Authorization", "")
    ok = False
    if hdr.startswith("Basic "):
        try:
            u, p = base64.b64decode(hdr[6:]).decode("utf-8", "replace").split(":", 1)
            ok = u == AUTH_USER and p == AUTH_PASS
        except Exception:
            pass
    if ok:
        return await handler(request)
    return web.Response(status=401, headers={"WWW-Authenticate": 'Basic realm="Midnight Club 3"'},
                        text="login required")

async def index(request):
    return web.FileResponse(INDEX, headers={"Cache-Control": "no-cache"})

def main():
    app = web.Application(middlewares=[auth_mw])
    app.router.add_get("/", index)
    gate = "login required" if AUTH_ON else "open (no login)"
    print("serving on http://127.0.0.1:8088  (localhost only · %s)" % gate)
    web.run_app(app, host="127.0.0.1", port=8088, print=None)

if __name__ == "__main__":
    main()
