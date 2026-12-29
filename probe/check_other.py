#!/usr/bin/env python3
"""Temporary (try-out branch only): do the channels in the Other row play from Australia, down to the picture,
and are they the channels they say they are? Saves what it finds to OUT."""
import asyncio, json, os, sys, time, urllib.request, urllib.error, urllib.parse
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import sync_streams as ss
OUT = sys.argv[1]
os.makedirs(os.path.join(OUT, "shots"), exist_ok=True)
UA = "LibnanTV-check/1.0 (+https://github.com/Battbox/Battbox)"

def get(url, data=None, timeout=30):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data else None, headers={"User-Agent": UA, "Accept": "*/*", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:
        return 0, str(e).encode()

SPENT = [0]
def measure(url, n=1, method="GET"):
    """The request made from Australia by volunteer measuring points (Globalping). One row per point."""
    u = urllib.parse.urlsplit(url)
    req = {"method": method, "path": u.path, "headers": {"Origin": "https://battbox.github.io"}}
    if u.query: req["query"] = u.query
    opts = {"protocol": "HTTPS", "request": req}
    if ":" in u.netloc: opts["port"] = int(u.netloc.split(":")[1])
    SPENT[0] += n
    s, b = get("https://api.globalping.io/v1/measurements", {"type": "http", "target": u.netloc.split(":")[0], "locations": [{"country": "AU", "limit": n}], "measurementOptions": opts})
    if s not in (200, 202): return [{"where": "?", "status": "could not measure (%s %s)" % (s, b[:100].decode("utf-8", "replace")), "body": "", "headers": {}}]
    mid = json.loads(b)["id"]
    js = {}
    for _ in range(40):
        time.sleep(1.5)
        s, b = get("https://api.globalping.io/v1/measurements/" + mid)
        try: js = json.loads(b)
        except Exception: continue
        if js.get("status") != "in-progress": break
    rows = []
    for r in js.get("results") or []:
        x = r.get("result", {})
        rows.append({"where": "%s/%s" % (r.get("probe", {}).get("city"), r.get("probe", {}).get("network")), "status": x.get("statusCode") or x.get("status"),
                     "body": x.get("rawBody") or "", "headers": {k.lower(): v for k, v in (x.get("headers") or {}).items()}})
    return rows or [{"where": "?", "status": "no answer", "body": "", "headers": {}}]

def follow(url, n=1, method="GET"):
    """measure, following up to 3 redirects the way a player would. Returns (final url, rows, trail)."""
    trail, rows = [], []
    for _ in range(4):
        rows = measure(url, n, method)
        r = rows[0]
        if r["status"] in (301, 302, 303, 307, 308) and r["headers"].get("location"):
            trail.append(str(r["status"]))
            loc = r["headers"]["location"]
            url = urllib.parse.urljoin(url, loc if isinstance(loc, str) else loc[0]); n = 1
            continue
        return url, rows, trail
    return url, rows, trail

def chain(url):
    steps = []
    final, rows, trail = follow(url, 3)
    steps.append("playlist " + ", ".join("%s (%s)" % (r["status"], r["where"]) for r in rows) + (" after redirect" if trail else ""))
    good = [r for r in rows if r["status"] == 200 and r["body"].lstrip().startswith("#EXTM3U")]
    if not good: return False, " > ".join(steps)
    text = good[0]["body"].lstrip(); media_url, media_text = final, text
    if "#EXT-X-STREAM-INF" in text:
        vs = ss._variants(text)
        if not vs: return False, " > ".join(steps + ["no renditions"])
        vs.sort(key=lambda v: (v[1], v[0]))
        media_url, rows, trail = follow(urllib.parse.urljoin(final, vs[len(vs) // 2][2]), 2)
        steps.append("rendition " + ", ".join(str(r["status"]) for r in rows))
        good = [r for r in rows if r["status"] == 200 and r["body"].lstrip().startswith("#EXTM3U")]
        if not good: return False, " > ".join(steps)
        media_text = good[0]["body"].lstrip()
    segs = [l.strip() for l in media_text.splitlines() if l.strip() and not l.startswith("#")]
    if not segs: return False, " > ".join(steps + ["no pictures listed"])
    seg_url, rows, trail = follow(urllib.parse.urljoin(media_url, segs[len(segs) // 2]), 2)   # a middle one, as the nightly check does: the newest may not be out yet
    steps.append("picture " + ", ".join(str(r["status"]) for r in rows))
    return all(r["status"] in (200, 206) for r in rows), " > ".join(steps)

chans = [c for c in ss.read_channels(open(os.path.join(HERE, "..", "libnan-tv.html"), encoding="utf-8").read()) if c["cat"] == "Other" or c["id"] in ("jordan-drama", "jordan-comedy")]
print("%d channels in Other" % len(chans))
res, looks = [], []
for c in chans:
    for k, u in enumerate(c["streams"]):
        try:
            p = ss.probe(u); tier = ss.tier_of(p) if p.get("ok") else 9
        except Exception as e:
            p, tier = {"why": ss._short(e)}, 9
        ok, said = chain(u)
        res.append({"id": c["id"], "source": k + 1, "url": u, "tier": tier, "height": p.get("height"), "cors": p.get("cors"), "why": p.get("why"), "australia": ok, "steps": said})
        looks.append(("%s-%d" % (c["id"], k + 1), u))
        print("%-16s source %d: from here tier %s %sp cors=%s %s | from Australia %s: %s" % (c["id"], k + 1, tier, p.get("height"), p.get("cors"), p.get("why") or "", "PLAYS" if ok else "NO", said), flush=True)
print("%d measurements asked of Globalping" % SPENT[0], flush=True)

# the same player as the app's web player (hls.js 1.7.5, with the step over a gap in front of the first picture)
PAGE = """<!doctype html><body style="margin:0;background:#000"><video id="v" muted autoplay playsinline style="width:1280px;height:720px;background:#000"></video>
<script src="https://cdn.jsdelivr.net/npm/hls.js@1.7.5/dist/hls.min.js"></script><script>
var ERR=[];
function start(u){ var v=document.getElementById('v'); var h=new Hls(); h.loadSource(u); h.attachMedia(v);
 h.on(Hls.Events.ERROR,function(e,d){ ERR.push((d.fatal?'FATAL ':'')+d.details); });
 h.on(Hls.Events.MANIFEST_PARSED,function(){ v.play().catch(function(){}); });
 setInterval(function(){ var b=v.buffered,t=v.currentTime,i; for(i=0;i<b.length;i++){ if(t>=b.start(i)-0.05&&t<b.end(i))return; if(b.start(i)>t&&b.start(i)-t<12&&b.end(i)-b.start(i)>1){ v.currentTime=b.start(i)+0.05; return; } } },700); }
</script></body>"""
LOOK = "https://battbox.github.io/Battbox/__look-for-test.html"
seen = {}
async def look(ctx, key, url):
    pg = await ctx.new_page()
    try:
        await pg.goto(LOOK)
        for _ in range(30):
            if await pg.evaluate("typeof Hls") != "undefined": break
            await pg.wait_for_timeout(500)
        await pg.evaluate("start(%s)" % json.dumps(url))
        t_first, st, t0 = None, [0, 0, 0, 0], time.time()
        for i in range(40):
            await pg.wait_for_timeout(1000)
            st = await pg.evaluate("(function(){var v=document.getElementById('v');return [v.currentTime,v.readyState,v.videoWidth,v.videoHeight];})()")
            if st[1] >= 3 and t_first is None: t_first = (time.time() - t0, st[0])
            if t_first is not None and st[0] - t_first[1] >= 4: break
        for k, wait in enumerate((0, 9000, 12000)):
            if wait: await pg.wait_for_timeout(wait)
            await pg.screenshot(path=os.path.join(OUT, "shots", "%s_%s.jpg" % (key, "abc"[k])), type="jpeg", quality=80)
        end = await pg.evaluate("(function(){var v=document.getElementById('v');return [v.currentTime,v.readyState,ERR.join(' | ')];})()")
        moved = end[0] - (t_first[1] if t_first else end[0])
        seen[key] = {"picture_after_s": round(t_first[0], 1) if t_first else None, "size": "%sx%s" % (st[2], st[3]), "advanced_s": round(moved, 1), "errors": end[2][:200]}
        if t_first and moved > 15:
            print("%-20s PLAYS: picture after %.1fs, %sx%s, ran on %.0fs %s" % (key, t_first[0], st[2], st[3], moved, ("(" + end[2][:120] + ")") if end[2] else ""), flush=True)
        else:
            print("%-20s DOES NOT PLAY: %s %s" % (key, st, end[2][:160]), flush=True)
    except Exception as e:
        print("%-20s could not be looked at: %s" % (key, str(e)[:160]), flush=True)
    finally:
        await pg.close()
async def look_all():
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome", args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"])
        ctx = await b.new_context(viewport={"width": 1280, "height": 720})
        async def blank(route): await route.fulfill(status=200, content_type="text/html; charset=utf-8", body=PAGE)
        await ctx.route(LOOK, blank)
        for i in range(0, len(looks), 4):
            await asyncio.gather(*[look(ctx, k, u) for k, u in looks[i:i + 4]])
        await b.close()
asyncio.run(look_all())
with open(os.path.join(OUT, "other.json"), "w", encoding="utf-8") as fh:
    json.dump({"streams": res, "chrome": seen}, fh, ensure_ascii=False, indent=1)

from PIL import Image, ImageDraw
rows = []
for key, url in looks:
    fs = [os.path.join(OUT, "shots", "%s_%s.jpg" % (key, k)) for k in "abc"]
    fs = [f for f in fs if os.path.exists(f)]
    if not fs: continue
    row = Image.new("RGB", (1600, 300), (20, 20, 20))
    for j, f in enumerate(fs[:3]):
        row.paste(Image.open(f).convert("RGB").resize((533, 300)), (533 * j, 0))
    d = ImageDraw.Draw(row); d.rectangle((0, 0, 150, 22), fill=(255, 200, 0)); d.text((6, 5), key, fill=(0, 0, 0))
    rows.append(row)
for i in range(0, len(rows), 6):
    sheet = Image.new("RGB", (1600, 300 * len(rows[i:i + 6])))
    for j, r in enumerate(rows[i:i + 6]): sheet.paste(r, (0, 300 * j))
    sheet.save(os.path.join(OUT, "sheet%02d.jpg" % (i // 6 + 1)), quality=80)
print("%d sheets" % ((len(rows) + 5) // 6))
