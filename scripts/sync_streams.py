#!/usr/bin/env python3
"""
sync_streams.py — nightly stream refresh for Libnan TV
======================================================

The channel list lives inside libnan-tv.html as a strict-JSON array between
two marker comments:

    /* CHANNELS:BEGIN ... */
    var CH = [ {...}, {...} ];
    /* CHANNELS:END */

That block is the single source of truth. Each channel carries its own
catalogue IDs in "src", so there is no second mapping table to drift out of
step with the app. Two public catalogues are read, and an ID is looked up in
both (they mostly share IDs; where they differ, list both in "src"):

    iptv-org   https://github.com/iptv-org/iptv        (streams.json)
    Free-TV    https://github.com/Free-TV/IPTV         (playlist.m3u8)

    "src": ["AlJadeed.lb"]            any feed of that channel
    "src": ["France24.fr@Arabic"]     only the Arabic feed

A channel may also carry "pin": [url, ...] — sources known to work where the
family actually watches. Pinned sources always stay first, in the order given,
whatever the test result here: the test runs on a GitHub server in another
country, and some streams are only reachable from particular regions.

What a run does, per channel
----------------------------
1. Collect candidates: the streams either catalogue lists for exactly those
   IDs, plus whatever URLs the channel already has.
2. Throw out anything that cannot belong here:
     - URLs the catalogue lists under a DIFFERENT channel (wrong content)
     - URLs that need a custom Referer / User-Agent (a browser cannot send them)
     - URLs with ad macros or unsafe characters
3. Probe every remaining URL the way the app would load it: fetch the
   playlist with the app's Origin, follow it to a media playlist, then fetch
   a real video segment. Records HTTPS, CORS, resolution.
4. Order the sources best-first and write them back:
     tier 0  plays everywhere      (https + CORS)
     tier 1  plays in the TV app   (http + CORS — blocked on the https site)
     tier 2  native player only    (no CORS headers, or the server refuses our
                                    Origin: hls.js cannot load it, but the
                                    device's own HLS player can — Android /
                                    Fire TV, iPhone, recent Chrome. The app
                                    falls back to it automatically.)
     tier 3  did not answer        (kept as a last resort: may be geo-blocked
                                    from the GitHub runner but fine at home)
   "ok" on each channel = how many sources answered (tiers 0-2).

There is deliberately NO fuzzy title matching. The previous version guessed
by title and quietly put other broadcasters' feeds on our tiles (TVRI
Indonesia on Aliman TV, Telelima Peru on Tele Liban, CBC Canada on CBC Egypt,
beIN on Dubai Sport ...). A channel with no catalogue match now simply keeps
its existing URLs and is flagged in the report.

Safety
------
The file is parsed as JSON, rewritten, re-parsed and compared before anything
is saved. If any check fails the script exits non-zero WITHOUT writing, so a
broken page can never be committed. Writes are atomic (temp file + rename).
"""

import json
import os
import re
import sys
import time
import http.client
import urllib.error
import urllib.parse
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor

HTML_FILE = os.environ.get("HTML_FILE", "libnan-tv.html")
REPORT_FILE = os.environ.get("REPORT_FILE", "STREAMS_REPORT.md")
STREAMS_JSON = os.environ.get("STREAMS_JSON", "streams.json")
CHANNELS_JSON = os.environ.get("CHANNELS_JSON", "channels.json")
FREETV_M3U = os.environ.get("FREETV_M3U", "freetv.m3u8")      # optional second catalogue
VALIDATE = os.environ.get("VALIDATE_STREAMS", "true").lower() == "true"
DRY_RUN = os.environ.get("DRY_RUN", "false").lower() == "true"

