#!/usr/bin/env python3
"""Temporary (try-out branch only): which free channels does Shahid serve from its own servers, which stream is which,
and do they (and a short list of other channels) answer from Australia down to the picture itself?
Saves what it finds to OUT for reading afterwards."""
import asyncio, json, os, re, sys, time, urllib.request, urllib.error, urllib.parse
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import sync_streams as ss
OUT = sys.argv[1]
os.makedirs(os.path.join(OUT, "tx"), exist_ok=True)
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

# 1. Shahid's own list of live channels, as it gives it to a viewer in each of these countries
for country in ("AU", "AE", "LB", "EG"):
    rows, page = [], 0
    while page < 5:
        f = urllib.parse.quote(json.dumps({"pageNumber": page, "pageSize": 100, "productType": "LIVESTREAM", "productSubType": "LIVE_CHANNEL"}, separators=(",", ":")))
        s, b = get("https://api2.shahid.net/proxy/v2.1/product/filter?filter=%s&country=%s&language=en&Accept-Language=en" % (f, country))
        if s != 200:
            print("channel list", country, "->", s, b[:160]); break
        pl = json.loads(b).get("productList") or {}
        rows += pl.get("products") or []
        if not pl.get("hasMore"): break
        page += 1
    print("Shahid lists %d live channels for %s" % (len(rows), country))
    slim = [{"id": p.get("id"), "title": p.get("title"), "plans": [x.get("type") for x in p.get("pricingPlans") or []],
             "available": p.get("available"), "logo": p.get("logoTitleImage"), "thumb": p.get("thumbnailImage")} for p in rows]
    with open(os.path.join(OUT, "shahid_list_%s.json" % country), "w", encoding="utf-8") as fh:
        json.dump(slim, fh, ensure_ascii=False)

# 2. the numbered streams on Shahid's free-channel server
found = []
lowest = {}
for n in range(1, 41):
    url = "https://shd-amg-fast.edgenextcdn.net/tx%03d/playlist.m3u8" % n
    try:
        _, h, body, final = ss._get(url)
        text = ss._playlist_text(body)
    except Exception as e:
        print("tx%03d  %s" % (n, ss._short(e))); continue
    if not text:
        print("tx%03d  not a playlist" % n); continue
    vs = ss._variants(text)
    if vs:
        lowest[n] = urllib.parse.urljoin(final, sorted(vs)[0][2])
    found.append((n, url))
print("%d numbered streams exist" % len(found), flush=True)

# 3. from Australia: an http request made by a volunteer measuring point in the country (Globalping)
SPENT = [0]
def measure(url, country="AU", method="GET"):
    u = urllib.parse.urlsplit(url)
    req = {"method": method, "path": u.path, "headers": {"Origin": "https://battbox.github.io"}}
    if u.query: req["query"] = u.query
    SPENT[0] += 1
    s, b = get("https://api.globalping.io/v1/measurements", {"type": "http", "target": u.netloc.split(":")[0], "locations": [{"country": country, "limit": 1}],
               "measurementOptions": dict({"protocol": "HTTPS", "request": req}, **({"port": int(u.netloc.split(":")[1])} if ":" in u.netloc else {}))})
    if s not in (200, 202): return {"err": "%s %s" % (s, b[:120].decode("utf-8", "replace"))}
    mid = json.loads(b)["id"]
    js = {}
    for _ in range(30):
        time.sleep(1.5)
        s, b = get("https://api.globalping.io/v1/measurements/" + mid)
        try: js = json.loads(b)
        except Exception: continue
        if js.get("status") != "in-progress": break
    r = (js.get("results") or [{}])[0]
    x = r.get("result", {})
    return {"where": "%s %s (%s)" % (r.get("probe", {}).get("country"), r.get("probe", {}).get("city"), r.get("probe", {}).get("network")),
            "status": x.get("statusCode") or x.get("status"), "body": x.get("rawBody") or "", "headers": x.get("headers") or {}}

