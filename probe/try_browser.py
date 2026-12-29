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
        for cid in ["sold-out", "al-zaeem", "akshin", "weyyak"]:
            del logs[:]
            await pg.evaluate("play(%s, 'ch')" % json.dumps(cid))
            print("=====", cid, flush=True)
            for i in range(14):
                await pg.wait_for_timeout(2000)
                st = await pg.evaluate("""(function(){ var v = document.querySelector('video'), b = [], i; if (v) for (i = 0; i < v.buffered.length; i++) b.push(v.buffered.start(i).toFixed(1) + '-' + v.buffered.end(i).toFixed(1));
                    var e = document.getElementById('perr'); return (v ? 't=' + v.currentTime.toFixed(1) + ' rs=' + v.readyState + ' paused=' + v.paused + ' w=' + v.videoWidth + ' dur=' + v.duration + ' buffered=[' + b.join(' ') + ']' : 'no video') + (e && e.classList.contains('on') ? ' ERROR-CARD' : ''); })()""")
                print("   %2ds %s" % (2 * (i + 1), st), flush=True)
            for l in logs[-40:]:
                print("      " + l[:260])
            await pg.evaluate("go('ch')")
            await pg.wait_for_timeout(500)
        await b.close()
asyncio.run(main())