# The page the app is served from. Probes send this as Origin/Referer so the
# CORS answer we record is the one the real app will get.
APP_ORIGIN = os.environ.get("APP_ORIGIN", "https://battbox.github.io")
USER_AGENT = ("Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

MAX_SOURCES = 6          # sources kept per channel
MAX_NO_CORS = 2          # of which at most this many without CORS
MAX_UNVERIFIED = 2       # last-resort sources kept when others work
MAX_UNVERIFIED_ONLY = 5  # ... and when nothing at all could be verified
PROBE_TIMEOUT = 9        # seconds per request
PROBE_WORKERS = 32
MIN_OUTPUT_RATIO = 0.8   # abort if the page shrinks below this share of its size

BEGIN_MARK = "/* CHANNELS:BEGIN"
END_MARK = "/* CHANNELS:END */"
VAR_DECL = "var CH = "

_URL_FORBIDDEN_CHARS = set('[]{}"\'`<>\\ \t\r\n')
_URL_BAD_SIGNATURES = (
    "[ads", "av_apppkgname", "cachebuster", "[cache", "[timestamp",
    "[player", "%5b", "%5d", "vast", "gdpr_consent", "us_privacy",
)
_AD_MACRO_SIGNATURES = ("AV_APPPKGNAME", "[ADS", "CACHEBUSTER", "content_livestream")


# ════════════════════════════════════════════════════════════════════
# URL hygiene
# ════════════════════════════════════════════════════════════════════
def url_is_safe(url):
    """Accept only clean, embeddable HLS URLs."""
    if not url or not isinstance(url, str):
        return False
    if len(url) > 500:
        return False
    low = url.lower()
    if not low.startswith(("http://", "https://")):
        return False
    if ".m3u8" not in low:
        return False
    if any(c in _URL_FORBIDDEN_CHARS for c in url):
        return False
    if any(sig in low for sig in _URL_BAD_SIGNATURES):
        return False
    return True


# ════════════════════════════════════════════════════════════════════
# Channel block <-> HTML
# ════════════════════════════════════════════════════════════════════
class BlockError(Exception):
    pass


def locate_block(html):
    """Return (json_start, json_end) of the array text inside the markers."""
    b = html.find(BEGIN_MARK)
    if b == -1:
        raise BlockError("CHANNELS:BEGIN marker not found")
    e = html.find(END_MARK, b)
    if e == -1:
        raise BlockError("CHANNELS:END marker not found")
    v = html.find(VAR_DECL, b)
    if v == -1 or v > e:
        raise BlockError("'var CH = ' not found between the markers")
    start = v + len(VAR_DECL)
    end = html.rfind("];", start, e)
    if end == -1:
        raise BlockError("closing '];' of the channel array not found")
    return start, end + 1   # include the ']'


def read_channels(html):
    start, end = locate_block(html)
    try:
        data = json.loads(html[start:end])
    except ValueError as ex:
        raise BlockError("channel block is not valid JSON: %s" % ex)
    if not isinstance(data, list) or not data:
        raise BlockError("channel block is empty")
    seen = set()
    for c in data:
        if not isinstance(c, dict) or not c.get("id") or not c.get("name"):
            raise BlockError("a channel is missing id/name")
        if c["id"] in seen:
            raise BlockError("duplicate channel id: %s" % c["id"])
        seen.add(c["id"])
        if not isinstance(c.get("streams"), list):
            raise BlockError("channel %s has no streams list" % c["id"])
    return data


def _js(value):
    """JSON text that is also safe inside an inline <script>."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def dump_channels(channels):
    """One channel per block, one URL per line — keeps nightly diffs readable."""
    out = []
    for c in channels:
        meta = {k: v for k, v in c.items() if k != "streams"}
        head = _js(meta)[:-1]                       # drop the closing brace
        urls = c.get("streams") or []
        if urls:
            body = ',\n "streams":[\n  ' + ",\n  ".join(_js(u) for u in urls) + "\n ]}"
        else:
            body = ',\n "streams":[]}'
        out.append(head + body)
    return "[\n" + ",\n".join(out) + "\n]"


def write_channels(html, channels):
    start, end = locate_block(html)
    return html[:start] + dump_channels(channels) + html[end:]


def integrity_problems(new_html, intended, original_html):
    """Reasons the rewritten page must not be saved (empty list = safe)."""
    problems = []
    if not new_html.rstrip().endswith("</html>"):
        problems.append("file does not end with </html> (truncated?)")
    if new_html.count("</script>") != original_html.count("</script>"):
        problems.append("number of </script> tags changed")
    for sig in _AD_MACRO_SIGNATURES:
        if sig in new_html:
            problems.append("ad-macro signature present: " + sig)
    if len(new_html) < len(original_html) * MIN_OUTPUT_RATIO:
        problems.append("output shrank too much (%d -> %d chars)" % (len(original_html), len(new_html)))
    try:
        back = read_channels(new_html)
    except BlockError as ex:
        problems.append("rewritten block does not parse: %s" % ex)
        return problems
    if back != intended:
        problems.append("rewritten block does not round-trip to the intended data")
    try:
        before = read_channels(original_html)
    except BlockError:
        before = []
    if before:
        if [c["id"] for c in before] != [c["id"] for c in back]:
            problems.append("channel list changed (ids/order) — the sync must only touch streams")
        had = {c["id"] for c in before if c["streams"]}
        emptied = [c["id"] for c in back if c["id"] in had and not c["streams"]]
        if emptied:
            problems.append("channels would lose every stream: " + ", ".join(emptied))
        s0, e0 = locate_block(original_html)
        s1, e1 = locate_block(new_html)
        if original_html[:s0] != new_html[:s1] or original_html[e0:] != new_html[e1:]:
            problems.append("content outside the channel block changed")
    for c in back:
        for u in c["streams"]:
            if not url_is_safe(u):
                problems.append("unsafe URL in %s: %s" % (c["id"], u[:80]))
    return problems


# ════════════════════════════════════════════════════════════════════
# iptv-org catalogue
# ════════════════════════════════════════════════════════════════════
class Catalogue:
    def __init__(self):
        self.by_key = {}        # "Id" and "Id@Feed" -> [entry]
        self.owner = {}         # url -> set of keys ("Id", "Id@Feed")
        self.locked = set()     # urls needing Referer / User-Agent
        self.channel_ids = None  # set of known channel ids (None = unknown)
        self.total = 0

    @staticmethod
    def _height(q):
        m = re.match(r"(\d{3,4})", q or "")
        return int(m.group(1)) if m else 0

    def load(self, streams_path, channels_path=None):
        with open(streams_path, encoding="utf-8") as f:
            streams = json.load(f)
        self.total = len(streams)
        for s in streams:
            url = s.get("url") or ""
            ch = s.get("channel")
            if not ch:
                continue
            keys = {ch}
            if s.get("feed"):
                keys.add("%s@%s" % (ch, s["feed"]))
            self.owner.setdefault(url, set()).update(keys)
            if s.get("referrer") or s.get("user_agent"):
                self.locked.add(url)
                continue
            if not url_is_safe(url):
                continue
            labels = s.get("labels")
            if labels is None:                      # older API used a single "label"
                labels = [s["label"]] if s.get("label") else []
            labels = [str(x).lower() for x in labels]
            entry = {
                "url": url,
                "height": self._height(s.get("quality")),
                "geo": any("geo" in x for x in labels),
                "part_time": any("24/7" in x for x in labels),
            }
            for k in keys:
                self.by_key.setdefault(k, []).append(entry)
        if channels_path and os.path.exists(channels_path):
            try:
                with open(channels_path, encoding="utf-8") as f:
                    self.channel_ids = {c["id"] for c in json.load(f)}
            except Exception:
                self.channel_ids = None
        return self

    def load_m3u(self, path):
        """Second catalogue: an M3U playlist whose entries carry tvg-id
        (Free-TV/IPTV). Returns how many usable entries it added."""
        if not path or not os.path.exists(path):
            return 0
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = [x.strip() for x in f]
        added, info = 0, None
        for line in lines:
            if line.startswith("#EXTINF"):
                m = re.search(r'tvg-id="([^"]*)"', line)
                info = (m.group(1).strip() if m else "", line.rsplit(",", 1)[-1])
            elif line and not line.startswith("#") and info is not None:
                cid, name = info
                info = None
                if not cid:
                    continue
                self.owner.setdefault(line, set()).add(cid)
                if self.channel_ids is not None:
                    self.channel_ids.add(cid)
                if not url_is_safe(line):
                    continue                          # YouTube links, DASH, ad-tagged URLs
                known = self.by_key.setdefault(cid, [])
                if any(e["url"] == line for e in known):
                    continue
                known.append({"url": line, "height": 0,
                              "geo": "\u24bc" in name,      # Free-TV marks geo-blocked entries with a circled G
                              "part_time": False})
                added += 1
        self.total += added
        return added


def plan_channel(ch, cat):
    """Decide which URLs are candidates for a channel.

    Returns (candidates, purged, unknown_src) where candidates is an ordered
    list of dicts {url, listed, geo, height} — existing URLs first (so equal
    sources keep last night's order), then new catalogue URLs.
    """
    srcs = [s for s in (ch.get("src") or []) if isinstance(s, str)]
    own = set(srcs)
    unknown_src = []
    if cat.channel_ids is not None:
        unknown_src = [s for s in srcs if s.split("@")[0] not in cat.channel_ids]

    listed = {}
    for s in srcs:
        for e in cat.by_key.get(s, []):
            listed.setdefault(e["url"], e)

    pins = [u for u in (ch.get("pin") or []) if isinstance(u, str) and url_is_safe(u)]
    candidates, purged, seen = [], [], set()
    for u in pins + list(ch.get("streams") or []):
        if u in seen:
            continue
        seen.add(u)
        if u in pins:
            e = listed.get(u)
            candidates.append({"url": u, "listed": bool(e), "new": False, "pinned": True,
                               "geo": bool(e and e["geo"]), "height": e["height"] if e else 0})
            continue
        if not url_is_safe(u):
            purged.append((u, "unsafe URL"))
            continue
        if u in cat.locked:
            purged.append((u, "needs a custom Referer/User-Agent"))
            continue
        owners = cat.owner.get(u)
        if owners and not (owners & own) and not unknown_src:
            names = sorted(o for o in owners if "@" not in o) or sorted(owners)
            purged.append((u, "catalogue lists it under " + ", ".join(names)))
            continue
        e = listed.get(u)
        candidates.append({"url": u, "listed": bool(e), "new": False, "pinned": False,
                           "geo": bool(e and e["geo"]), "height": e["height"] if e else 0})
    for u, e in listed.items():
        if u in seen:
            continue
        seen.add(u)
        candidates.append({"url": u, "listed": True, "new": True, "pinned": False,
                           "geo": e["geo"], "height": e["height"]})
    return candidates, purged, unknown_src


# ════════════════════════════════════════════════════════════════════
# Probing
# ════════════════════════════════════════════════════════════════════
def _get_once(url, byte_range, limit, with_origin):
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    if with_origin:
        # What hls.js sends from the app. No Referer: the page sets
        # <meta name="referrer" content="no-referrer">.
        headers["Origin"] = APP_ORIGIN
    if byte_range:
        headers["Range"] = "bytes=%d-%d" % byte_range
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=PROBE_TIMEOUT) as resp:
        body = resp.read(limit)
        if body[:2] == b"\x1f\x8b":                 # some servers gzip regardless
            try:                                     # (tolerates a truncated read)
                body = zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(body)
            except Exception:
                pass
        return resp.status, resp.headers, body, resp.geturl()


def _transient(ex):
    if isinstance(ex, urllib.error.HTTPError):
        return ex.code in (429, 500, 502, 503, 504)
    return isinstance(ex, (TimeoutError, http.client.HTTPException, ConnectionError, urllib.error.URLError, OSError))


def _get(url, byte_range=None, limit=262144, with_origin=True):
    """GET with one retry on hiccups (timeouts, resets, 5xx)."""
    try:
        return _get_once(url, byte_range, limit, with_origin)
    except Exception as ex:
        if not _transient(ex):
            raise
        time.sleep(0.5)
        return _get_once(url, byte_range, limit, with_origin)


def _cors_ok(headers):
    acao = (headers.get("Access-Control-Allow-Origin") or "").strip()
    return acao == "*" or acao == APP_ORIGIN


def _playlist_text(body):
    text = body.decode("utf-8", "replace").lstrip("\ufeff \t\r\n")
    return text if text.startswith("#EXTM3U") else None


def _has_drm(text):
    for line in text.splitlines():
        if line.startswith(("#EXT-X-KEY", "#EXT-X-SESSION-KEY")):
            up = line.upper()
            if "METHOD=NONE" in up or "METHOD=AES-128" in up:
                continue
            return True
    return False


def _variants(text):
    """[(height, bandwidth, uri)] from a master playlist."""
    out, pending = [], None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("#EXT-X-STREAM-INF"):
            h = re.search(r"RESOLUTION=\d+x(\d+)", line)
            b = re.search(r"[^-]BANDWIDTH=(\d+)", line) or re.search(r"BANDWIDTH=(\d+)", line)
            pending = (int(h.group(1)) if h else 0, int(b.group(1)) if b else 0)
        elif pending and line and not line.startswith("#"):
            out.append((pending[0], pending[1], line))
            pending = None
    return out


def _test_segment(text):
    """A segment from the middle of the playlist: the newest one is sometimes
    announced before it exists, the oldest may have just expired."""
    segs, expect = [], False
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("#EXTINF"):
            expect = True
        elif expect and line and not line.startswith("#"):
            segs.append(line)
            expect = False
    return segs[len(segs) // 2] if segs else None


def _short(ex):
    if isinstance(ex, urllib.error.HTTPError):
        return "HTTP %d" % ex.code
    if isinstance(ex, urllib.error.URLError):
        return ("%s" % ex.reason)[:60]
    name = type(ex).__name__
    return "timeout" if "imeout" in name else name[:40]


def probe(url):
    """Load a stream the way the app would: playlist -> rendition -> segment.

    First as hls.js does (with our Origin). If the server refuses that with
    401/403, once more as a native player does (no Origin): such a source is
    "origin-locked" — unusable for hls.js, fine for the device's own player.
    """
    r = {"ok": False, "why": "", "https": url.lower().startswith("https://"),
         "cors": False, "height": 0, "abr": False, "ms": 0, "locked": False}
    t0 = time.time()
    origin = True
    try:
        _, hdrs, body, final = _get(url)
    except Exception as ex:
        if isinstance(ex, urllib.error.HTTPError) and ex.code in (401, 403):
            try:
                _, hdrs, body, final = _get(url, with_origin=False)
                origin = False
            except Exception as ex2:
                r["why"] = _short(ex2) + " (with and without our Origin)"
                return r
        else:
            r["why"] = _short(ex)
            return r
    r["ms"] = int((time.time() - t0) * 1000)
    text = _playlist_text(body)
    if text is None:
        r["why"] = "not an HLS playlist"
        return r
    cors = origin and _cors_ok(hdrs)
    https = r["https"] and final.lower().startswith("https://")
    if _has_drm(text):
        r["why"] = "DRM protected"
        return r

    media_text, media_base = text, final
    if "#EXT-X-STREAM-INF" in text:
        variants = _variants(text)
        if not variants:
            r["why"] = "master playlist without variants"
            return r
        r["height"] = max(v[0] for v in variants)
        r["abr"] = len(variants) > 1
        # check a middle rendition: the one a typical connection settles on
        variants.sort(key=lambda v: (v[1], v[0]))
        pick = variants[len(variants) // 2]
        vurl = urllib.parse.urljoin(final, pick[2])
        try:
            _, hdrs2, body2, final2 = _get(vurl, with_origin=origin)
        except Exception as ex:
            r["why"] = "rendition: " + _short(ex)
            return r
        media_text = _playlist_text(body2)
        if media_text is None:
            r["why"] = "rendition is not a playlist"
            return r
        cors = cors and _cors_ok(hdrs2)
        https = https and final2.lower().startswith("https://")
        media_base = final2
        if _has_drm(media_text):
            r["why"] = "DRM protected"
            return r

    seg = _test_segment(media_text)
    if not seg:
        r["why"] = "playlist has no segments"
        return r
    seg_url = urllib.parse.urljoin(media_base, seg)
    try:
        status, hdrs3, chunk, final3 = _get(seg_url, byte_range=(0, 2047), limit=2048, with_origin=origin)
    except Exception as ex:
        r["why"] = "segment: " + _short(ex)
        return r
    if status not in (200, 206) or not chunk:
        r["why"] = "segment: empty"
        return r
    head = chunk[:64].lstrip().lower()
    if head.startswith((b"<!doctype", b"<html", b"<?xml")):
        r["why"] = "segment is an error page"
        return r
    cors = cors and _cors_ok(hdrs3)
    https = https and final3.lower().startswith("https://")

    r.update(ok=True, cors=cors, https=https, locked=not origin)
    if not origin:
        r["why"] = "refuses the web player's Origin"
    elif not cors:
        r["why"] = "no CORS headers"
    return r


def tier_of(p):
    if p is None:
        return 3
    if not p["ok"]:
        return 3
    if p["cors"]:
        return 0 if p["https"] else 1
    return 2


def _bucket(h):
    if h >= 1000:
        return 3
    if h >= 700:
        return 2
    if h >= 400:
        return 1
    return 1 if h == 0 else 0     # unknown counts as SD, tiny renditions last


def choose(candidates, probes):
    """Order candidates best-first and apply the per-channel caps."""
    rows = []
    for i, c in enumerate(candidates):
        p = probes.get(c["url"]) if probes is not None else None
        t = tier_of(p)
        h = (p["height"] if p and p["height"] else c["height"])
        rows.append({"c": c, "p": p, "tier": t, "h": h, "i": i})

    # pinned sources lead, in the order they were pinned, whatever the probe says
    pinned = [r for r in rows if r["c"].get("pinned")]
    rows = [r for r in rows if not r["c"].get("pinned")]
    room_left = max(0, MAX_SOURCES - len(pinned))

    if probes is None:
        # no validation: keep what we have, then catalogue additions
        picked = pinned + rows[:room_left]
        return picked, None

    # best tier first; then picture quality; then adaptive (multi-bitrate)
    # playlists, which cope with slow connections; ties keep last night's order
    playable = sorted((r for r in rows if r["tier"] <= 2),
                      key=lambda r: (r["tier"], -_bucket(r["h"]), not r["p"]["abr"], r["i"]))
    picked, no_cors = [], 0
    for r in playable:
        if len(picked) >= max(0, room_left - 1):
            break
        if r["tier"] == 2:
            if no_cors >= MAX_NO_CORS:
                continue
            no_cors += 1
        picked.append(r)

    # last-resort sources: catalogue-listed first, known geo-blocked last
    dead = sorted((r for r in rows if r["tier"] == 3),
                  key=lambda r: (r["c"]["geo"], not r["c"]["listed"], r["i"]))
    if not picked and not pinned:
        room = MAX_UNVERIFIED_ONLY
    else:
        room = min(MAX_UNVERIFIED, room_left - len(picked))
    picked = pinned + picked + dead[:max(0, room)]
    verified = sum(1 for r in picked if r["tier"] <= 2)
    return picked, verified


# ════════════════════════════════════════════════════════════════════
# Report
# ════════════════════════════════════════════════════════════════════
TIER_LABEL = {0: "✅ plays everywhere", 1: "📺 TV app only (http)",
              2: "⚠️ native player only", 3: "❌ no answer"}


def write_report(path, channels, results, validated, started):
    total = len(channels)
    live = [c for c in channels if results[c["id"]]["verified"]]
    lines = [
        "# Stream Sync Report",
        "",
        "**Generated:** %s" % time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
        "**Validation:** %s" % ("playlist + segment + CORS check, as the app loads them"
                                if validated else "disabled (no probing this run)"),
        "**Run time:** %ds" % int(time.time() - started),
        "",
    ]
    if validated:
        srcs = sum(results[c["id"]]["verified"] for c in channels)
        lines += [
            "- **Channels with a verified source:** %d of %d" % (len(live), total),
            "- **Verified sources in total:** %d" % srcs,
            "- **Channels with nothing verified:** %d" % (total - len(live)),
            "",
        ]
    changed = [c["id"] for c in channels if results[c["id"]]["changed"]]
    lines += ["- **Channels whose source list changed:** %d" % len(changed), ""]

    bad_src = [(c["id"], results[c["id"]]["unknown_src"]) for c in channels
               if results[c["id"]]["unknown_src"]]
    if bad_src:
        lines += ["## 🔥 Catalogue IDs that no longer exist", "",
                  "Fix the `src` of these channels in libnan-tv.html:", ""]
        lines += ["- `%s` → %s" % (cid, ", ".join("`%s`" % s for s in s_)) for cid, s_ in bad_src]
        lines += [""]

    stuck = [c for c in channels if results[c["id"]]["kept_all"]]
    if stuck:
        lines += ["## ⚠️ Channels whose every URL was rejected", "",
                  "Their old list was kept untouched so the tile is not empty, but it "
                  "needs a look — the `src` ID is probably wrong, or the URLs belong to "
                  "another broadcaster.", ""]
        lines += ["- %s (`%s`)" % (c["name"], c["id"]) for c in stuck]
        lines += [""]

    if validated:
        dead = [c for c in channels if not results[c["id"]]["verified"]]
        if dead:
            lines += ["## Channels with nothing verified", "",
                      "They stay in the app (the stream may only be blocked for the "
                      "GitHub runner) and show an amber dot.", "",
                      "| Channel | Sources kept | Why the best one failed |", "|---|---|---|"]
            for c in dead:
                rs = results[c["id"]]["rows"]
                why = next((r["p"]["why"] for r in rs if r["p"] and r["p"]["why"]), "no candidates")
                lines.append("| %s (`%s`) | %d | %s |" % (
                    c["name"], c["id"], results[c["id"]]["count"], why))
            lines += [""]

    if validated:
        def best_row(c):
            rs = results[c["id"]]["rows"]
            return min(rs, key=lambda r: r["tier"]) if rs else None
        native = [c for c in channels if best_row(c) and best_row(c)["tier"] == 2]
        if native:
            lines += ["## Channels that only play through the device's own player", "",
                      "Live, but not loadable by the web player — the app switches to the "
                      "native HLS player for these (Android / Fire TV app, iPhone, recent Chrome).", "",
                      "| Channel | Reason |", "|---|---|"]
            for c in native:
                lines.append("| %s (`%s`) | %s |" % (
                    c["name"], c["id"], best_row(c)["p"]["why"] or "no CORS headers"))
            lines += [""]

    purged = [(c, results[c["id"]]["purged"]) for c in channels if results[c["id"]]["purged"]]
    if purged:
        lines += ["## Removed this run", "", "| Channel | URL | Reason |", "|---|---|---|"]
        for c, items in purged:
            for u, why in items:
                lines.append("| `%s` | `%s` | %s |" % (c["id"], u[:70], why))
        lines += [""]

    lines += ["## Per-channel detail", "",
              "| Channel | Verified | Kept | Best | New | Sources |", "|---|---|---|---|---|---|"]
    for c in channels:
        res = results[c["id"]]
        rs = res["rows"]
        best = ""
        if rs:
            r0 = min(rs, key=lambda r: r["tier"])     # the best source, wherever it sits in the order
            best = TIER_LABEL[r0["tier"]] if validated else "not checked"
            if r0["h"]:
                best += " · %dp" % r0["h"]
        marks = " ".join(("📌" if r["c"].get("pinned") else "") +
                         ({0: "✅", 1: "📺", 2: "⚠️", 3: "❌"}[r["tier"]] if validated else "·") for r in rs)
        lines.append("| `%s` | %s | %d | %s | %d | %s |" % (
            c["id"], res["verified"] if validated else "–", res["count"], best,
            sum(1 for r in rs if r["c"]["new"]), marks))
    lines += [
        "",
        "## Legend",
        "",
        "- ✅ plays everywhere — HTTPS, CORS headers present, playlist and video segment both load",
        "- 📺 TV app only — plain-HTTP source: fine in the Android/Fire TV app, blocked on the https website",
        "- ⚠️ native player only — the stream is live but the server sends no CORS headers (or refuses our Origin), "
        "so hls.js cannot load it. The app falls back to the device's own HLS player (Android / Fire TV app, iPhone, recent Chrome)",
        "- ❌ no answer — kept as a last resort; may be geo-blocked for the GitHub runner yet fine at home",
        "- 📌 pinned — listed under `pin` for that channel in libnan-tv.html: always tried first, never removed",
        "",
        "Sources are tried by the app in the order listed. The app also remembers which "
        "source last worked on each device and starts there.",
    ]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


# ════════════════════════════════════════════════════════════════════
def main():
    started = time.time()
    cat = Catalogue().load(STREAMS_JSON, CHANNELS_JSON)
    extra = cat.load_m3u(FREETV_M3U)
    print("Catalogues: %d stream entries (%d from the second catalogue), "
          "%d channel keys with usable streams" % (cat.total, extra, len(cat.by_key)))

    with open(HTML_FILE, encoding="utf-8") as f:
        original_html = f.read()
    try:
        channels = read_channels(original_html)
    except BlockError as ex:
        print("ERROR: cannot read the channel block: %s" % ex, file=sys.stderr)
        print("Nothing was changed.", file=sys.stderr)
        sys.exit(1)
    print("Loaded %s (%d chars, %d channels)\n" % (HTML_FILE, len(original_html), len(channels)))

    plans = {}
    for c in channels:
        plans[c["id"]] = plan_channel(c, cat)

    probes = None
    if VALIDATE:
        urls = sorted({x["url"] for cid in plans for x in plans[cid][0]})
        print("Probing %d unique URLs with %d workers ..." % (len(urls), PROBE_WORKERS), flush=True)
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=PROBE_WORKERS) as ex:
            probes = dict(zip(urls, ex.map(probe, urls)))
        alive = sum(1 for p in probes.values() if p["ok"])
        print("  %d of %d answered with a playable stream (%.0fs)\n"
              % (alive, len(urls), time.time() - t0), flush=True)
        if urls and alive == 0:
            print("ERROR: not a single stream answered — the runner probably has no "
                  "network. Nothing was changed.", file=sys.stderr)
            sys.exit(1)

    results, new_channels = {}, []
    for c in channels:
        candidates, purged, unknown_src = plans[c["id"]]
        picked, verified = choose(candidates, probes)
        new_urls = [r["c"]["url"] for r in picked]
        kept_all = False
        if not new_urls and c["streams"]:
            # Never leave a channel empty. If every URL it had was rejected,
            # keep the old list untouched and shout about it in the report.
            new_urls = list(c["streams"])
            purged, kept_all = [], True
            if verified is not None:
                verified = 0
        nc = {k: v for k, v in c.items() if k != "streams"}
        if verified is not None:
            nc["ok"] = verified
        nc["streams"] = new_urls                # "streams" always stays the last key
        new_channels.append(nc)
        results[c["id"]] = {
            "rows": picked, "purged": purged, "unknown_src": unknown_src,
            "verified": verified or 0, "changed": new_urls != c["streams"],
            "kept_all": kept_all, "count": len(new_urls),
        }
        mark = "·" if verified is None else ("✅" if verified else "❌")
        print("  %s %-22s verified=%s kept=%d new=%d purged=%d" % (
            mark, c["id"], "-" if verified is None else verified, len(new_urls),
            sum(1 for r in picked if r["c"]["new"]), len(purged)))
        if probes is not None:
            for r in picked:
                print("        tier %d  %-34s %s" % (
                    r["tier"], (r["p"]["why"] if r["p"] else "")[:34], r["c"]["url"][:90]))

    new_html = write_channels(original_html, new_channels)
    problems = integrity_problems(new_html, new_channels, original_html)
    if problems:
        print("\n" + "=" * 60, file=sys.stderr)
        print("ABORT: rewritten page failed integrity checks — NOT writing.", file=sys.stderr)
        for p in problems:
            print("  - " + p, file=sys.stderr)
        print("The live file is left exactly as it was.", file=sys.stderr)
        print("=" * 60, file=sys.stderr)
        sys.exit(1)

    changed = sum(1 for r in results.values() if r["changed"])
    dead = sum(1 for r in results.values() if not r["verified"]) if VALIDATE else 0
    kept = len(channels) - changed

    if DRY_RUN:
        print("\nDRY_RUN: integrity OK, nothing written.")
    else:
        tmp = HTML_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(new_html)
        os.replace(tmp, HTML_FILE)
        print("\nWrote %s (%d chars) — integrity OK" % (HTML_FILE, len(new_html)))
        write_report(REPORT_FILE, new_channels, results, VALIDATE, started)

    print()
    print("=" * 60)
    print("  Channels changed   : %d" % changed)
    print("  Channels unchanged : %d" % kept)
    print("  Nothing verified   : %d" % dead)
    print("=" * 60)

    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a") as f:
            f.write("updated=%d\n" % changed)
            f.write("kept=%d\n" % kept)
            f.write("dead=%d\n" % dead)


if __name__ == "__main__":
    main()
