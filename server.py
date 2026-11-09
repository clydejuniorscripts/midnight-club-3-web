"""
mc3-browser — stream the PCSX2 game window to a browser AND take input back.

Video: Windows Graphics Capture of just the game window -> MJPEG.
Input: browser -> WebSocket -> a virtual Xbox controller (vgamepad/ViGEmBus) that
       PCSX2 reads as SDL-0, through the GTA-V mapping already configured.
Localhost only; expose online later via a Cloudflare tunnel.
"""
import asyncio, base64, io, json, os, subprocess, threading, time
from aiohttp import web

# --- login gate: read from the environment so no real secret lives in the repo ---
# Set before launch, e.g.  $env:MC3_AUTH_USER='you'; $env:MC3_AUTH_PASS='...'
AUTH_USER = os.environ.get("MC3_AUTH_USER", "play")
AUTH_PASS = os.environ.get("MC3_AUTH_PASS", "change-me-before-launch")

@web.middleware
async def auth_mw(request, handler):
    hdr = request.headers.get("Authorization", "")
    if hdr.startswith("Basic "):
        try:
            u, p = base64.b64decode(hdr[6:]).decode("utf-8", "replace").split(":", 1)
            if u == AUTH_USER and p == AUTH_PASS:
                return await handler(request)
        except Exception:
            pass
    return web.Response(status=401, headers={"WWW-Authenticate": 'Basic realm="Midnight Club 3"'},
                        text="login required")
from PIL import Image
from windows_capture import WindowsCapture
import vgamepad as vg

WINDOW_NAME = "Midnight Club 3 - DUB Edition"
MAX_W = 960; JPEG_Q = 68; FPS = 30
# crop the PCSX2 window chrome (title+menu bar on top, status bar on bottom) so
# players see ONLY the game. Fractions of frame height; DPI-independent.
CROP_TOP = 0.075; CROP_BOTTOM = 0.045
# adjustable video quality (width, jpeg quality, fps)
SET = {"w": MAX_W, "q": JPEG_Q, "fps": FPS}
QUALITY = {"low": (640, 55, 24), "med": (960, 68, 30), "high": (1280, 80, 30)}

# on-demand game launch: start PCSX2 only when someone plays, stop it when idle
GAME_DIR = r"C:\Games\Midnight Club 3 DUB Edition"
PCSX2_EXE = os.path.join(GAME_DIR, "pcsx2-qt.exe")
GAME_ISO = os.path.join(GAME_DIR, "Data.iso")
IDLE_STOP_SEC = 120
_proc = {"p": None}; _players = {"n": 0}; _idle = {"t": None}

latest = {"jpeg": None, "size": None, "title": WINDOW_NAME, "ok": False, "err": None}
_last_enc = [0.0]
PAD = vg.VX360Gamepad()
B = vg.XUSB_BUTTON
BTN = {"a":B.XUSB_GAMEPAD_A,"b":B.XUSB_GAMEPAD_B,"x":B.XUSB_GAMEPAD_X,"y":B.XUSB_GAMEPAD_Y,
       "lb":B.XUSB_GAMEPAD_LEFT_SHOULDER,"rb":B.XUSB_GAMEPAD_RIGHT_SHOULDER,
       "start":B.XUSB_GAMEPAD_START,"back":B.XUSB_GAMEPAD_BACK,
       "ls":B.XUSB_GAMEPAD_LEFT_THUMB,"rs":B.XUSB_GAMEPAD_RIGHT_THUMB,
       "up":B.XUSB_GAMEPAD_DPAD_UP,"down":B.XUSB_GAMEPAD_DPAD_DOWN,
       "left":B.XUSB_GAMEPAD_DPAD_LEFT,"right":B.XUSB_GAMEPAD_DPAD_RIGHT}

def clamp(v, lo=-1.0, hi=1.0):
    try: v = float(v)
    except Exception: return 0.0
    return max(lo, min(hi, v))

def apply_state(s):
    PAD.reset()
    PAD.left_joystick_float(clamp(s.get("lx", 0)), clamp(s.get("ly", 0)))
    PAD.right_joystick_float(clamp(s.get("rx", 0)), clamp(s.get("ry", 0)))
    PAD.left_trigger_float(clamp(s.get("lt", 0), 0, 1))
    PAD.right_trigger_float(clamp(s.get("rt", 0), 0, 1))
    for k, btn in BTN.items():
        if s.get(k): PAD.press_button(button=btn)
    PAD.update()

# ---- video capture ----
import ctypes
from ctypes import wintypes
_u32 = ctypes.windll.user32; _k32 = ctypes.windll.kernel32

def find_game_hwnd():
    """The visible top-level window whose title contains WINDOW_NAME *and* that belongs to PCSX2.
    Matching the title alone also catches other windows with the same words (e.g. a File Explorer
    folder named after the game), which would then be streamed to players instead of the game."""
    found = []
    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        if not _u32.IsWindowVisible(hwnd): return True
        n = _u32.GetWindowTextLengthW(hwnd)
        if n <= 0: return True
        title = ctypes.create_unicode_buffer(n + 1); _u32.GetWindowTextW(hwnd, title, n + 1)
        if WINDOW_NAME not in title.value: return True
        pid = wintypes.DWORD(); _u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        h = _k32.OpenProcess(0x1000, False, pid.value)          # PROCESS_QUERY_LIMITED_INFORMATION
        if h:
            try:
                size = wintypes.DWORD(1024); path = ctypes.create_unicode_buffer(1024)
                if _k32.QueryFullProcessImageNameW(h, 0, path, ctypes.byref(size)) and \
                        os.path.basename(path.value).lower().startswith("pcsx2"):
                    found.append(hwnd); return False
            finally:
                _k32.CloseHandle(h)
        return True
    _u32.EnumWindows(cb, 0)
    return found[0] if found else None

