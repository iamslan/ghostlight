"""Films a web page that can draw itself at any moment: frame(t) in the page, seconds. Several browsers share the work.

  shoot("film.html", "out.mp4", seconds, 1920, 1080, 30, sound="mix.wav")      needs Edge or Chrome, ffmpeg and websockets"""
import asyncio, base64, json, os, shutil, subprocess, tempfile, urllib.request
import websockets
EDGE = next((p for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", shutil.which("chromium"), shutil.which("google-chrome")) if p and os.path.exists(p)), None)

async def _browser(page, frames, fps, w, h, folder, kind, prepare=""):
    d = tempfile.mkdtemp(); p = subprocess.Popen([EDGE, "--headless=new", "--remote-debugging-port=0", "--user-data-dir=" + d, "--hide-scrollbars", "--force-device-scale-factor=1", "--no-first-run", "--mute-audio", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(200):
            await asyncio.sleep(.1)
            try: port = open(os.path.join(d, "DevToolsActivePort")).read().split()[0]; tabs = json.load(urllib.request.urlopen("http://127.0.0.1:%s/json" % port, timeout=5)); break
            except (OSError, IndexError): pass
        url = next(t for t in tabs if t["type"] == "page")["webSocketDebuggerUrl"]
        async with websockets.connect(url, max_size=None) as s:
            n = 0
            async def ask(method, **k):
                nonlocal n; n += 1; await s.send(json.dumps({"id": n, "method": method, "params": k}))
                while True:
                    r = json.loads(await asyncio.wait_for(s.recv(), 60))
                    if r.get("id") == n:
                        if "error" in r or r["result"].get("exceptionDetails"): raise RuntimeError(json.dumps(r)[:800])
                        return r["result"]
            await ask("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)
            await ask("Page.navigate", url=page if "://" in page else "file:///" + os.path.abspath(page).replace("\\", "/"))
            if prepare: await asyncio.sleep(3); await ask("Runtime.evaluate", expression=prepare, awaitPromise=True)
            for _ in range(100):
                await asyncio.sleep(.1)
                if (await ask("Runtime.evaluate", expression="document.readyState=='complete'&&typeof frame=='function'"))["result"].get("value"): break
            await ask("Runtime.evaluate", expression="document.fonts.ready.then(()=>1)", awaitPromise=True)
            for i in frames:
                await ask("Runtime.evaluate", expression="frame(%.5f)" % (i / fps))
                r = await ask("Page.captureScreenshot", format=kind, **({"quality": 95} if kind == "jpeg" else {})); open(os.path.join(folder, "%05d.%s" % (i, kind)), "wb").write(base64.b64decode(r["data"]))
            try: await ask("Browser.close")
            except Exception: pass
    finally:
        try: p.wait(5)
        except subprocess.TimeoutExpired: p.kill(); p.wait()
        shutil.rmtree(d, ignore_errors=True)

def frames(page, numbers, w, h, fps, folder, browsers=8, kind="jpeg", prepare=""):
    os.makedirs(folder, exist_ok=True); numbers = list(numbers); size = -(-len(numbers) // browsers)
    async def all_(): await asyncio.gather(*[_browser(page, numbers[i:i + size], fps, w, h, folder, kind, prepare) for i in range(0, len(numbers), size)])
    asyncio.run(all_())
def shoot(page, out, seconds, w, h, fps, sound=None):
    d = tempfile.mkdtemp()
    try:
        frames(page, range(int(seconds * fps)), w, h, fps, d)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", d + "/%05d.jpeg"] + (["-i", sound, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "160k"] if sound else []) + ["-c:v", "libx264", "-crf", "20", "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-shortest", out], check=True)
    finally: shutil.rmtree(d, ignore_errors=True)
