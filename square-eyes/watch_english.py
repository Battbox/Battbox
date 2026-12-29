#!/usr/bin/env python3
"""Nightly look-out for Square Eyes: an English channel for a show we only have in another language.

Dragon Ball Z Kai comes from the official Dutch and Belgian Samsung TV Plus channel, which is in
Japanese. Each night, after repair_streams.py, this looks for an official Dragon Ball channel in
English. When one passes every check below it goes in front, and the Japanese feeds stay behind it
as backups.

Where it looks
  - Samsung TV Plus's own line-ups for Australia, New Zealand, the UK, Ireland, the US and Canada
  - LG Channels' own line-up for the US
  - the official platform lists that repair_streams.py reads

What a channel has to pass
  - the name: Dragon Ball Z, Kai or plain Dragon Ball. Spanish, games and other-series channels are out.
  - the address: on a delivery network those platforms use, with no log-in, token or device details in it
  - it plays, is not encrypted, keeps moving and can be used from a web page (repair_streams.py's own test)
  - it is in English: at least one sign of English, and no sign of another language, in its sound,
    its captions and its listings
  - it opens from Australia, asked of machines there through globalping.io

What it will not do
  - swap on a guess. If a check cannot be made tonight, it waits for tomorrow night.
  - touch anything on the page but this one channel's addresses, name and one-line description
If the English feed dies later on, repair_streams.py brings the Japanese one back to the front and
this puts the wording back, then starts looking again.

Usage: python3 watch_english.py [--dry-run]
"""
import gzip, json, re, subprocess, sys, time, unicodedata, urllib.error, urllib.request
from datetime import date
from urllib.parse import urljoin, urlsplit
import build_guide as bg
import repair_streams as rs
import watch_match as wm

SAMSUNG = bg.BASE + "SamsungTVPlus/.channels.json.gz"
LOOKUP = "https://jmp2.uk/"                          # turns a Samsung channel number into its stream address
GLOBALPING = "https://api.globalping.io/v1/measurements"
REGIONS = ("au", "nz", "gb", "ie", "us", "ca")       # English-speaking line-ups, nearest to home first
MOST_TRIED = 6                                       # channels put through the full test in one night
# Samsung's Australian and New Zealand channels are often delivered this way. Only trusted for an
# address that came from Samsung's own line-up.
ALSO_SAMSUNG = re.compile(r"^https://[a-z0-9-]+\.akamaized\.net/[^?]+$")
SAFE_WORDS = re.compile(r"[A-Za-z0-9][A-Za-z0-9 &:!,.+-]{1,38}")
# Everyday words that turn up all through English listings and hardly ever in other languages.
ENGLISH_WORDS = {"the", "and", "of", "with", "his", "her", "their", "to", "for", "from", "when", "who", "that", "after",
                 "while", "must", "are", "has", "but", "into", "this", "they", "as", "by", "on"}

# channel id in index.html: what to look for
WATCH = {
    "dbz": {
        "show": "Dragon Ball",
        "wanted": r"\bdragon ?ball\b",
        "never": r"\b(espanol|latino|castellano|portugues|brasil|deutsch|francais|italiano|arabic|hindi|tamil|telugu"
                 r"|japanese|subbed|games?|gaming|music|radio)\b",
        "another": r"\b(super|gt|daima|heroes)\b",          # a different series: reported, never swapped in
        "now": bg.JAPANESE_DBZ,                              # marks of the feeds we have now
        "now_words": ("Dragon Ball Z Kai", "DBZ remastered, in Japanese"),
        "english_words": "In English",
    },
}


def plain(name):
    name = unicodedata.normalize("NFKD", name.lower())
    return " ".join(re.sub(r"[^a-z0-9]+", " ", "".join(ch for ch in name if not unicodedata.combining(ch))).split())


def named(w, name):
    """"yes" for a channel worth testing, "another" for a different series, None for anything else."""
    p = plain(name)
    if not re.search(w["wanted"], p) or re.search(w["never"], p):
        return None
    return "another" if re.search(w["another"], p) and not re.search(r"\b(z|kai)\b", p) else "yes"


# ---- where to look ----
def samsung(w):
    """Samsung TV Plus's own line-up: [{name, where, lookup, src}]."""
    data = json.loads(gzip.decompress(bg.fetch(SAMSUNG, tries=2, timeout=60)))
    slug, out = data.get("slug") or "stvp-{id}", []
    for region in REGIONS:
        r = (data.get("regions") or {}).get(region) or {}
        for key, c in (r.get("channels") or {}).items():
            kind = named(w, c.get("name") or "")
            if kind and re.fullmatch(r"[A-Za-z0-9]+", key) and not c.get("license_url"):
                out.append({"name": c["name"], "kind": kind, "where": "Samsung TV Plus " + (r.get("name") or region.upper()),
                            "lookup": LOOKUP + slug.format(id=key), "src": "S:" + key})
    return out


