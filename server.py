"""
mc3-browser — serves the Midnight Club 3: DUB Edition site (index.html) behind a login.

The game itself no longer runs here: Play opens the in-browser (WebAssembly) build,
which each player runs in their own tab, served by the port's own server on port 8099.
Localhost only; expose online with the Cloudflare tunnel (tunnel-config.yml).
"""
import asyncio, base64, hashlib, hmac, os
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

# --- public visitors get the coming-soon page; this computer gets the full site ---
# Requests through the Cloudflare tunnel carry Cf-Connecting-Ip and the public Host
# (play.dubedition.xyz). Set MC3_PUBLIC_FULL=1 to serve the full site publicly instead.
SOON = os.path.join(HERE, "coming_soon.html")
SKYLINE = os.path.join(HERE, "assets", "skyline.jpg")
PUBLIC_FULL = os.environ.get("MC3_PUBLIC_FULL", "") == "1"
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}

def is_local(request):
    if request.headers.get("Cf-Connecting-Ip") or request.headers.get("Cf-Ray"):
        return False
    return (request.url.host or "").strip("[]") in LOCAL_HOSTS

# --- password entry: the coming-soon page has a password box; the right password sets
# a cookie that lets that browser into the full site for 30 days. The password comes from
# MC3_ENTER_PASS or the git-ignored site-password.txt next to this file, re-read on every
# request (change it any time, no restart; changing it signs everyone out). No password = no entry.
PASS_FILE = os.path.join(HERE, "site-password.txt")
COOKIE = "mc3_enter"

def enter_pass():
    p = os.environ.get("MC3_ENTER_PASS", "")
    if p:
        return p
    try:
        with open(PASS_FILE, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""

def entry_token(pw):
    return hmac.new(pw.encode("utf-8"), b"mc3-enter-v1", hashlib.sha256).hexdigest()

def has_entry(request):
    pw = enter_pass()
    return bool(pw) and hmac.compare_digest(request.cookies.get(COOKIE, "").encode(), entry_token(pw).encode())

async def index(request):
    if PUBLIC_FULL or is_local(request) or has_entry(request):
        return web.FileResponse(INDEX, headers={"Cache-Control": "private, no-cache"})
    return web.FileResponse(SOON, headers={"Cache-Control": "private, no-cache"})

async def enter(request):
    data = await request.post()
    pw, given = enter_pass(), str(data.get("password", ""))
    if pw and hmac.compare_digest(given.encode("utf-8"), pw.encode("utf-8")):
        resp = web.Response(status=303, headers={"Location": "/", "Cache-Control": "no-store"})
        # share the cookie across dubedition.xyz, www. and play. (the parent domain)
        host = (request.url.host or "").strip("[]")
        parent = ".".join(host.split(".")[-2:]) if not is_local(request) and host.count(".") >= 1 else None
        resp.set_cookie(COOKIE, entry_token(pw), max_age=30 * 86400, path="/", domain=parent,
                        httponly=True, samesite="Lax", secure=not is_local(request))
        return resp
    await asyncio.sleep(0.8)   # slow down guessing
    return web.Response(status=303, headers={"Location": "/?wrong=1", "Cache-Control": "no-store"})

async def skyline(request):
    return web.FileResponse(SKYLINE, headers={"Cache-Control": "public, max-age=86400"})

def main():
    app = web.Application(middlewares=[auth_mw])
    app.router.add_get("/", index)
    app.router.add_get("/skyline.jpg", skyline)
    app.router.add_post("/enter", enter)
    gate = "login required" if AUTH_ON else "open (no login)"
    pub = "full site" if PUBLIC_FULL else "coming-soon page"
    print("serving on http://127.0.0.1:8088  (localhost only · %s · tunnel visitors see the %s)" % (gate, pub))
    web.run_app(app, host="127.0.0.1", port=8088, print=None)

if __name__ == "__main__":
    main()
