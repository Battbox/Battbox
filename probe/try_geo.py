#!/usr/bin/env python3
"""Temporary (try-out branch only): do the new channels answer from Australia?
Asks Globalping (jsDelivr's public measurement network) to fetch each stream's playlist from probes in
Australia and, for comparison, the United States, then follows one Australian answer down to a video segment."""
import json, os, re, sys, time, urllib.request, urllib.error, urllib.parse
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import sync_streams as ss
API = "https://api.globalping.io/v1/measurements"
CONTROLS = ("zee-alwan", "bab-al-hara", "alarabiya", "mbc1", "lbc-sat")
with open(ss.HTML_FILE, encoding="utf-8") as f:
    channels = [c for c in ss.read_channels(f.read()) if c.get("stvp") or c["id"] in CONTROLS]

def call(url, data=None):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data else None,
                                 headers={"Content-Type": "application/json", "User-Agent": "LibnanTV-check/1.0 (+https://github.com/Battbox/Battbox)"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"{}"), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}"), dict(e.headers)

def measure(url, country, limit, method="GET"):
    u = urllib.parse.urlsplit(url)
    request = {"method": method, "path": u.path, "headers": {"Origin": "https://battbox.github.io"}}
    if u.query:
        request["query"] = u.query
    body = {"type": "http", "target": u.netloc, "locations": [{"country": country, "limit": limit}],
            "measurementOptions": {"protocol": "HTTPS", "request": request}}
    st, js, hd = call(API, body)
    if st not in (200, 202):
        return [{"err": "%s %s" % (st, json.dumps(js)[:160])}]
    mid = js["id"]
    for _ in range(30):
        time.sleep(1.5)
        st, js, hd = call(API + "/" + mid)
        if js.get("status") and js["status"] != "in-progress":
            break
    out = []
    for r in js.get("results", []):
        p, x = r.get("probe", {}), r.get("result", {})
        out.append({"where": "%s %s (%s)" % (p.get("country"), p.get("city"), (p.get("network") or "")[:22]), "code": x.get("statusCode"), "status": x.get("status"),
                    "body": x.get("rawBody") or "", "acao": (x.get("headers") or {}).get("access-control-allow-origin"),
                    "via": ((x.get("headers") or {}).get("x-cache") or (x.get("headers") or {}).get("server") or "")[:28], "raw": (x.get("rawOutput") or "")[:120].replace("\n", " ")})
    return out

def show(r):
    if "err" in r: return "ERR " + r["err"]
    ok = (r["body"] or "").lstrip().startswith("#EXTM3U")
    return "%s -> %s%s" % (r["where"], r["code"] if r["code"] else r["status"] + " " + r["raw"], " playlist" if ok else "")

FAST = "https://shd-amg-fast.edgenextcdn.net/tx%s/playlist.m3u8"
ZEE = "https://amg01117-amg01117c7-amgplt0643.playout.now3.amagi.tv/ts-eu-w1-n2/playlist/amg01117-amg01117c7-amgplt0643/playlist.m3u8"
byid = {c["id"]: c for c in channels}
tests = [("control " + i, byid[i]["streams"][0]) for i in CONTROLS if i in byid]
tests += [("Zee Aflam (catalogue address)", ZEE)]
tests += [("Shahid free %s tx%s" % (n, t), FAST % t) for t, n in (("001", "Aflam"), ("002", "Tarab"), ("004", "Rabeh Saqer"), ("008", "Maraya"), ("010", "Bab Al Hara"),
                                                           ("011", "Movies Action"), ("012", "Movies Thriller"), ("019", "Majid Al Mohandis"), ("029", "Fairuz"))]
for name, url in tests:
    au = measure(url, "AU", 2)
    print("%-34s %s" % (name, urllib.parse.urlsplit(url).netloc[:56]), flush=True)
    for r in au:
        print("      " + show(r), flush=True)
    good = next((r for r in au if "err" not in r and (r["body"] or "").lstrip().startswith("#EXTM3U")), None)
    if good:
        var = next((l.strip() for l in good["body"].splitlines() if l.strip() and not l.startswith("#")), "")
        vurl = urllib.parse.urljoin(url, var)
        v = measure(vurl, "AU", 1)
        vr = v[0] if v else {"err": "no answer"}
        line = "      rendition from AU: " + show(vr)
        if "err" not in vr and (vr["body"] or "").lstrip().startswith("#EXTM3U"):
            segs = [l.strip() for l in vr["body"].splitlines() if l.strip() and not l.startswith("#")]
            if segs:
                sg = measure(urllib.parse.urljoin(vurl, segs[len(segs) // 2]), "AU", 1, method="HEAD")
                line += " | segment from AU: " + (show(sg[0]) if sg else "no answer")
        print(line, flush=True)
print("--- where do the blocked ones answer?")
for cid in ("al-zaeem", "sold-out"):
    for country in ("AE", "SA", "EG", "LB", "GB", "DE", "NZ", "SG", "CA"):
        r = measure(byid[cid]["streams"][0], country, 1)
        print("%-10s %s" % (cid, show(r[0]) if r else country + " no probe"), flush=True)
