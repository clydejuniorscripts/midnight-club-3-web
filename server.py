"""
mc3-browser — serves the Midnight Club 3: DUB Edition site (index.html).

The game itself no longer runs here: Play opens the in-browser (WebAssembly) build,
which each player runs in their own tab, served by the port's own server on port 8099.
Localhost only; to put it online, run it behind your own reverse proxy or tunnel.

Open to everyone — no login and no password. Every visitor gets the full site; Play
still runs only on localhost / the hosted build (the Play screen handles that client-side).

Security headers are set on every response (HSTS, nosniff, Referrer-Policy, a CSP that
allows exactly what the page uses, etc.). Requests that reached us over plain HTTP through
the Cloudflare tunnel are redirected to HTTPS (belt-and-suspenders with "Always Use HTTPS").

/api/vote is the just-for-fun "should MC3 and NFSU2 team up?" poll on the About page.
"""
import hashlib, hmac, json, os, re, secrets, time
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

# ---------- the just-for-fun team-up vote (About page) ----------
# One vote per visitor, and a visitor can change it but not vote twice:
#  * the browser keeps a random voter id (localStorage); voting again with the same id only
#    changes that vote, it never adds one;
#  * per connection (IP) at most PER_IP_VOTERS different voter ids may vote, so clearing the
#    browser or opening a private window does not add votes; a shared connection (home, school)
#    still gets a few;
#  * at most RATE_MAX vote requests per connection per minute.
# The IP is never stored: only an HMAC-SHA256 of it with a random secret salt kept next to this
# file (vote-salt.txt, not in git). Votes are in votes.json, also next to this file and not in git.
VOTES = os.path.join(HERE, "votes.json")
SALT_FILE = os.path.join(HERE, "vote-salt.txt")
PER_IP_VOTERS = 3
RATE_MAX, RATE_WINDOW = 20, 60.0
MAX_VOTERS = 500000
VOTER_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
CHOICES = ("yes", "no")

def _load_salt():
    try:
        with open(SALT_FILE, encoding="utf-8") as f:
            v = f.read().strip()
            if len(v) >= 32:
                return v.encode()
    except OSError:
        pass
    v = secrets.token_hex(32)
    with open(SALT_FILE, "w", encoding="utf-8") as f:
        f.write(v)
    return v.encode()

def _load_votes():
    try:
        with open(VOTES, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}

class Poll:
    def __init__(self):
        self.salt = _load_salt()
        self.votes = _load_votes()          # voter id -> {"c": "yes"|"no", "ip": ip hash, "t": unix time}
        self.per_ip = {}                    # ip hash -> set of voter ids
        for vid, v in self.votes.items():
            self.per_ip.setdefault(v.get("ip", ""), set()).add(vid)
        self.hits = {}                      # ip hash -> recent request times (memory only)

    def ip_key(self, request):
        ip = request.headers.get("Cf-Connecting-Ip") or request.remote or ""
        return hmac.new(self.salt, ip.strip().encode(), hashlib.sha256).hexdigest()[:32]

    def totals(self, voter=None):
        yes = sum(1 for v in self.votes.values() if v.get("c") == "yes")
        no = sum(1 for v in self.votes.values() if v.get("c") == "no")
        mine = self.votes.get(voter, {}).get("c") if voter else None
        return {"yes": yes, "no": no, "total": yes + no, "mine": mine}

    def limited(self, key):
        now = time.monotonic()
        recent = [t for t in self.hits.get(key, ()) if now - t < RATE_WINDOW]
        if len(self.hits) > 50000:           # forget idle connections now and then
            self.hits = {k: v for k, v in self.hits.items() if v and now - v[-1] < RATE_WINDOW}
        if len(recent) >= RATE_MAX:
            self.hits[key] = recent
            return True
        recent.append(now)
        self.hits[key] = recent
        return False

    def save(self):
        tmp = VOTES + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.votes, f, separators=(",", ":"))
        os.replace(tmp, VOTES)

POLL = None
NO_STORE = {"Cache-Control": "no-store"}

async def vote_get(request):
    voter = request.query.get("voter", "")
    return web.json_response(POLL.totals(voter if VOTER_RE.match(voter) else None), headers=NO_STORE)

async def vote_post(request):
    if (request.content_length or 0) > 512:
        raise web.HTTPRequestEntityTooLarge(max_size=512, actual_size=request.content_length)
    origin = request.headers.get("Origin")
    if origin and origin.split("//", 1)[-1] != request.headers.get("Host", ""):
        return web.json_response({"error": "origin"}, status=403, headers=NO_STORE)
    try:
        body = json.loads(await request.text())
        voter, choice = str(body.get("voter", "")), str(body.get("choice", ""))
    except (ValueError, AttributeError):
        return web.json_response({"error": "bad request"}, status=400, headers=NO_STORE)
    if not VOTER_RE.match(voter) or choice not in CHOICES:
        return web.json_response({"error": "bad request"}, status=400, headers=NO_STORE)
    key = POLL.ip_key(request)
    if POLL.limited(key):
        return web.json_response(dict(POLL.totals(voter), error="slow down"), status=429, headers=NO_STORE)
    v = POLL.votes.get(voter)
    if v is None:
        ids = POLL.per_ip.setdefault(key, set())
        if len(ids) >= PER_IP_VOTERS or len(POLL.votes) >= MAX_VOTERS:
            return web.json_response(dict(POLL.totals(), limited=True), status=409, headers=NO_STORE)
        ids.add(voter)
        POLL.votes[voter] = {"c": choice, "ip": key, "t": int(time.time())}
    elif v["c"] != choice:
        v["c"], v["t"] = choice, int(time.time())
    POLL.save()
    return web.json_response(POLL.totals(voter), headers=NO_STORE)

def main():
    global POLL
    POLL = Poll()
    app = web.Application(middlewares=[security], client_max_size=4096)
    app.router.add_get("/", index)
    if os.path.exists(SKYLINE):
        app.router.add_get("/skyline.jpg", skyline)
    app.router.add_get("/flags/{cc:[a-z]{2}}.png", flag)
    app.router.add_get("/api/vote", vote_get)
    app.router.add_post("/api/vote", vote_post)
    print("serving on http://127.0.0.1:8088  (localhost only · open · security headers on)")
    web.run_app(app, host="127.0.0.1", port=8088, print=None)

if __name__ == "__main__":
    main()