def lg(w):
    """LG Channels' own line-up for the US."""
    names, _, at = guide("L")
    out = []
    for (url, number), key in at.items():
        kind = named(w, names.get(key) or "")
        if kind and url:
            out.append({"name": names[key], "kind": kind, "where": "LG Channels United States",
                        "url": url + ("?ads.xumo_channelId=" + number if number else ""), "src": "L:" + key})
    return out


def lists(w):
    """The platform lists the repair job reads: [{name, where, url}]."""
    out = []
    for key, url in list(rs.FIRST.items()) + [(l, rs.IPTV % l) for l in rs.LISTS] + list(rs.EXTRA.items()):
        try:
            body = rs.get(url, limit=8000000, timeout=40)[1]
        except rs.Bad:
            continue
        for name, u in rs.read_list(body.decode("utf-8", "replace"), numbered=key.startswith("lg_")):
            kind = named(w, name)
            if kind:
                out.append({"name": name, "kind": kind, "where": "the %s list" % key, "url": u, "src": None})
    return out


class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def follow(url, pause=15):
    """The stream address a look-up address points to, or None."""
    opener, first = urllib.request.build_opener(Stay), urlsplit(url).hostname
    for attempt in range(3):                                    # the look-up is slow to wake: a 504 is common at first
        if attempt:
            time.sleep(pause)
        try:
            with opener.open(urllib.request.Request(url, headers={"User-Agent": rs.AGENT}), timeout=25):
                return None                                     # it answered itself and pointed nowhere
        except urllib.error.HTTPError as e:
            where = e.headers.get("Location")
            if e.code in (301, 302, 303, 307, 308) and where:
                where = urljoin(url, where)
                return where if urlsplit(where).hostname != first else None
            if e.code < 500:
                return None
        except Exception:
            pass
    return None


# ---- is it in English? ----
def tongue(code):
    code = (code or "").strip().lower()
    return "" if code in ("", "und", "unk", "zxx", "mul", "mis", "qaa") else "en" if code[:2] == "en" else code


def reads_english(text):
    """True, False, or None when there is too little to go on."""
    words = re.findall(r"[a-z']+", text.lower())
    if len(words) < 60:
        return None
    share = sum(x in ENGLISH_WORDS for x in words) / len(words)
    return True if share >= 0.12 else False if share <= 0.04 else None


def sound_tag(url):
    """The language written on the sound of a stream, "" if it is not marked, None if we could not look."""
    if not wm.FFMPEG:
        return None
    try:
        where, text, _ = rs.playlist(wm.levels(url)[0])
        start = re.search(r'#EXT-X-MAP:URI="([^"]+)"', text)
        video = rs.get(urljoin(where, start.group(1)))[1] if start else b""
        video += rs.get(urljoin(where, rs.pieces(text)[-1]), limit=wm.MOST)[1]
        said = subprocess.run([wm.FFMPEG, "-hide_banner", "-i", "pipe:0"], input=video, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=60).stderr.decode("utf-8", "replace")
    except (rs.Bad, IndexError, OSError, subprocess.SubprocessError):
        return None
    sounds = re.findall(r"Stream #\d+:\d+(?:\[[^\]]*\])?(?:\((\w+)\))?: Audio", said)
    return tongue(sounds[0]) if sounds else None


_guides = {}


def guide(kind):
    """Samsung's ("S") or LG's ("L") guide, read once: ({listing: name}, {listing: rows}, {address: listing})."""
    if kind not in _guides:
        try:
            _guides[kind] = bg.load(bg.FILES["S"]) + ({},) if kind == "S" else bg.load_lg()
        except Exception as e:
            print("::warning::could not read %s guide: %s" % ("Samsung's" if kind == "S" else "LG's", e))
            _guides[kind] = ({}, {}, {})
    return _guides[kind]


def listing_text(src):
    """The write-ups in a listing, as one piece of text."""
    kind, key = src.split(":", 1)
    return " ".join(dict.fromkeys(r[4] for r in guide(kind)[1].get(key, [])))


