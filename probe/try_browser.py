#!/usr/bin/env python3
"""Temporary (try-out branch only): open the live app in Chrome on this server and see whether each new channel
really shows a picture, and what the app's own log says when it does not."""
import asyncio, json, os, sys
from playwright.async_api import async_playwright
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import sync_streams as ss
with open(ss.HTML_FILE, encoding="utf-8") as f:
    ids = ["alarabiya"] + [c["id"] for c in ss.read_channels(f.read()) if c.get("stvp")]
URL = "https://battbox.github.io/Battbox/libnan-tv.html?diag=1"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome", args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"])
        pg = await b.new_page(viewport={"width": 1280, "height": 720})
        logs = []
        pg.on("console", lambda m: logs.append(m.text))
        pg.on("requestfailed", lambda r: logs.append("REQFAILED %s %s" % (r.failure, r.url[:140])) if "amagi" in r.url else None)
        pg.on("response", lambda r: logs.append("HTTP %s %s" % (r.status, r.url[:140])) if r.status >= 400 and "amagi" in r.url else None)
        with open(ss.HTML_FILE, encoding="utf-8") as f:
            body = f.read()                 # this branch's page, served at the live address so the streams see the real site
        async def page_from_here(route):
            await route.fulfill(status=200, content_type="text/html; charset=utf-8", body=body)
        await pg.route("**/Battbox/libnan-tv.html*", page_from_here)
        await pg.goto(URL, wait_until="domcontentloaded")
        await pg.wait_for_timeout(3000)
        print("channels in the page:", await pg.evaluate("LIST.length"), "| has the gap fix:", "Step over the gap" in body)
        good = 0
        for cid in ids:
            del logs[:]
            await pg.evaluate("play(%s, 'ch')" % json.dumps(cid))
            first = last = None
            for i in range(26):
                await pg.wait_for_timeout(1000)
                st = await pg.evaluate("""(function(){ var v = document.querySelector('video'), e = document.getElementById('perr');
                    return { t: v ? v.currentTime : -1, rs: v ? v.readyState : -1, w: v ? v.videoWidth : 0, err: !!(e && e.classList.contains('on')), b0: v && v.buffered.length ? v.buffered.start(0) : -1 }; })()""")
                if st["err"]: last = st; break
                if st["rs"] >= 3 and first is None: first = (i + 1, st["t"])
                last = st
                if first and st["t"] - first[1] >= 6: break
            ok = bool(first) and not last["err"] and last["t"] - first[1] >= 6
            good += ok and cid != "alarabiya"
            print("%-18s %s" % (cid, ("PLAYS: picture after %ds, then ran %.0fs of programme, %sp" % (first[0], last["t"] - first[1], last["w"])) if ok else "NO PICTURE " + json.dumps(last)), flush=True)
            if not ok:
                for l in [x for x in logs if x.startswith("LTV")][-6:]: print("      " + l[:200])
            await pg.evaluate("go('ch')")
            await pg.wait_for_timeout(400)
        print("%d of %d new channels play in Chrome" % (good, len(ids) - 1))
        await b.close()
asyncio.run(main())
