# Midnight Club 3: DUB Edition in the browser — feasibility study and plan

*Written 2026-11-09. Research and planning only. Nothing in the streaming site (`index.html`, `server.py`) was changed.*

## Recommendation

**This is feasible, and much less work than it was a month ago. Target the original Xbox release.** Don't write a recompiler from scratch. Build on two existing open-source projects:

- **[laureladastra/mcdub3-nx](https://github.com/laureladastra/mcdub3-nx)** (MIT, first published 2026-10-21) already recompiles the Xbox executables of both *DUB Edition* and *Remix* to C. It lifts 21,585 functions using **[sp00nznet/xboxrecomp](https://github.com/sp00nznet/xboxrecomp)** (MIT). The result runs natively on Linux, macOS, Switch and Android, and plays through to 100% career.
- Nobody has compiled it to WebAssembly yet. That gap is the project: give it a browser host.
  - **Compiler:** Emscripten.
  - **Graphics:** WebGL2, reached through its existing OpenGL ES 3.x renderer path. WebGPU comes later.
  - **Audio:** an AudioWorklet.
  - **Disc files:** read from a disc the player supplies, cached in OPFS (the browser's private file storage).
  - **Threads:** the game runs in a Web Worker on SharedArrayBuffer threads.

**Legal model:** players bring their own copy; the site never hosts Rockstar's data or a BIOS. Shipping a prebuilt `game.wasm` (it contains machine-translated Rockstar code) is a separate go/no-go gate, decided with legal advice before any public launch. Take-Two took down a bring-your-own-files browser port of GTA Vice City in December 2025, so no model here is takedown-proof. See section 5.

**First concrete step:** get the `xboxrecomp` runtime from `mcdub3-nx` building under Emscripten with **no game code at all**. The target is a page on `localhost` (served with COOP/COEP headers) that opens a WebGL2 canvas, starts a pthread and reads a gamepad. This needs no disc, so it can start today. In parallel, run the Xbox image you supplied through mcdub3-nx natively (Phase 0, section 8).

> **Update (same day):** You supplied `Downloads\Midnight Club 3 - DUB Edition (USA) DISC PERSONAL.iso`. It's a full original-Xbox disc image in Redump layout: 7.83 GB, video partition plus an XDVDFS game partition at `0x18300000`. Its `default.xbe` certificate:
> - **"Midnight Club 3: DUB edition", title ID TT-121 (`0x54540079`), region NTSC-U, version 1.** This is the exact edition mcdub3-nx lists as `usa` in `config/dub/xbe_editions.h`.
> - `default.xbe` SHA-1: `9a2452d8…6811e`.
> - 718 files, 3.4 GB: `assets_x.dat*`, `banks.dat`, `audio/`, `video/`, etc.
>
> That removes the long pole in Phase 0. I can't verify the image came from a disc you own. The name says personal; keep the physical disc, because the bring-your-own model depends on it.

> **Built (same night).** The estimates in this document are superseded by what actually runs. These run in Chrome from your disc, as WebAssembly, with no emulator:
> - **Intro movies:** Rockstar logo, Rockstar San Diego logo, then the MC3 intro (skippable with Start).
> - **Front end:** the "Press Start" title screen, profile creation (saved to the browser's own storage, OPFS), the main menu (Career / Arcade / Networking / Race Editor / Options), and the System Link lobby.
> - **Racing:** Career mode, through buying the first car, to the first San Diego race, driven with the keyboard at the game's full 30 fps for most of the race, dipping to about 27 in the heaviest moments, on a laptop's Intel graphics. Stable for more than 3 minutes.
> - **Sound:** works (AudioWorklet, 48 kHz).
> - **Keyboard:** uses the streaming site's PC layout (W/S/A/D, Space, P…).
> - **Your own disc:** the page asks for the disc image (.iso), copies it once into the browser's private storage (about 70 s for 3.6 GB), accepts only MC3: DUB Edition (USA), and the game then runs from that copy. Nothing is uploaded, and the server holds no game data. Tested end to end with the USA image: title, menus, save and a race, with no disc bytes over HTTP. Shipping the built `game.wasm` publicly is still the separate legal gate (section 5).
> - **Play together (in progress):** the multiplayer transport is built and tested — a room-based relay (section 4) plus a bridge that carries network data between browsers, verified end to end with two tabs and the game's own memory. The remaining piece is the game-side netcode (getting MC3's packets onto that transport); the simplest first step is a "ghost" mode showing other players' cars. On localhost the relay stays local; hosting it for remote players is fine (it holds no game data), while publishing the game itself is still the separate legal gate (section 5).
> - **Not yet:** a steady 30 fps in the busiest scenes, Arcade, real online races.
>
> Code and run steps: `C:\Games\mc3-web-port\STATUS.md`.

---

## ★ The decisive question: can we reuse existing tooling, or must a browser runtime be built?

**Short answer:**
- **No browser target exists for Xbox recomps**, so there's no ready-made fork to adopt. A browser host has to be written.
- **It's a host layer, not a new runtime.** Roughly 80–90% of what runs is reused unchanged: the lifter, the lifted MC3 code, the Xbox kernel, the NV2A pushbuffer executor, the GL renderer, input and the Bink decoder. th0mk's `nfsu2-web` is an MIT-licensed example of exactly that kind of host layer.
- **Estimate for a skilled developer using Claude Code (as both precedents did):**
  - About **1–3 weeks to the first menu** in the browser.
  - About **3–6 weeks to a playable single-player race**.
  - About **2–3 months to a public beta with online free roam**.

Evidence gathered 2026-11-09 with `gh`:

1. **No WebAssembly target or branch anywhere in the Xbox recomp ecosystem:**
   - **`sp00nznet/xboxrecomp`:** 50+ branches, all native (`feat/*`, `fix/*`, `perf/*`, `work/v0.x`), and 40 forks with non-main defaults such as `perf`, `ports`, `gpu-backend`, `amped2-fixes` and `black`. No issues mention wasm, emscripten, browser or webgl.
   - **`laureladastra/mcdub3-nx`:** only a `main` branch, 3 forks (one Switch 60 fps branch), no web issues.
   - **`TGP482/XboxXBERecomp`:** `main` only, about 33 forks (one D3D9, one Amped2), no web issues.
   - **GitHub repo searches return nothing** for "xbox recomp wasm", "xboxrecomp web", "xbox recomp browser", "xbe webassembly", "recomp emscripten" or "midnight club web".
   - **Not checked:** Discord servers. Recompendium lists MC3 only as the mcdub3-nx native port and SickSartori's D3D11 port.
2. **The precedent: [th0mk/nfsu2-web](https://github.com/th0mk/nfsu2-web)** (MIT, 1.2k stars) is what nfsu2.xyz runs.
   - **It is a fork of a native recomp plus a browser host.** It forked [TalhaMudo/NFSU2Recomp](https://github.com/TalhaMudo/NFSU2Recomp) (PC `SPEED2.EXE` → C → ARM64/Metal) at its MIT snapshot of 16 Oct 2026. It added `runtime/web/` (40 files: `main_web.c`, `gpu_web.c`, `audio_web.c`, `input_web.c`, `net_lan.c`, `roam_web.c`, `sbrk.c`, `stackprobe.c`, `ticketlock.h`, …), `web/src/` (the page, workers and the WebGPU D3D9 renderer) and `web/server-rs/` (Rust server: page, module, the player's game folder, multiplayer).
   - **It builds with wasi-sdk, not Emscripten.** The player supplies `SPEED2.EXE` (exact SHA-256 required). `web/gen.sh` lifts it and `web/build.sh` compiles `nfsu2.wasm`. Generated C and wasm are never committed.
   - **Timeline:** its public history begins **19 Oct 2026** with an already-working import that included online free roam, just **3 days after the fork snapshot**. 1,154 commits followed in three weeks. The private development time before 19 Oct is unknown, but it was days to weeks, not months. Its README credits Claude Code.
   - **Contradiction with nfsu2.xyz:** the repo says bring your own copy, but the live nfsu2.xyz serves all 5.77 GB of data (section 3).
3. **What in mcdub3-nx/xboxrecomp moves to the browser as-is, and what blocks it.** I read `recomp_types.h`, `main.c`, `win32_stacks.c`, `mmio_decode.h`, `memory-layout.md` and ADR 0010.

| Layer | Status | Browser work |
|---|---|---|
| Lifted MC3 C (21,585 functions) | Portable C. The arch-specific blocks are small (`yield`/`pause`, AArch64 atomic RMW, setjmp slots). **No stack-switching asm**: `win32_stacks.c` is only a Windows debug stack dumper. | Add a `__wasm32__` arm. Build with `-sSUPPORT_LONGJMP=wasm`. Wasm atomics trap on misaligned addresses, so misaligned locked ops fall back to the guest lock. **Days.** |
| **MMIO** | **Already solved.** mcdub3-nx lifts with `--mmio-sections`, so code that touches device registers goes through `xbox_MmioRegister` accessors, "no fault trapping, the same on every host" (`main.c`). | None. This removes the page-fault concern from section 2. |
| **Memory** | `XBOX_PTR(a) = (uint32_t)a + g_xbox_mem_offset`. On POSIX the 64 MB RAM is aliased into several virtual ranges with `memfd_create` + `mmap`. | Wasm has no aliasing. Redefine `XBOX_PTR` to fold aliases, e.g. `base + (a & 0x03FFFFFF)` for RAM mirrors and the `0x80000000` contiguous arena: one AND per access. The kernel's synthetic regions (fake kernel PE at `0x80010000`, thunks at `0xFE000000`) need explicit cases. **1 week; the #1 unknown.** Verify against Phase 0 traces. |
| Threads | `pthread`s: game thread, NV2A poll thread, APU, a guest lock ("GIL"). | Emscripten pthreads (COOP/COEP headers). Straightforward. **Days.** |
| Graphics | `nv2a_gl`: OpenGL 3.3 core plus a GLES 3.2/3.1 path, run on the NV2A poll thread. | Emscripten maps GLES3 to WebGL2. Gaps: ES 3.0 only, no buffer storage or depth clamp, the GL context must live on that pthread (OffscreenCanvas), and render-target readbacks to guest memory stall in WebGL. **1–3 weeks, the #2 unknown.** A WebGPU renderer like nfsu2-web's is a later option. |
| Audio | xemu-derived APU incl. DSP emulation, out through SDL/POSIX. | Output via SDL2-Emscripten or an AudioWorklet (nfsu2-web's `audio_web.c` pattern). **Risk:** DSP emulation cost in wasm (#3 unknown). **Days to 2 weeks.** |
| Files | Reads an extracted disc folder. | OPFS + a sync file layer in a worker; XISO parsing in the page. nfsu2-web reads the player's folder through its server, which is the quickest first step. **Days.** |
| Input, Bink, saves | SDL pad/keyboard, touch pad, lifted Bink decoder. | Mostly free via SDL2-Emscripten. **Days.** |
| Online | XNet in the kernel. | Ghost/free-roam relay modelled on nfsu2-web's `roam_web.c` / `net_lan.c` + server. **1–3 weeks.** |

**The fastest concrete path to a playable client-side MC3:**
1. Native baseline with your Xbox USA image (Phase 0, 3–5 days).
2. Add a `web/` host to a pinned mcdub3-nx fork:
   - **Emscripten** rather than nfsu2-web's wasi-sdk, because SDL2 + GLES→WebGL2 + pthreads come built in.
   - `XBOX_PTR` folding.
   - Serve the extracted disc folder from a local server (like nfsu2-web's first model) before adding OPFS.
3. Reach the first menu, then a race.
4. Then the site, online and WebGPU.

**What could break the estimate:**
- The memory-folding assumptions fail (MC3 uses virtual addresses above 64 MB that aren't mirrors).
- WebGL2 readbacks or the APU DSP make it too slow, forcing a WebGPU renderer or a high-level audio path first. That adds 1–2 months.

---

## 0. What changed: existing work found during research

Before this research, the assumption was that we would build a console recompiler ourselves. That is no longer true:

| Project | What it is | Relevance |
|---|---|---|
| [mcdub3-nx](https://github.com/laureladastra/mcdub3-nx) (MIT, last push 2026-11-06) | Xbox MC3 DUB + Remix (NTSC-U and PAL), lifted to about 3M lines of C. SDL2 host, OpenGL 3.3 / GLES 3.2 / Vulkan renderers, FFmpeg or lifted Bink decoder. Users supply their own disc. | **The base for this port.** Only the browser host is missing. |
| [xboxrecomp](https://github.com/sp00nznet/xboxrecomp) (MIT, v0.17) | Toolkit that statically recompiles original Xbox games: XBE x86 → C. Kernel (371 ordinals), NV2A pushbuffer executor, D3D8, APU/DirectSound. 12+ playable titles. | The lifter and runtime under mcdub3-nx. Its README says WebAssembly is possible; no target exists. |
| [ps2-web-recomp](https://github.com/snuri00/ps2-web-recomp) (MIT, Oct 2026) | PS2 → C++ → WebAssembly. GS emulated in WebGPU compute shaders, VU1 compiled ahead of time and at runtime, SPU2 → AudioWorklet. Users supply their own disc. | Proof that a PS2 game can run in a browser (GT4, GoW II). MC3 untested. **Plan B.** |
| [ps2-native-recomp](https://github.com/exoteric33/ps2-native-recomp) | Native fork of the above; claims 45 working games. | MC3 not on its list. |
| [psp-web-recomp](https://github.com/snuri00/psp-web-recomp) | PSP → WebAssembly with WebGL2. | Only Ready at Dawn titles shown. PSP MC3 is a cut-down game. |
| [MC3DER](https://github.com/siddharthakumar-98/MC3DER) | PS2 Remix decomp project (`SLUS_213.55`). | Not started. |
| [mc3-znx-tools](https://github.com/znxee/mc3-znx-tools) (GPL-3) | MC3 Remix format tools. Its notes describe an Oct-2004 alpha build with an `MC.MAP` of about 20k symbols. | Useful for naming functions. Where the alpha came from is unverified, so treat it with care. |

---

## 1. Which release to target: **original Xbox**

| | **Original Xbox** | PS2 | PSP |
|---|---|---|---|
| CPU | x86 PIII, MSVC code | MIPS R5900 + 128-bit MMI + VU0 | MIPS Allegrex |
| Extra processors to model | NV2A pushbuffer + APU | **VU1 microcode (about 100 overlays in our ELF)**, IOP (29 IRX modules incl. 989 SCREAM sound and SN network stack), GS, IPU | GE, Media Engine |
| Graphics problem | Pushbuffer → GL. **Already done** in nv2a_gl. Needs WebGL2 fixes. | Emulate the GS (swizzled VRAM, framebuffer tricks) in WebGPU compute. Done generically by ps2-web-recomp, untested on MC3. | GE → WebGL2 |
| MC3-specific work already done | **Plays to 100% career** natively | None (decomp not started) | None |
| Game quality | Best version: higher resolution and textures, 30 fps | Original lead platform | Smaller cities, lower fidelity |
| Memory | 64 MB guest, fits wasm32 easily | 32 MB + VRAM | 32–64 MB |
| What players must supply | Xbox disc. **Hard to dump**: needs a modded Xbox or a Kreon-firmware drive. | PS2 disc. Readable in an ordinary PC DVD drive, so easy to dump. | Decrypted UMD dump |

**Why Xbox:**
- **Shortest path.** The MC3-specific work (function discovery, indirect calls, SEH, Bink, XACT, the renderer quirks MC3 triggers) is done and tested. What's left is browser platform work, the kind nfsu2.xyz has already shown to be achievable.
- **Same shape as nfsu2.xyz.** Its game is also MSVC-built x86 code lifted to wasm (section 3).
- **Best-looking version** of the game.

**What it costs:**
1. Xbox discs are harder for players to dump than PS2 discs. That shrinks the bring-your-own audience.
2. You now have an Xbox USA image (see the update under the recommendation), so this isn't a blocker for development.

**PS2 as Plan B.** Once you have a legally dumped PS2 disc, spend 1–2 days time-boxed on running `SLUS_210.29` through ps2-web-recomp to see how far it boots. If it boots to the menus, PS2 becomes a cheap second route that's easier for players to dump.

Facts measured from the local `Data.iso`:
- Volume `MC3DUB`, NTSC-U DUB Edition.
- `.text` is 4.48 MB; `.vutext` is 175 KB, plus about 100 `.DVP.overlay` sections.
- Stripped: no `.symtab`, empty `.mdebug`.
- Online goes through GameSpy and DNAS.

---

## 2. Tooling: what exists, what has to be built

Reference ecosystems:
- **N64Recomp + RT64, and XenonRecomp + XenosRecomp:** the same pattern used here. A per-game lift to C, a shared runtime with high-level replacements for system code, a modern renderer, and the user supplies the game.
- **Decomp projects** (OpenGOAL, Sly, Halo CE): years of matching work, about 5–6 years for the Jak trilogy. **We are not decompiling.** Lifting gets a working game without understanding the code. Names from symbols only help debugging.

| Subsystem | Exists in mcdub3-nx / xboxrecomp | Must build for the browser | Difficulty |
|---|---|---|---|
| **CPU lifting** | x86 → C lifter (Python), MC3 seeds, indirect-call tables, SEH bridge, x87. About 3M lines of C. | Compile it with `emcc`. Watch for: build time and memory on 3M lines, giant functions hitting wasm limits (max body size, local counts), `setjmp`/SEH via wasm exceptions, x87 80-bit precision (lifted to f64 already). Expected `.wasm` is tens of MB (estimate; nfsu2's is 37.8 MB raw, 8.7 MB brotli). | Medium |
| **Memory model** | Recreates the Xbox virtual memory map with **aliased file mappings**: RAM mirrors every 64 MB, a contiguous arena at `0x80000000` ([memory-layout.md](https://github.com/laureladastra/mcdub3-nx/blob/main/xboxrecomp/docs/technical/memory-layout.md)). | WebAssembly has no page mapping and no aliasing. Redefine the lifter's `MEM8/16/32` macros to fold guest addresses into one linear window (mask to 26 bits for RAM mirrors, remap the contiguous arena). | **High: risk #1** |
| **MMIO (GPU/APU registers)** | The toolkit can trap register accesses with page faults ([mmio_decode.h](https://github.com/laureladastra/mcdub3-nx/blob/main/xboxrecomp/src/platform/mmio_decode.h)), but **mcdub3-nx lifts with `--mmio-sections`**: register accesses go through `xbox_MmioRegister` accessors with no fault trapping (`src/main.c`). | None for MC3. | Low (was rated high before this check) |
| **Threads and sync** | Xbox kernel threads, guest locks, the game running off the main thread | Emscripten pthreads (needs COOP/COEP, which nfsu2.xyz also sends), `Atomics.wait` in workers. Blocking file reads from a worker, as nfsu2.xyz's io-worker does. | Medium |
| **Graphics** | `nv2a_gl`: NV2A pushbuffer executor → OpenGL 3.3 core **and an OpenGL ES 3.2/3.1 path** (ADR 0010). Translated vertex shaders and register combiners. S3TC decoded on the CPU when unsupported. | Bring the GLES path down to **WebGL2 = ES 3.0**: no `EXT_buffer_storage`, no depth clamp, no border clamp, no geometry shaders, `#version 300 es`. Use `WEBGL_compressed_texture_s3tc` on desktop with the existing CPU fallback on mobile. Emscripten maps GLES3 to WebGL2 (`-sMAX_WEBGL_VERSION=2 -sFULL_ES3`). **WebGPU later** for speed, as nfsu2.xyz uses. | Medium–High |
| **Audio** | APU emulation (xemu-derived, LGPL), DirectSound mixer, XACT, WMA music, POSIX audio out | SDL2 audio on Emscripten, or a custom AudioWorklet + SharedArrayBuffer ring buffer (nfsu2.xyz's approach). Needs a user click before audio can start. | Low–Medium |
| **FMV** | Bink via FFmpeg, **or the lifted Bink decoder from the game itself** | Use the lifted decoder on the web, so there's no FFmpeg (GPL) in the wasm. | Low |
| **File I/O** | Reads an extracted disc folder (`default.xbe` + files). `xdvdfs` extracts XISOs. | Player picks an XISO (`<input type=file>`, works in all browsers) or a folder (`webkitdirectory`). Parse XDVDFS in JS/wasm, verify `default.xbe` by hash (mcdub3-nx already detects editions in `xbe_editions.h`), copy files into **OPFS** and call `navigator.storage.persist()`. Firefox's best-effort quota is the smaller of 10% of the disk and 10 GiB. Synchronous reads from a worker through OPFS sync access handles. | Medium |
| **Input** | SDL game controllers, SDL keyboard, a touch pad overlay drawn by the renderer, `xinput_device.c` | The SDL2 Emscripten port covers the Gamepad API and keyboard. The touch overlay already exists. Add pointer lock and a remapping UI on the site. | Low |
| **Saves** | Xbox HDD save files in the app folder, `save_import.py` | Save directory in OPFS + "Download backup / Restore", like nfsu2.xyz's Saves tab. Optional cloud saves later (section 4). | Low |
| **Network** | Kernel XNet (DHCP and link handling) | Section 4. | Medium |
| **Licensing of the base code** | mcdub3-nx is MIT, but its vendored toolkit partly comes from **nfsu2-sw, which has no licence** (mcdub3-nx's own draft issue says so). The APU is LGPL (xemu). | Check where each file came from before redistributing anything. Keep LGPL parts relinkable or replace them. | **Risk #4** |

---

## 3. How nfsu2.xyz is built (inspected 2026-11-09, architecture only)

I measured these in the browser by reading headers, `game.json`, the manifest, file sizes and the names of APIs each script uses. No code was copied.

- **Loader chain:**
  - The page loads `main.css`, `boot.js` (9 KB) and `main.js` (756 KB host runtime).
  - Every response sends `Cross-Origin-Opener-Policy: same-origin` and `Cross-Origin-Embedder-Policy: require-corp`, so the page is cross-origin isolated and has SharedArrayBuffer.
- **`game.json` is a build descriptor:**
  - Memory: initial and maximum memory pages (1 GiB initial, 4 GiB max), and where the guest region ends (640 MiB).
  - Build identity: build revision, wasm size, optimiser level (`-O3`), lifter flags, and a module hash.
  - It's fetched again with `?latest` to detect new builds.
  - The lifter flags (`FLAGABI X87OPT JTSWITCH LREGS FTOL2INL INLINE_LIST`) show a custom x86 → wasm lifter tuned for MSVC code: x87, jump tables, `_ftol2`.
- **`game.wasm`:** 37.8 MB raw, 8.7 MB brotli. This is `SPEED2.EXE` lifted to wasm.
- **`data-manifest`:**
  - Lists 1,719 retail files totalling **5.77 GB**, including `SPEED2.EXE`, cars, tracks, movies and language packs.
  - The files are served from `/data-blocks/v2/` in 1 MiB blocks, at most 8 in parallel, so players download only what they use.
  - **They host the entire game.**
- **Workers:**
  - `host/game-worker.js` runs the wasm and syncs via Atomics.
  - `host/io-worker.js` does HTTP Range fetches and caches in OPFS via sync access handles.
  - `host/predownload-worker.js` fetches in the background.
  - `net/worker.js` carries the game's LAN/UDP traffic over a WebSocket (`/lan`).
  - `audio/worklet.js` is an AudioWorklet with a SharedArrayBuffer ring buffer.
  - `gpu/png-worker.js` handles screenshots.
  - `sw.js` is a service worker that caches the shell.
- **Rendering:** WebGPU with WGSL shaders. I saw no WebGL2 fallback.
- **Input:** Gamepad API, touch, pointer lock.
- **Server endpoints:**
  - `/players?rooms=…` returns `{players, online, roam, full, queue, roamBusy, rooms[]}`.
  - `/names` uses a Cloudflare Turnstile captcha.
  - `/friends` uses keyphrase auth.
  - `/vault` holds cloud saves.
  - `/seen` is analytics, `/country` a geo lookup, `/changelog.json` the changelog.
  - The manifest also ships a `server.dll` / `server.cfg`.
- **Posture:**
  - Says "Fan project. Not affiliated with … EA."
  - Gives a rights-holders contact address.
  - Takes donations with no paid perks.
  - Shows an "Open elsewhere" single-tab lock.

**What to borrow (ideas, not code):**
- A tiny `boot.js` plus a versioned `game.json` so updates show up immediately.
- The game in a worker; blocking I/O through a separate io-worker using OPFS sync handles.
- A block-indexed file manifest. For us, it's built **locally from the player's disc** instead of downloaded.
- AudioWorklet ring buffer.
- Service-worker shell cache.
- A single-tab lock via Web Locks.
- The `/players` response shape.
- Turnstile on name registration.
- Save backup/restore in the UI.
- A changelog feed.

**What not to copy:** hosting the game's data.

---

## 4. Online play

**How players race each other, in order of effort:**

1. **Ghosts (simplest).**
   - The runtime reads the player's car position, rotation and velocity from known game memory addresses.
   - It sends about 10–20 snapshots per second to a relay.
   - Other players' cars are drawn as ghosts with no collision, interpolated about 100 ms behind.
   - Works in free roam ("cruise with friends") and for time-trial leaderboards.
   - Needs no understanding of the game's netcode, only a handful of addresses plus a draw hook.
2. **Tunnel the game's own LAN play (nfsu2.xyz's `/lan` approach).**
   - The Xbox runtime already models XNet.
   - Carry the game's System Link UDP packets as binary WebSocket messages to a relay that forwards them within a room.
   - Result: the game's real lobbies, race modes and sync, unmodified.
   - **To verify first:** that MC3's Xbox System Link works in mcdub3-nx and what its packet rate is.
3. **WebRTC data channels (later, if relay bandwidth gets expensive).**
   - Unreliable and unordered peer-to-peer.
   - Still needs signalling and TURN for players behind strict NATs.

Not worth doing: reviving the original online.
- PS2 GameSpy/DNAS is dead; OpenSpy support is unverified.
- Insignia (Xbox Live replacement) lists MC3 DUB but shows no activity. Remix isn't listed.
- In the browser we'd have to reimplement the protocol anyway.

**What a lobby / player-count server needs:**

- **Endpoints:**
  - `GET /players`: totals plus per-room counts, cached for 1–2 s.
  - `WS /lan?room=…`: binary relay with per-socket rate limits and a maximum packet size.
  - `POST /names`: Turnstile-checked display names with a profanity filter.
  - `GET /rooms`: list, create, join; 8 players per room max, matching the game.
- **State:** one room = one object holding member sockets, the host, and last-seen times.
- **Hosting choice:**
  - **Cloudflare Workers + Durable Objects:** one Durable Object per room, WebSocket Hibernation so idle rooms are free, alarms for cleanup. It's off your home connection, so your upload bandwidth and home IP don't carry the game traffic.
  - **Alternative:** a small `aiohttp` service like the current `server.py` behind the tunnel. Fine for testing, but every packet then crosses your home upload.
- **Bandwidth estimate:** 8 cars × 20 Hz × ~150 B ≈ 24 KB/s per room through the relay. This is my estimate; measure once Phase 5 is running.
- **Anti-abuse:** the relay knows nothing about the game, so cheating stays possible. That's acceptable for casual races. Add rate limits and room kicks.
- **No game data** goes through the server.

---

## 5. Legal model

**A problem with the files on this PC first.**
- `C:\Games\Midnight Club 3 DUB Edition` is a **4fnet.org repack**. Its `README.txt` says "Downloaded From www.4fnet.org".
- It bundles **three Sony PS2 BIOS dumps** (SCPH-77000, 90001, 90004).
- Neither the image nor the BIOS files were dumped from hardware you own.

What this means:
- Don't use these files as the base for any port, test fixtures or hashes you publish.
- Develop only against a disc you bought and dumped yourself.
- **The current streaming site** runs PCSX2 with that repack and those BIOS files and streams it publicly. That's at least as exposed as anything below. Decide that separately before it goes out on the tunnel.

| Model | What the site serves | Precedent | Risk |
|---|---|---|---|
| **A. Host everything** (nfsu2.xyz) | Lifted game code + all 5.77 GB of retail data | nfsu2.xyz, no action from EA as of early Nov 2026 | **Clear infringement.** Works only while the rights holder tolerates it. **Take-Two is the most aggressive enforcer here:** re3/reVC (DMCA + lawsuit, 2021), Liberty City Preservation Project (shut down within a week, 2025). Not an option. |
| **B. BYO data, ship prebuilt `game.wasm`** | Runtime + game code machine-translated from Rockstar's executable. Player supplies the disc. | mcdub3-nx release builds (`.nro`/`.apk`) ship this way. **DOS Zone's bring-your-own-files GTA Vice City browser port got a Take-Two DMCA in Dec 2025 anyway.** | Medium–High. The translated binary is very likely a derivative work. No court ruling either way. |
| **C. BYO data and code (N64Recomp pattern taken all the way)** | Runtime only. The player's own `default.xbe` becomes their `game.wasm` locally: a one-command builder (Docker / script) like mcdub3-nx's `make lift`. Later, possibly, a lifter that runs in the browser. | Zelda64Recomp / Unleashed Recompiled say the user supplies the game and no game assets ship. mcdub3-nx's desktop builds lift from the user's disc. **th0mk/nfsu2-web's repo works exactly this way:** `gen.sh` lifts from the player's own `SPEED2.EXE`, and generated C and wasm are never committed. The live nfsu2.xyz does not. | **Lowest available.** Still not takedown-proof (DOS Zone). Costs the "open a URL and play" experience unless an in-browser lifter is built (+2–3 months). |

**Recommendation: bring-your-own-copy. Build for Model C, keep Model B behind a gate.**
1. **Never host:**
   - game data or files extracted from it;
   - BIOS files;
   - the repack;
   - anything from the alpha `MC.MAP` leak.
2. **The site ships:** runtime JS, the wasm runtime, the lifter or builder, and docs. The player's disc is verified by hash and stays in their browser storage (OPFS). Nothing is uploaded.
3. **Public launch gate (end of Phase 4):**
   - Decide B vs C with an IP attorney's input.
   - Default to C if there's no advice.
   - If B, ship `game.wasm` only to players whose disc hash has verified locally. That's mitigation, not a legal shield.
4. **Posture regardless of model:**
   - "Fan project. Not affiliated with or endorsed by Rockstar Games or Take-Two."
   - A rights-holders contact address, and comply within 24 h.
   - No Rockstar logos or trademarks in branding.
   - **Keep donations off the game page.** Money tied to someone else's IP makes things worse.
   - Don't seek press. Takedowns so far have followed press coverage.
5. **Hosting:**
   - With a Cloudflare Tunnel the origin is your home connection. Cloudflare forwards abuse complaints to the origin, and it doesn't shield you.
   - Put the static runtime on Cloudflare Pages or R2 and the relay on Workers. Your home IP then isn't the publicly exposed origin.

This is research, not legal advice.

---

## 6. Roadmap

Effort figures assume one skilled developer working steadily with Claude Code, and are rough.
- **Revised after the reuse check (★ section):** first menu in about 1–3 weeks, a playable race in about 3–6 weeks, a public beta with online free roam in about **2–3 months**. Real races over tunnelled LAN play add 1–2 months.
- The per-phase figures below are the earlier, more conservative estimates (total about 4–7 months). Treat them as the upper bound if the memory, WebGL2 or APU unknowns go badly.

| Phase | Goal | Exit criterion | Effort |
|---|---|---|---|
| **0. Ground truth** | Unpack your Xbox USA image (`xdvdfs unpack`). Build mcdub3-nx natively (WSL2 Ubuntu is its day-to-day debug host; Windows is experimental) and play a race. Profile hot functions and MMIO access sites. | Native build runs your image. Baseline fps and an MMIO-site list saved. | 3–5 days |
| **1. Runtime-only wasm spike** *(can start now)* | Emscripten toolchain file for xboxrecomp's runtime (no lifted code): SDL2 port, nv2a_gl built against WebGL2, pthreads, COOP/COEP dev server, OPFS file reads from a worker. | `localhost` page: WebGL2 clear plus a shader-compiled triangle through nv2a_gl's GL layer, gamepad events logged, a pthread ticking, a file read back from OPFS. | 1–2 weeks |
| **2. PoC: boot to the first menu** | Compile the lifted MC3 C to wasm. Rewrite the memory macros (aliasing window), explicit MMIO checks, kernel file I/O on OPFS, the player picks an XISO or folder. Bink intros with the lifted decoder. | Intro movies play and the **main menu renders and responds to a gamepad** in desktop Chrome. | 4–8 weeks |
| **3. Playable single player** | Race loading, WebGL2 renderer fixes (ES 3.0 gaps), audio (AudioWorklet), saves in OPFS with backup/restore, keyboard and touch, performance work. | A full race at a steady 30 fps on a mid-range desktop in Chrome **and Firefox**. A career save survives a reload. | 4–8 weeks |
| **4. Site and distribution** | Onboarding (pick disc → verify hash → copy to OPFS → persist), `boot.js` + versioned `game.json`, service worker, single-tab lock, error reporting, settings. **Legal gate B/C** (section 5). | A stranger with their own dump gets from the URL to a race without help. | 2–3 weeks |
| **5. Online v1: ghosts + free roam presence** | Relay on Durable Objects, `/players` counts, rooms, names with Turnstile, ghost cars drawn from game memory. | 8 players cruising together across 2 continents, under 150 ms apparent lag. | 3–5 weeks |
| **6. Online v2: real races** | Tunnel System Link UDP over the relay. | A full 8-player race started from the game's own LAN lobby. | 4–8 weeks (if System Link works natively) |
| **7. Performance and reach** | WebGPU renderer, mobile Chrome/Safari, HD packs (mcdub3-nx has `hd_pack`). | Phone playable, or a documented reason why not. | open-ended |

**Biggest risks (ranked):**
1. **Memory aliasing.** WebAssembly has no `mmap` aliases. `XBOX_PTR` must fold RAM mirrors and the contiguous arena, e.g. `base + (a & 0x03FFFFFF)` plus explicit cases for synthetic kernel regions. MMIO is already handled by accessors (`--mmio-sections`). *Mitigation:* log every distinct guest address range in the Phase 0 native run; verify in Phase 2 week 1.
2. **Performance.**
   - The baseline: native Switch V1 at maximum overclock gets 20–25 of 30 fps; desktop holds 30.
   - Wasm runs about 1.3–2× slower than native, plus the memory macros. Desktop browsers should reach 30 fps; phones are uncertain. *(Estimate, to be measured.)*
3. **Legal.** Take-Two's enforcement record (section 5). Could end the public site regardless of engineering.
4. **Code provenance.** The unlicensed nfsu2-sw portions inside mcdub3-nx's toolkit, and the LGPL APU. Resolve before any public release, by asking upstream or rewriting.
5. **Upstream churn.** mcdub3-nx and xboxrecomp are weeks old and change daily. *Mitigation:* fork at a pinned commit, keep the web host in its own directory, and send fixes upstream.
6. **Player friction.** Dumping an Xbox disc needs a modded console or special drive. If that kills the audience, Plan B (PS2 via ps2-web-recomp) is easier for players to dump.
7. **Toolchain scale.** 3M lines of C through emcc/Binaryen: compile time, memory, and per-function limits. *Mitigation:* split into translation units, use `-O2` first, use `wasm-opt` selectively.

---

## 7. Where the code should live

Keep this out of `mc3-browser`; the streaming site stays as it is. Proposed layout:
- `C:\Games\mc3-web`: a fork of mcdub3-nx pinned to a commit.
- A new `web/` host next to `switch/` and `android/`, holding the Emscripten CMake toolchain, `host_web.c`, and the JS shell (`boot.js`, workers).
- `server/`: the relay. Durable Objects, or aiohttp for local testing.

The current site's look (the 2005 Flash reskin) can be reused as the shell's start page later.

---

## 8. First concrete step

**Step 1 (start now, no disc needed): runtime-only Emscripten spike**

1. Install emsdk and activate the latest version.
2. `git clone https://github.com/laureladastra/mcdub3-nx C:\Games\mc3-web`, then pin the commit in a note.
3. Write `web/toolchain.cmake`. Configure `xboxrecomp`'s runtime libraries (`platform`, `nv2a_gl`, `input`, `audio`) with `emcmake cmake`, using flags `-sUSE_SDL=2 -sMAX_WEBGL_VERSION=2 -sFULL_ES3 -pthread -sALLOW_MEMORY_GROWTH=0 -sINITIAL_MEMORY=1GB`. Stub `win32_*` / VEH code behind a new `XBOXRECOMP_WEB` define.
4. Write a tiny `web/smoke.c` that opens the SDL window, compiles one nv2a_gl shader, starts a pthread and polls the gamepad.
5. Serve with COOP/COEP headers (a 20-line aiohttp or Python server) and open it in Chrome and Firefox.

Exit: the Phase 1 criterion in section 6. The list of what failed to compile becomes the Phase 2 work list.

**Step 1b (in parallel): native baseline with your Xbox image (Phase 0)**
- Keep the image outside every repo. Copy it to e.g. `C:\Games\mc3-xbox\` (the `.gitignore` here already blocks `*.iso`).
- In WSL2 Ubuntu:
  1. `git clone https://github.com/laureladastra/mcdub3-nx`
  2. `make setup`
  3. `make extract ISO=/mnt/c/Games/mc3-xbox/<image>.iso`
  4. `make lift` (10–20 min)
  5. `make build run`
- Record fps, crashes, and whether System Link shows up in the menus. That's the open question for online play in section 4.
- Only this image (from a disc you own) is used for development. The PS2 repack stays out of the project.

---

## 9. Settings panel (nfsu2.xyz's, adapted to Midnight Club 3)

nfsu2.xyz's start page has Saves, Online, Game, Display, Mods and Controls tabs. Below, each of its settings is mapped to MC3.

**Status column:**
- **Now:** works in the current browser build.
- **Knob:** the runtime already has the switch (an `MC3_*` / `RECOMP_*` setting, which the page can pass as `?NAME=value`); it only needs a control in the UI.
- **Build:** new work.
- **Later:** depends on a later milestone, named.

Settings that change how the game itself plays stay in MC3's own Options menu. The site panel covers what sits around the game: browser, display, input, saves, online.

### Saves
| Setting | MC3 equivalent | Status |
|---|---|---|
| Profiles, autosave | MC3's own profiles (up to 4 on the profile screen) and its own save points | **Now.** Profile creation works and is stored in OPFS (`/game/UDATA`). Persistence across a reload is not yet verified. |
| Download backup / Restore | Zip the `UDATA\54540079` folder from OPFS, and back. The project's `save_import.py` already reads Xbox `.gsx` / memory-unit saves, so an original Xbox save can be imported too. | **Build** (small) |
| Cloud saves with a passphrase | Same folder, uploaded to the site's save store, keyed by a passphrase | **Later**, after the hosted site exists (Phase 4). Off by default. |

### Online
| Setting | MC3 equivalent | Status |
|---|---|---|
| Free roam with others on/off | San Diego / Atlanta / Detroit **Cruise**, which the game itself offers in its System Link lobby ("Create Match → San Diego, Cruise, Players: 4") | **Later**, Phase 5–6. The lobby renders now but says "network cable is not connected" (`RECOMP_NET_LINK=0`). |
| Your name | The game's own **Enter Nickname** (System Link) | **Now**, in the game |
| Flag, license plate | MC3 has license plates in the garage. A site-level flag and name tag drawn over cars needs the ghost layer. | **Later** (ghosts, Phase 5) |
| Horn, quick-chat phrases | Horn is in the game. Quick-chat is a site overlay. | **Later** (Phase 5) |
| World name + invite link | A System Link room. The link joins the same relay room. | **Later** (Phase 6) |
| Visibility (off / players / everything), player cap | Room privacy and size. MC3 System Link caps at **8 players**, so the cap choices are 2–8, not nfsu2's 16–64. | **Later** (Phase 6) |
| Blocked players, crews | Site-side lists on the relay. MC3's own Clubs were Xbox Live-only and are gone. | **Later** |
| Race types for online | Circuit, ordered and unordered races, plus Tag, Capture the Flag, Detonator and Paint, which are part of MC3's network modes | **Later.** They come with System Link tunnelling, not built by the site. |

### Game
| Setting | MC3 equivalent | Status |
|---|---|---|
| Language | The USA disc is English only. Other languages need the PAL disc (mcdub3-nx supports it). | **Later** (PAL edition) |
| Movies: skippable / original | `MC3_SKIP_MOVIES`: `1` = auto-skip the boot intro, or a list of files. Start already skips the MC3 intro. The two logo movies play in full, as on an Xbox. | **Knob** |
| Movie volume | `MC3_MOVIE_VOLUME` (0–100) | **Knob**, once sound is in |
| Music | MC3's own soundtrack plays through the emulated APU. The Xbox version's custom soundtracks (from the hard disk) could be fed from files the player picks. A music-service hook like nfsu2's is not worth it. | **Later** (sound first) |
| Sound when the tab is hidden: pause / keep running | Hidden tabs get no `requestAnimationFrame`, so today the game **pauses** when hidden. "Keep running" needs a timer-driven GL loop. | **Now** (pause) / **Build** (keep running) |
| Audio latency: lowest / balanced / robust | `RECOMP_AUDIO_BLOCKS` (queue depth in 256-sample blocks: about 4 / 8 / 16) | **Knob**, once the AudioWorklet output exists |
| Highest graphics for a new save | Not applicable: MC3 has no graphics options of its own. Use the Display tab. | n/a |
| Units, camera, controller vibration, difficulty | MC3's own Options menu | **Now**, in the game |

### Display
| Setting | MC3 equivalent | Status |
|---|---|---|
| Full screen on Play | Fullscreen API on the stage | **Build** (trivial) |
| Render scale 50–200% | `RECOMP_GL_SCALE` (0.5–5.0; native goes up to 5× ≈ 4K) | **Knob** |
| FPS cap 30/60/120/240 | MC3 runs at **30 fps** (its game logic is tied to it). Offer only "30 / unlocked frame pacing" (`RECOMP_FLIP_VBLANK`). A 60 fps mode would need patching the game's timing, as the Switch "60fps-extras" fork attempts. | **Knob** (30) / **Later** (60) |
| Pixelated textures, detail | Anisotropic filtering and mipmaps (on by default), `RECOMP_GL_LOD_BIAS`, `RECOMP_GL_SHARPEN` (0–1), FXAA on/off (`RECOMP_GL_FXAA`) | **Knob** |
| Aspect wide / 4:3, fit / fill / stretch | MC3 renders 4:3. `RECOMP_GL_FILL` fills to 16:9 (default on; `RECOMP_GL_FILL_STEADY` stops flicker on loading screens). Off gives pillar-boxed 4:3. | **Knob** |
| HUD full / corrected | The HUD comes from the game's 4:3 layout, so a "corrected" HUD needs per-element repositioning | **Later** |
| HD textures | `hd_pack` (upscaled texture replacement, `make hd-dump` / `hd-upscale`). It ships as a texture pack the player downloads, not as Rockstar's art. | **Later** (and a legal check) |
| Movies in HD | `MC3_MOVIE_HD` (renderer upscale of Bink frames) | **Knob** |
| Preload game data / delete data | Here the data is the player's own disc, so this means "copy my disc into browser storage (OPFS)" and "remove it": 3.4 GB | **Build** (Phase 4 onboarding) |
| Reset all settings | Clear the stored settings | **Build** (trivial) |

### Mods
nfsu2.xyz bundles community mods. For MC3:
- Ship only switches the port itself provides (fill to 16:9, FXAA, sharpening, HD movie upscale, auto-skip intros, real-time races below 30 fps via `MC3_REALTIME`).
- Leave third-party mods out until each author agrees. Same legal posture as section 5.
- Candidates later: a 60 fps patch, HD texture packs, a widescreen HUD.

### Controls
| Setting | MC3 equivalent | Status |
|---|---|---|
| Keyboard | **Now:** arrows steer / gas / brake; A or Space = A; B, X, Y; Enter = Start; Backspace = Back; Q / Shift = White; E / Ctrl = Black; I / J / K / L d-pad; F / G / H / T right stick. Rebinding is a **Build**. | **Now** |
| Controller | Gamepad API → Xbox pad, standard layout. LB / RB become White / Black. MC3's abilities (**Zone, Agro, Roar**) and nitrous use the game's own buttons, so they work as mapped. | **Now** (hooked up; not yet tested with a real pad) |
| Xbox or PlayStation button labels | Labels in the site's control help only. The game always shows Xbox buttons. | **Build** |
| Touch: on-screen pad, position, size, opacity | `RECOMP_TOUCH_PAD`, `_ALPHA`, `_SCALE` (the Android port's pad, drawn by the renderer). Tilt steering would be new. | **Knob** (needs touch events from the page) / **Build** (tilt) |
| Analog triggers for gas/brake, stick dead zone | Dead zone in the page's pad code (0.12 now). Triggers are already analog. | **Build** (trivial) |
| Wheel setup, shifter mode | Wheels show up as gamepads in the Gamepad API, but their axis layouts vary, so this needs a mapping screen. MC3 has its own manual/automatic transmission setting. | **Later** |

**First UI to build:**
1. Full screen.
2. Render scale.
3. Fill to 16:9.
4. FXAA.
5. Auto-skip intros.
6. Keyboard help.
7. Save backup / restore.

The first five are existing switches. Settings are kept per browser in `localStorage` and passed to the game as environment variables at start, the same way the `?NAME=value` URL parameters already work.

---

## Sources (checked 2026-11-09)

- mcdub3-nx: https://github.com/laureladastra/mcdub3-nx (README, ADR 0010, `docs/upstream.md`, `docs/drafts/nfsu2-sw-licensing-issue.md`, `xboxrecomp/docs/technical/*`)
- xboxrecomp: https://github.com/sp00nznet/xboxrecomp
- ps2-web-recomp: https://github.com/snuri00/ps2-web-recomp
- ps2-native-recomp: https://github.com/exoteric33/ps2-native-recomp
- psp-web-recomp: https://github.com/snuri00/psp-web-recomp
- PS2Recomp: https://github.com/ran-j/PS2Recomp
- MC3DER: https://github.com/siddharthakumar-98/MC3DER
- mc3-znx-tools: https://github.com/znxee/mc3-znx-tools
- N64Recomp: https://github.com/N64Recomp/N64Recomp
- UnleashedRecomp: https://github.com/hedge-dev/UnleashedRecomp
- nfsu2.xyz: inspected live 2026-11-09 (headers, `game.json`, `data-manifest`, `/players`, script names and API usage)
- Take-Two / re3: https://www.pcgamer.com/take-two-dismisses-lawsuit-against-grand-theft-auto-modders
- DOS Zone Vice City takedown: https://80.lv/articles/take-two-takes-down-browser-version-of-gta-vice-city-with-dmca-request
- Liberty City Preservation Project: https://insider-gaming.com/gta-5-liberty-city-preservation-project-shut-down/
- nfsu2.xyz coverage: https://kotaku.com/new-port-of-nfs-underground-2-turns-the-beloved-ps2-racer-into-a-wild-mmo-2000752352
- Cloudflare abuse handling: https://cloudflare.com/abuse
- COOP/COEP: https://web.dev/articles/coop-coep
- WebGPU support: https://web.dev/blog/webgpu-supported-major-browsers
- Storage quotas: https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria
- Durable Objects WebSockets: https://developers.cloudflare.com/durable-objects/best-practices/websockets
- Snapshot interpolation: https://gafferongames.com/post/snapshot_interpolation
- Insignia: https://insignia.live/games

**Unverified:**
- Whether MC3's Xbox System Link works under mcdub3-nx.
- Where the alpha `MC.MAP` came from.
- Current OpenSpy / Insignia activity for MC3.
- Exact wasm size and fps (estimates, to be measured in Phases 1–2).