def signs(url, src):
    """Returns ([signs that it is in English], [signs of another language])."""
    english, other = [], []
    _, text, _ = rs.playlist(url)
    tracks = re.findall(r"#EXT-X-MEDIA:([^\n]*)", text)

    def said(kind):
        found = [re.search(r'LANGUAGE="([^"]*)"', t) for t in tracks if "TYPE=" + kind in t]
        return [tongue(m.group(1)) for m in found if m and tongue(m.group(1))]
    sound, captions = said("AUDIO"), said("SUBTITLES") + said("CLOSED-CAPTIONS")
    tag = sound_tag(url)
    if tag:
        sound.append(tag)
    if sound:
        (english if all(s == "en" for s in sound) else other).append(
            "the sound is marked English" if all(s == "en" for s in sound) else "the sound is marked " + ", ".join(sorted(set(sound) - {"en"})))
    if captions:
        (english if "en" in captions else other).append(
            "it has English captions" if "en" in captions else "its captions are marked " + ", ".join(sorted(set(captions))))
    if src:
        verdict = reads_english(listing_text(src))
        if verdict is not None:
            (english if verdict else other).append("its listings are in English" if verdict else "its listings are not in English")
    return english, other


# ---- does it open from Australia? ----
def call(url, data=None):
    q = urllib.request.Request(url, data=json.dumps(data).encode() if data else None,
                               headers={"Content-Type": "application/json", "User-Agent": "square-eyes-check"})
    with urllib.request.urlopen(q, timeout=30) as f:
        return json.load(f)


def ask(url, method="GET"):
    """The answers machines in Australia get from an address: a list of HTTP codes, or None if nobody could be asked."""
    s = urlsplit(url)
    request = {"method": method, "host": s.hostname, "path": s.path or "/", "headers": {"Origin": rs.ORIGIN}}
    if s.query:
        request["query"] = s.query
    try:
        job = call(GLOBALPING, {"type": "http", "target": s.hostname, "limit": 3, "locations": [{"country": "AU"}],
                                "measurementOptions": {"protocol": "HTTPS", "request": request}})["id"]
        for _ in range(25):
            time.sleep(1.2)
            answer = call(GLOBALPING + "/" + job)
            if answer.get("status") != "in-progress":
                break
        codes = [r["result"].get("statusCode") for r in answer.get("results", [])]
    except Exception:
        return None
    return [c for c in codes if c] or None


def from_australia(url):
    """True, False, or None when it could not be checked."""
    try:
        where, text, _ = rs.playlist(url)
        m = re.search(r"#EXT-X-STREAM-INF[^\n]*\n(?:\s*#[^\n]*\n|\s*\n)*([^\n#]+)", text)
        level = urljoin(where, m.group(1).strip()) if m else where
        where2, media, _ = rs.playlist(level)
        piece = urljoin(where2, rs.pieces(media)[-1])
    except (rs.Bad, IndexError):
        return None
    for address, method in ((url, "GET"), (level, "GET"), (piece, "HEAD")):
        codes = ask(address, method)
        if codes and method == "HEAD" and not all(c in (200, 206) for c in codes):
            codes = ask(address, "GET")                         # some servers only answer a proper request
        if not codes:
            return None
        if not all(c in (200, 206) for c in codes):
            return False
    return True


def judge(c):
    """Returns (True, [why we believe it]) or (False, why not)."""
    state, why, web = rs.probe(c["url"])
    if state != rs.PLAYS:
        return False, "it does not play (%s)" % (why or state)
    if not web:
        return False, "it cannot be used from a web page"
    try:
        english, other = signs(c["url"], c.get("src"))
    except rs.Bad as e:
        return False, "it stopped answering (%s)" % e.why
    if other:
        return False, "it is not in English: " + "; ".join(other)
    if not english:
        return False, "nothing says it is in English"
    home = from_australia(c["url"])
    if home is None:
        return False, "machines in Australia could not be asked tonight"
    if not home:
        return False, "it does not open from Australia"
    return True, english


def look(w, have):
    """Returns (the channel to put in front or None, [notes])."""
    found, notes = [], []
    for source, called in ((samsung, "Samsung's line-up"), (lg, "LG's line-up"), (lists, "the platform lists")):
        try:
            found += source(w)
        except Exception as e:
            notes.append("could not read %s tonight (%s)" % (called, type(e).__name__))
    for c in found:
        if c["kind"] == "another":
            notes.append("%s is on %s. That is a different series, so it was left alone." % (c["name"], c["where"]))
    ready = []
    for c in [c for c in found if c["kind"] == "yes"]:
        if c.get("lookup"):
            url = (follow(c["lookup"]) or "").split("?")[0]             # ad and device details are left off
            url = rs.usable(url) or (url if ALSO_SAMSUNG.match(url) and rs.SAFE.match(url) else None)
        else:
            url = rs.usable(c["url"])
        if not url:
            notes.append("%s on %s has no address we would use" % (c["name"], c["where"]))
        elif any(mark in url for mark in w["now"]) or any(rs.same(url, r["url"]) for r in ready):
            continue
        else:
            ready.append(dict(c, url=url))
    # Dragon Ball Z itself before a general Dragon Ball channel; otherwise in the order found
    ready.sort(key=lambda c: not re.search(r"\b(z|kai)\b", plain(c["name"])))
    for c in ready[:MOST_TRIED]:
        ok, why = judge(c)
        if ok:
            notes.append("%s on %s passed: %s" % (c["name"], c["where"], "; ".join(why)))
            return c, notes
        notes.append("%s on %s was not used: %s" % (c["name"], c["where"], why))
    if not found:
        notes.append("no %s channel in the English line-ups tonight" % w["show"])
    return None, notes


