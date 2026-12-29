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
        await pg.goto(URL, wait_until="domcontentloaded")
        await pg.wait_for_timeout(3000)
        print("channels in the live page:", await pg.evaluate("LIST.length"), "| new ones there:", await pg.evaluate("!!byId('al-zaeem')"))
        good = 0
        for cid in ids:
            del logs[:]
            await pg.evaluate("play(%s, 'ch')" % json.dumps(cid))
            state = None
            for _ in range(30):
                await pg.wait_for_timeout(1000)
                state = await pg.evaluate("""(function(){ var v = document.querySelector('video'); var e = document.getElementById('perr');
                    return { t: v ? +v.currentTime.toFixed(1) : -1, w: v ? v.videoWidth : 0, rs: v ? v.readyState : -1, err: !!(e && e.classList.contains('on')),
                             line: (document.getElementById('p-ch-prog') || {}).textContent || '' }; })()""")
                if state["err"] or (state["t"] > 2 and state["w"] > 0):
                    break
            ok = state["t"] > 2 and state["w"] > 0 and not state["err"]
            good += ok and cid != "alarabiya"
            print("%-18s %s  %s" % (cid, "PLAYS %sp at %ss" % (state["w"], state["t"]) if ok else "NO PICTURE", json.dumps(state, ensure_ascii=False)[:160]), flush=True)
            if not ok:
                for l in [x for x in logs if x.startswith("LTV") or x.startswith("REQFAILED") or x.startswith("HTTP") or "hls" in x.lower() or "error" in x.lower()][-14:]:
                    print("      " + l[:230])
            await pg.evaluate("go('ch')")
            await pg.wait_for_timeout(500)
        print("%d of %d new channels show a picture in Chrome" % (good, len(ids) - 1))
        await b.close()
asyncio.run(main())
