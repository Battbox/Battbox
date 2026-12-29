#!/usr/bin/env python3
"""Temporary (rehearsal branch only): saves a few extra answers beside the guide builder's own,
so the channel map can be checked against what the sources really return today."""
import base64, gzip, json, os, re, sys, time, urllib.request, urllib.parse, urllib.error, zlib
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")
ROOT = sys.argv[1]
X = os.path.join(ROOT, "extra"); os.makedirs(X, exist_ok=True)
def say(*a): print(*a, flush=True)
def get(url, headers=None, data=None, timeout=60):
    h = {"User-Agent": UA, "Accept": "*/*"}; h.update(headers or {})
    t = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h, data=data), timeout=timeout) as r:
            return r.status, r.read(), dict(r.headers), r.geturl(), time.time() - t
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:1000], dict(e.headers), url, time.time() - t
    except Exception as e:
        return 0, ("%s: %s" % (type(e).__name__, e)).encode(), {}, url, time.time() - t
def save(name, body, pack=False):
    if pack: name, body = name + ".gz", gzip.compress(body)
    with open(os.path.join(X, name), "wb") as f: f.write(body)

say("##### what the builder saved")
raw = os.path.join(ROOT, "raw")
for f in sorted(os.listdir(raw)) if os.path.isdir(raw) else []:
    say("  %-40s %9d bytes" % (f, os.path.getsize(os.path.join(raw, f))))

say("##### Shahid: its list of live channels")
for cc in ("SA", "EG"):
    for lang in ("en", "ar"):
        rows, page = [], 0
        while page < 5:
            f = urllib.parse.quote(json.dumps({"pageNumber": page, "pageSize": 100, "productType": "LIVESTREAM", "productSubType": "LIVE_CHANNEL"}, separators=(",", ":")))
            s, b, h, u, t = get("https://api2.shahid.net/proxy/v2.1/product/filter?filter=%s&country=%s&language=%s&Accept-Language=%s" % (f, cc, lang, lang))
            if s != 200: say("  list", cc, lang, "page", page, "->", s, b[:160]); break
            pl = (json.loads(b).get("productList") or {})
            rows += [{"id": str(p.get("id")), "title": p.get("title")} for p in pl.get("products") or []]
            if not pl.get("hasMore"): break
            page += 1
        say("  %s %s: %d channels" % (cc, lang, len(rows)))
        save("shahid_channels_%s_%s.json" % (cc, lang), json.dumps(rows, ensure_ascii=False).encode())
# one channel, one day, the way the public grabber asks: does that work when the batch does not?
day = time.strftime("%Y-%m-%d", time.gmtime())
for ids in ("387238", "387238,400917,387251"):
    s, b, h, u, t = get("https://api2.shahid.net/proxy/v2.1/shahid-epg-api/?csvChannelIds=%s&from=%sT00:00:00.000Z&to=%sT23:59:59.999Z&country=SA&language=en&Accept-Language=en" % (ids, day, day))
    try: info = [(str(c.get("channelId")), len(c.get("items") or [])) for c in json.loads(b).get("items") or []]
    except Exception: info = b[:200]
    say("  guide for", ids, "->", s, info)
    save("shahid_epg_%d.json" % ids.count(","), b)

say("##### sat.tv: does it honour the time zone it is asked for?")
form = urllib.parse.urlencode({"dateFiltre": day, "hoursFiltre": "0", "satLineup": "33", "satSatellite": "1", "userDateTime": str(int(time.time() * 1000)), "userTimezone": "Asia/Riyadh"}).encode()
s, b, h, u, t = get("https://www.sat.tv/wp-content/themes/twentytwenty-child/ajax_chaines.php", {"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", "Cookie": "pll_language=en"}, form, timeout=150)
say("  Riyadh page:", s, len(b), "bytes, %.1fs" % t)
if s == 200: save("sat_riyadh.html", b, True)