def chain(url, start_at_media=False):
    """playlist -> rendition -> a picture segment, all asked for from Australia. Returns a short verdict."""
    steps = []
    media_url = url
    if not start_at_media:
        m = measure(url)
        if m.get("err"): return "could not measure: " + m["err"]
        steps.append("playlist %s" % m["status"])
        text = m["body"].lstrip()
        if m["status"] != 200 or not text.startswith("#EXTM3U"):
            return "%s | %s" % (m.get("where"), " > ".join(steps))
        if "#EXT-X-STREAM-INF" in text:
            vs = ss._variants(text)
            if not vs: return "%s | %s > no renditions" % (m.get("where"), " > ".join(steps))
            vs.sort(key=lambda v: (v[1], v[0]))
            media_url = urllib.parse.urljoin(url, vs[0][2])
        else:
            media_url = None
            media_text = text
    if media_url:
        m = measure(media_url)
        if m.get("err"): return "could not measure: " + m["err"]
        steps.append("rendition %s" % m["status"])
        media_text = m["body"].lstrip()
        if m["status"] != 200 or not media_text.startswith("#EXTM3U"):
            return "%s | %s" % (m.get("where"), " > ".join(steps))
    segs = [l.strip() for l in media_text.splitlines() if l.strip() and not l.startswith("#")]
    if not segs: return "%s | %s > no segments listed" % (m.get("where"), " > ".join(steps))
    seg = urllib.parse.urljoin(media_url or url, segs[-1])
    m2 = measure(seg, method="HEAD")
    if m2.get("err"): return "could not measure: " + m2["err"]
    steps.append("picture %s" % m2["status"])
    return "%s | %s" % (m2.get("where"), " > ".join(steps))

au = {}
for n, url in found:
    au["tx%03d" % n] = chain(lowest[n], start_at_media=True) if n in lowest else chain(url)
    print("tx%03d from Australia: %s" % (n, au["tx%03d" % n]), flush=True)

# 4. a short list of other channels the app does not have yet: first from here, then from Australia
others = json.load(open(os.path.join(HERE, "candidates.json"), encoding="utf-8"))
res = []
for c in others:
    try:
        p = ss.probe(c["url"])
        tier = ss.tier_of(p) if p.get("ok") else 9
    except Exception as e:
        p, tier = {"ok": False, "why": ss._short(e)}, 9
    row = dict(c, tier=tier, height=p.get("height"), cors=p.get("cors"), why=p.get("why"))
    if tier <= 1 and SPENT[0] < 215:
        row["australia"] = chain(c["url"])
    res.append(row)
    print("%-26s tier %s %sp %s | Australia: %s" % (c["id"], tier, p.get("height"), p.get("why") or "", row.get("australia", "not asked")), flush=True)
with open(os.path.join(OUT, "australia.json"), "w", encoding="utf-8") as fh:
    json.dump({"tx": au, "others": res}, fh, ensure_ascii=False, indent=1)
print("%d measurements asked of Globalping" % SPENT[0], flush=True)