# ---- the page ----
def words(html, cid):
    """Returns (where the channel's first line is, its name, its one-line description)."""
    start = html.index("\nconst STACKS = [")
    stop = html.index("\n];", start)
    for m in rs.ENTRY.finditer(html, start, stop + 1):
        if m.group(2) == cid:
            name, about = re.fullmatch(r"    \['\w+', '((?:[^'\\]|\\.)*)', '((?:[^'\\]|\\.)*)',\n", m.group(1)).groups()
            return m.span(1), name, about
    raise rs.PageError("%s is not on the page" % cid)


def write_words(html, cid, name, about):
    """Changes one channel's name and description. Anything else raises."""
    if not (SAFE_WORDS.fullmatch(name) and SAFE_WORDS.fullmatch(about)):
        raise rs.PageError("wording that is not safe to write")
    (a, b), _, _ = words(html, cid)
    out = html[:a] + "    ['%s', '%s', '%s',\n" % (cid, name, about) + html[b:]
    (a2, b2), name2, about2 = words(out, cid)
    same_streams = [(c["id"], c["urls"]) for c in rs.read_page(html)] == [(c["id"], c["urls"]) for c in rs.read_page(out)]
    if (name2, about2) != (name, about) or not same_streams or html[:a] != out[:a2] or html[b:] != out[b2:]:
        raise rs.PageError("the edited page does not read back correctly")
    return out


def display(name, show):
    name = re.sub(r"\[[^\]]*\]|\(\d+[ip]\)", " ", name)             # notes some lists add, such as (1080p)
    name = " ".join(re.sub(r"(?i)dragonball", "Dragon Ball", name).split())
    return name if SAFE_WORDS.fullmatch(name) else show


def main(dry):
    today = date.today()
    html = before = open(rs.PAGE, encoding="utf-8").read()
    try:
        book = json.load(open(bg.FOUND, encoding="utf-8"))
    except (OSError, ValueError):
        book = {}
    report, booked = ["# Square Eyes English look-out, %s" % today, ""], False
    for cid, w in WATCH.items():
        c = next((c for c in rs.read_page(html) if c["id"] == cid), None)
        if not c:
            continue
        _, name, about = words(html, cid)
        if not any(mark in c["urls"][0] for mark in w["now"]):
            if about == w["now_words"][1]:
                html = write_words(html, cid, name, w["english_words"])
            report.append("- %s: an English feed is already in front. Nothing to look for." % name)
            continue
        if (name, about) != w["now_words"]:
            html = write_words(html, cid, *w["now_words"])
            report.append("- %s: the English feed is no longer in front, so the page says so again." % w["now_words"][0])
        found, notes = look(w, c)
        report += ["- %s: %s" % (w["now_words"][0], n) for n in notes]
        if found:
            urls = ([found["url"]] + [u for u in c["urls"] if not rs.same(u, found["url"])])[:rs.MOST_ADDRESSES]
            html = write_words(rs.write_page(html, {cid: urls}), cid, display(found["name"], w["show"]), w["english_words"])
            if (found.get("src") or "").startswith("S:"):           # LG's listings are matched by address, with no note needed
                book.setdefault("channels", {})[cid] = [{"source": found["src"], "from": "Samsung TV Plus", "how": "this channel's own listing",
                                                         "for": found["url"], "since": today.isoformat()}]
                booked = True
            report.append("- **%s is now in English**, from %s. The Japanese feeds are its backups." % (display(found["name"], w["show"]), found["where"]))
    print("\n".join(report))
    rs.finish(report)
    if dry:
        print("\nDry run: nothing saved.")
        return
    if booked:
        with open(bg.FOUND, "w", encoding="utf-8") as f:
            json.dump(book, f, indent=1, ensure_ascii=False)
            f.write("\n")
    if html != before:
        with open(rs.PAGE, "w", encoding="utf-8", newline="") as f:
            f.write(html)


if __name__ == "__main__":
    try:
        main("--dry-run" in sys.argv)
    except Exception as e:                  # the look-out must never stand in the way of the nightly repair
        print("::warning::the English look-out stopped early and changed nothing: %s: %s" % (type(e).__name__, e))