def start_capture():
    while True:
        try:
            hwnd = find_game_hwnd()
            if hwnd is None:                       # PCSX2 isn't showing the game yet: capture nothing
                latest["ok"] = False; time.sleep(2); continue
            cap = WindowsCapture(cursor_capture=False, draw_border=False, window_hwnd=hwnd)
            @cap.event
            def on_frame_arrived(frame, capture_control):
                now = time.time()
                if now - _last_enc[0] < 1.0 / SET["fps"]: return
                _last_enc[0] = now
                try:
                    arr = frame.frame_buffer
                    H = arr.shape[0]
                    t = int(H * CROP_TOP); b = int(H * CROP_BOTTOM)
                    arr = arr[t:H - b, :, :]                      # drop window chrome
                    img = Image.fromarray(arr[:, :, :3][:, :, ::-1])
                    if img.width > SET["w"]:
                        img = img.resize((SET["w"], int(img.height * SET["w"] / img.width)))
                    buf = io.BytesIO(); img.save(buf, "JPEG", quality=SET["q"])
                    latest["jpeg"] = buf.getvalue(); latest["size"] = img.size
                    latest["ok"] = True; latest["err"] = None
                except Exception as e:
                    latest["err"] = f"frame: {e}"
            @cap.event
            def on_closed():
                latest["ok"] = False
            cap.start()
        except Exception as e:
            latest["ok"] = False; latest["err"] = str(e)
        time.sleep(2)

# ---- on-demand game launch ----
def game_up():
    return latest["ok"] or (_proc["p"] is not None and _proc["p"].poll() is None)

def launch_game():
    if game_up(): return
    try:
        _proc["p"] = subprocess.Popen([PCSX2_EXE, GAME_ISO], cwd=GAME_DIR)
        print("launched game")
    except Exception as e:
        print("launch error:", e)

def stop_game():
    p = _proc["p"]
    if p is not None and p.poll() is None:
        try: p.terminate()
        except Exception: pass
    _proc["p"] = None

async def _idle_watch():
    try:
        await asyncio.sleep(IDLE_STOP_SEC)
        if _players["n"] <= 0:
            stop_game(); print("stopped game (idle)")
    except asyncio.CancelledError:
        return
    finally:
        _idle["t"] = None

def schedule_idle():
    if _idle["t"] is None:
        _idle["t"] = asyncio.create_task(_idle_watch())

def cancel_idle():
    if _idle["t"] is not None:
        _idle["t"].cancel(); _idle["t"] = None

# ---- http / ws ----
async def play(request):
    cancel_idle(); launch_game()
    return web.json_response({"launching": True, "up": game_up()})

async def frame(request):
    if not latest["jpeg"]:
        return web.Response(status=503, text="no frame yet (is the game window open?)")
    return web.Response(body=latest["jpeg"], content_type="image/jpeg",
                        headers={"Cache-Control": "no-store"})

async def stream(request):
    resp = web.StreamResponse(headers={
        "Content-Type": "multipart/x-mixed-replace; boundary=frame", "Cache-Control": "no-store"})
    await resp.prepare(request)
    try:
        while True:
            data = latest["jpeg"]
            if data:
                await resp.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                 + str(len(data)).encode() + b"\r\n\r\n" + data + b"\r\n")
            await asyncio.sleep(1 / SET["fps"])
    except (ConnectionResetError, asyncio.CancelledError, ConnectionError):
        pass
    return resp

async def ws_input(request):
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    _players["n"] += 1; cancel_idle(); launch_game()
    try:
        async for msg in ws:
            if msg.type == web.WSMsgType.TEXT:
                try: apply_state(json.loads(msg.data))
                except Exception: pass
    finally:
        PAD.reset(); PAD.update()
        _players["n"] -= 1
        if _players["n"] <= 0: schedule_idle()
    return ws

async def status(request):
    return web.json_response({"title": latest["title"], "size": latest["size"],
                              "ok": latest["ok"], "err": latest["err"],
                              "has_frame": latest["jpeg"] is not None, "quality": SET,
                              "players": _players["n"]})

async def quality(request):
    lvl = request.query.get("level", "")
    if lvl in QUALITY:
        SET["w"], SET["q"], SET["fps"] = QUALITY[lvl]
    return web.json_response(SET)

async def index(request):
    return web.FileResponse(r"C:\Games\mc3-browser\index.html")

def main():
    threading.Thread(target=start_capture, daemon=True).start()
    app = web.Application(middlewares=[auth_mw])
    app.router.add_get("/", index)
    app.router.add_get("/frame", frame)
    app.router.add_get("/stream", stream)
    app.router.add_get("/status", status)
    app.router.add_get("/quality", quality)
    app.router.add_get("/play", play)
    app.router.add_get("/input", ws_input)
    print("serving on http://127.0.0.1:8088  (localhost only)")
    web.run_app(app, host="127.0.0.1", port=8088, print=None)

if __name__ == "__main__":
    main()