# 5. a look at each numbered stream, to read the channel's name off the screen
PAGE = """<!doctype html><body style="margin:0;background:#000"><video id="v" muted autoplay playsinline style="width:1280px;height:720px;background:#000"></video>
<script src="https://cdn.jsdelivr.net/npm/hls.js@1.7.5/dist/hls.min.js"></script><script>
function start(u){ var v=document.getElementById('v'); var h=new Hls({maxBufferLength:30}); h.loadSource(u); h.attachMedia(v);
 h.on(Hls.Events.MANIFEST_PARSED,function(){ var i,best=0; for(i=0;i<h.levels.length;i++){ if(h.levels[i].height<=720&&h.levels[i].height>=h.levels[best].height) best=i; } h.currentLevel=best; v.play().catch(function(){}); });
 setInterval(function(){ var b=v.buffered,t=v.currentTime,i; for(i=0;i<b.length;i++){ if(t>=b.start(i)-0.05&&t<b.end(i))return; if(b.start(i)>t&&b.start(i)-t<12&&b.end(i)-b.start(i)>1){ v.currentTime=b.start(i)+0.05; return; } } },700); }
</script></body>"""
LOOK = "https://battbox.github.io/Battbox/__look-for-test.html"
async def look(ctx, n, url):
    pg = await ctx.new_page()
    try:
        await pg.goto(LOOK)
        for _ in range(30):
            if await pg.evaluate("typeof Hls"):
                if await pg.evaluate("typeof Hls") != "undefined": break
            await pg.wait_for_timeout(500)
        await pg.evaluate("start(%s)" % json.dumps(url))
        t0, st = None, [0, 0, 0]
        for i in range(40):
            await pg.wait_for_timeout(1000)
            st = await pg.evaluate("(function(){var v=document.getElementById('v');return [v.currentTime,v.readyState,v.videoWidth];})()")
            if st[1] >= 3 and t0 is None: t0 = st[0]
            if t0 is not None and st[0] - t0 >= 3: break
        for k, wait in enumerate((0, 10000, 14000)):
            if wait: await pg.wait_for_timeout(wait)
            await pg.screenshot(path=os.path.join(OUT, "shots", "tx%03d_%s.jpg" % (n, "abc"[k])), type="jpeg", quality=80)
        print("tx%03d looked at (%s px wide, playing=%s)" % (n, st[2], t0 is not None), flush=True)
    except Exception as e:
        print("tx%03d could not be looked at: %s" % (n, str(e)[:160]), flush=True)
    finally:
        await pg.close()
async def look_all():
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome", args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"])
        ctx = await b.new_context(viewport={"width": 1280, "height": 720})
        async def blank(route): await route.fulfill(status=200, content_type="text/html; charset=utf-8", body=PAGE)
        await ctx.route(LOOK, blank)
        for i in range(0, len(found), 4):
            await asyncio.gather(*[look(ctx, n, u) for n, u in found[i:i + 4]])
        await b.close()
asyncio.run(look_all())

# one row per stream: first frame whole (640 wide), then the two top corners of the first and of the last frame at full size
from PIL import Image, ImageDraw
rows = []
for n, url in found:
    fa = os.path.join(OUT, "shots", "tx%03d_a.jpg" % n)
    if not os.path.exists(fa): continue
    a = Image.open(fa).convert("RGB")
    others_ = [Image.open(os.path.join(OUT, "shots", "tx%03d_%s.jpg" % (n, k))).convert("RGB") for k in "bc" if os.path.exists(os.path.join(OUT, "shots", "tx%03d_%s.jpg" % (n, k)))]
    row = Image.new("RGB", (1600, 360), (20, 20, 20))
    row.paste(a.resize((640, 360)), (0, 0))
    row.paste(a.crop((0, 0, 320, 180)), (640, 0)); row.paste(a.crop((960, 0, 1280, 180)), (640, 180))
    x = 960
    for o in others_[:2]:
        row.paste(o.crop((0, 0, 320, 180)), (x, 0)); row.paste(o.crop((960, 0, 1280, 180)), (x, 180)); x += 320
    d = ImageDraw.Draw(row)
    d.rectangle((0, 0, 60, 22), fill=(255, 200, 0)); d.text((6, 5), "tx%03d" % n, fill=(0, 0, 0))
    rows.append(row)
for i in range(0, len(rows), 5):
    sheet = Image.new("RGB", (1600, 360 * len(rows[i:i + 5])))
    for j, r in enumerate(rows[i:i + 5]):
        sheet.paste(r, (0, 360 * j))
    sheet.save(os.path.join(OUT, "sheet%02d.jpg" % (i // 5 + 1)), quality=78)
print("%d sheets" % ((len(rows) + 4) // 5))
