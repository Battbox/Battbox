#!/usr/bin/env python3
"""Temporary (try-out branch only): do the new channels' streams play the way the app loads them,
and does the public jmp2.uk address book still point at the same place?"""
import json, os, re, sys, urllib.request, urllib.error, urllib.parse
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import sync_streams as ss

with open(ss.HTML_FILE, encoding="utf-8") as f:
    channels = [c for c in ss.read_channels(f.read()) if c.get("stvp")]

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
opener = urllib.request.build_opener(NoRedirect)

def where(cid):
    url = "https://jmp2.uk/stvp-" + cid
    for _ in range(4):
        try:
            opener.open(urllib.request.Request(url, headers={"User-Agent": ss.USER_AGENT}), timeout=20)
            return url, "200"
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location")
            if e.code in (301, 302, 303, 307, 308) and loc:
                url = urllib.parse.urljoin(url, loc); continue
            return url, str(e.code)
        except Exception as e:
            return url, type(e).__name__
    return url, "loop"

ok = 0
for c in channels:
    u = c["streams"][0]
    p = ss.probe(u)
    tier = ss.tier_of(p)
    ok += bool(p["ok"])
    now, st = where(c["stvp"])
    same = now.split("?")[0] == u.split("?")[0]
    print("%-18s tier %s ok=%s cors=%s https=%s height=%s %sms %-28s | jmp2: %s %s" % (
        c["id"], tier, p["ok"], p["cors"], p["https"], p["height"], p["ms"], p["why"][:28], st,
        "same address" if same else "MOVED -> " + now.split("?")[0][:110]), flush=True)
print("%d of %d new streams play" % (ok, len(channels)))
