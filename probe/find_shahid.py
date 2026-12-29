#!/usr/bin/env python3
"""Temporary (try-out branch only): which free channels does Shahid serve from its own servers, which stream is which,
and do they answer from Australia? Saves what it finds to OUT for reading afterwards."""
import asyncio, json, os, re, sys, time, urllib.request, urllib.error, urllib.parse
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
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

# 1. Shahid's own list of live channels, with everything it says about each
for lang in ("en", "ar"):
    rows, page = [], 0
    while page < 5:
        f = urllib.parse.quote(json.dumps({"pageNumber": page, "pageSize": 100, "productType": "LIVESTREAM", "productSubType": "LIVE_CHANNEL"}, separators=(",", ":")))
        s, b = get("https://api2.shahid.net/proxy/v2.1/product/filter?filter=%s&country=SA&language=%s&Accept-Language=%s" % (f, lang, lang))
        if s != 200:
            print("channel list", lang, "->", s, b[:120]); break
        pl = json.loads(b).get("productList") or {}
        rows += pl.get("products") or []
        if not pl.get("hasMore"): break
        page += 1
    print("Shahid lists %d live channels (%s)" % (len(rows), lang))
    with open(os.path.join(OUT, "shahid_products_%s.json" % lang), "w", encoding="utf-8") as fh:
        json.dump(rows, fh, ensure_ascii=False)
    if lang == "en":
        ids = [str(p.get("id")) for p in rows]
# 2. what each of them is showing today
day = time.strftime("%Y-%m-%d", time.gmtime())
epg = []
for i in range(0, len(ids), 12):
    s, b = get("https://api2.shahid.net/proxy/v2.1/shahid-epg-api/?csvChannelIds=%s&from=%sT00:00:00.000Z&to=%sT23:59:59.999Z&country=SA&language=en&Accept-Language=en" % (",".join(ids[i:i + 12]), day, day))
    if s == 200:
        epg += json.loads(b).get("items") or []
with open(os.path.join(OUT, "shahid_epg_en.json"), "w", encoding="utf-8") as fh:
    json.dump(epg, fh, ensure_ascii=False)
print("guide rows for %d channels" % len(epg))

# 3. the numbered streams on Shahid's free-channel server
found = []
for n in range(1, 71):
    url = "https://shd-amg-fast.edgenextcdn.net/tx%03d/playlist.m3u8" % n
    try:
        _, h, body, final = ss._get(url)
        text = ss._playlist_text(body)
    except Exception as e:
        print("tx%03d  %s" % (n, ss._short(e))); continue
    if not text:
        print("tx%03d  not a playlist" % n); continue
    vs = ss._variants(text)
    media = ""
    if vs:
        try:
            _, vh, vbody, vfinal = ss._get(urllib.parse.urljoin(final, sorted(vs)[0][2]))
            media = ss._playlist_text(vbody) or ""
        except Exception as e:
            media = "FAILED " + ss._short(e)
    with open(os.path.join(OUT, "tx", "tx%03d.txt" % n), "w", encoding="utf-8") as fh:
        fh.write(text + "\n=====\n" + "\n".join(media.splitlines()[:60]))
    found.append((n, url))
    print("tx%03d  ok  heights=%s cors=%s" % (n, sorted({v[0] for v in vs}), h.get("Access-Control-Allow-Origin")), flush=True)
print("%d numbered streams exist" % len(found))

# 4. does each answer from Australia? (one probe in Sydney, the playlist only)
def measure(url, country):
    u = urllib.parse.urlsplit(url)
    s, b = get("https://api.globalping.io/v1/measurements", {"type": "http", "target": u.netloc, "locations": [{"country": country, "limit": 1}],
               "measurementOptions": {"protocol": "HTTPS", "request": {"method": "GET", "path": u.path, "headers": {"Origin": "https://battbox.github.io"}}}})
    if s not in (200, 202): return "ERR %s %s" % (s, b[:80])
    mid = json.loads(b)["id"]
    for _ in range(30):
        time.sleep(1.5)
        s, b = get("https://api.globalping.io/v1/measurements/" + mid)
        js = json.loads(b)
        if js.get("status") != "in-progress": break
    r = (js.get("results") or [{}])[0]
    x = r.get("result", {})
    return "%s %s -> %s%s" % (r.get("probe", {}).get("country"), r.get("probe", {}).get("city"), x.get("statusCode") or x.get("status"), " playlist" if (x.get("rawBody") or "").lstrip().startswith("#EXTM3U") else "")