say("##### epgshare01: which files exist")
s, b, h, u, t = get("https://epgshare01.online/epgshare01/")
files = sorted(set(re.findall(r'href="(epg_ripper_[^"]+?\.xml\.gz)"', b.decode("utf-8", "replace"))))
say("  index:", s, len(files), "files:", " ".join(f[11:-7] for f in files))
save("share_index.html", b)
for tag in ("AE1", "LB1", "ARABIC1", "MENA1", "BEIN1"):
    if files and ("epg_ripper_%s.xml.gz" % tag) not in files: continue
    s, b, h, u, t = get("https://epgshare01.online/epgshare01/epg_ripper_%s.xml.gz" % tag, timeout=150)
    say("  %s -> %s %d bytes" % (tag, s, len(b)))
    if s == 200 and len(b) < 30_000_000: save("share_%s.xml.gz" % tag, b)

say("##### LG Channels: the line-up it gives the UAE and Australia")
for cc in ("AE", "AU"):
    s, b, h, u, t = get("https://api.lgchannels.com/api/v1.0/schedulelist", {"x-device-country": cc, "x-device-language": "en"})
    try: d = json.loads(zlib.decompress(base64.b64decode(b)))
    except Exception:
        try: d = json.loads(b)
        except Exception: say("  ", cc, s, len(b), b[:160]); continue
    chans = {}
    for g in d.get("categories") or []:
        for c in g.get("channels") or []:
            chans[c.get("channelId")] = {"n": c.get("channelNumber"), "name": c.get("channelName"), "genre": g.get("categoryName") or c.get("channelGenreName"),
                                         "url": c.get("mediaStaticUrl"), "on": [p.get("programTitle") for p in (c.get("programs") or [])[:3]]}
    say("  %s: %s, %d channels" % (cc, s, len(chans)))
    save("lg_%s.json" % cc, json.dumps(chans, ensure_ascii=False, indent=0).encode())

say("##### Samsung TV Plus: do its Arabic channels' streams answer from here?")
s, b, h, u, t = get("https://raw.githubusercontent.com/matthuisman/i.mjh.nz/master/SamsungTVPlus/.channels.json.gz", timeout=90)
S = json.loads(gzip.decompress(b))
TV = S["headers"]["user-agent"]
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
opener = urllib.request.build_opener(NoRedirect)
def resolve(cid):
    url = "https://jmp2.uk/" + S["slug"].format(id=cid)
    for _ in range(5):
        try:
            r = opener.open(urllib.request.Request(url, headers={"User-Agent": TV}), timeout=30)
            return url, r.status
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location")
            if e.code in (301, 302, 303, 307, 308) and loc: url = urllib.parse.urljoin(url, loc); continue
            return url, e.code
        except Exception as e: return url, 0
    return url, -1
AR = re.compile(r"[\u0600-\u06FF]")
out = {}
for cid, c in sorted(S["regions"]["ae"]["channels"].items(), key=lambda kv: kv[1].get("chno", 0)):
    if not (AR.search(c["name"]) or c["name"] in ("Al Jazeera",)): continue
    url, st = resolve(cid)
    s2, b2, h2, u2, t2 = get(url, {"Origin": "https://battbox.github.io"}, timeout=30)
    ok = s2 == 200 and b2[:7] == b"#EXTM3U"
    out[cid] = {"name": c["name"], "chno": c.get("chno"), "url": url, "tv": st, "web": s2, "playlist": ok, "cors": h2.get("Access-Control-Allow-Origin") or h2.get("access-control-allow-origin")}
    say("  %-5s %-16s tv:%s web:%s playlist:%s cors:%s  %s" % (c.get("chno"), c["name"], st, s2, ok, out[cid]["cors"], re.sub(r"\?.*", "", url)[:110]))
save("samsung_ae.json", json.dumps(out, ensure_ascii=False, indent=1).encode())
say("done")