au = {}
for n, url in found:
    au[n] = measure(url, "AU")
    print("tx%03d from Australia: %s" % (n, au[n]), flush=True)
with open(os.path.join(OUT, "australia.json"), "w") as fh:
    json.dump(au, fh)

# 5. a look at each one, to read the channel's name off the screen
PAGE = """<body style="margin:0;background:#000"><video id="v" muted autoplay playsinline style="width:1280px;height:720px;background:#000"></video>
<script src="https://cdn.jsdelivr.net/npm/hls.js@1.7.5/dist/hls.min.js"></script><script>
function start(u){ var v=document.getElementById('v'); var h=new Hls({maxBufferLength:12}); h.loadSource(u); h.attachMedia(v);
 h.on(Hls.Events.MANIFEST_PARSED,function(){ h.startLevel=h.levels.length-1; v.play().catch(function(){}); });
 setInterval(function(){ var b=v.buffered,t=v.currentTime,i; for(i=0;i<b.length;i++){ if(t>=b.start(i)-0.05&&t<b.end(i))return; if(b.start(i)>t&&b.start(i)-t<12&&b.end(i)-b.start(i)>1){ v.currentTime=b.start(i)+0.05; return; } } },700); }
</script></body>"""
async def look(browser, n, url):
    pg = await browser.new_page(viewport={"width": 1280, "height": 720})
    try:
        await pg.goto("https://battbox.github.io/Battbox/404-blank-for-test")
        await pg.set_content(PAGE)
        await pg.wait_for_function("window.Hls", timeout=15000)
        await pg.evaluate("start(%s)" % json.dumps(url))
        t0 = None
        for i in range(30):
            await pg.wait_for_timeout(1000)
            st = await pg.evaluate("(function(){var v=document.getElementById('v');return [v.currentTime,v.readyState,v.videoWidth];})()")
            if st[1] >= 3 and t0 is None: t0 = st[0]
            if t0 is not None and st[0] - t0 >= 3: break
        await pg.screenshot(path=os.path.join(OUT, "shots", "tx%03d_a.jpg" % n), type="jpeg", quality=72)
        await pg.wait_for_timeout(9000)
        await pg.screenshot(path=os.path.join(OUT, "shots", "tx%03d_b.jpg" % n), type="jpeg", quality=72)
        print("tx%03d looked at (%s px wide)" % (n, st[2]), flush=True)
    except Exception as e:
        print("tx%03d could not be looked at: %s" % (n, str(e)[:100]), flush=True)
    finally:
        await pg.close()
async def look_all():
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome", args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"])
        for i in range(0, len(found), 5):
            await asyncio.gather(*[look(b, n, u) for n, u in found[i:i + 5]])
        await b.close()
asyncio.run(look_all())

# one sheet per few channels: the whole picture small, and its two top corners full size (where channel names sit)
from PIL import Image, ImageDraw
rows = []
for n, url in found:
    for part in "ab":
        f = os.path.join(OUT, "shots", "tx%03d_%s.jpg" % (n, part))
        if not os.path.exists(f): continue
        im = Image.open(f).convert("RGB")
        row = Image.new("RGB", (480 + 400 + 400, 270), (20, 20, 20))
        row.paste(im.resize((480, 270)), (0, 0))
        row.paste(im.crop((0, 0, 400, 270)), (480, 0))
        row.paste(im.crop((880, 0, 1280, 270)), (880, 0))
        d = ImageDraw.Draw(row)
        d.rectangle((0, 0, 92, 22), fill=(255, 200, 0)); d.text((6, 5), "tx%03d %s" % (n, part), fill=(0, 0, 0))
        rows.append(row)
for i in range(0, len(rows), 6):
    sheet = Image.new("RGB", (1280, 270 * len(rows[i:i + 6])))
    for j, r in enumerate(rows[i:i + 6]):
        sheet.paste(r, (0, 270 * j))
    sheet.save(os.path.join(OUT, "sheet%02d.jpg" % (i // 6 + 1)), quality=70)
print("%d sheets" % ((len(rows) + 5) // 6))
