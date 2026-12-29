#!/usr/bin/env python3
"""
build_guide.py — the TV guide for Libnan TV
===========================================

Writes guide.json: for every channel in libnan-tv.html that has listings
somewhere, what is on now and for the next day or so. The app reads that file
(it is published on its own branch, libnan-guide) and works without it.

Where listings come from
------------------------
scripts/guide_sources.json says, per channel, which listings to use, best
first. A source is "kind:key":

    shahid:387238             MBC's Shahid service: its own programme guide, English and Arabic
    aj:AlJazeera.Arabic.net   Al Jazeera's own schedule            (public XMLTV file, epgshare01)
    ae:en:.LBC.Sat.ae|ar:.أل.بي.سي.سات.ae|LBC.ae
                              the Gulf line-ups: e& and satellite  (public XMLTV file, epgshare01)
    sa:EN:.MBC1.sa            a second copy of Shahid's guide      (public XMLTV file, epgshare01)
    sam:AE1600002NG           Samsung TV Plus, for its free Arabic channels (public XMLTV file)

Built so that one source going away never empties the guide
-----------------------------------------------------------
  - A channel takes the first source that knows what is on right now; later
    sources only carry it further ahead.
  - Every source's answer is kept in sources.json beside the guide. If a
    source cannot be read on a later run, its last answer is used until the
    programmes in it are over. The slow-changing files are only fetched every
    few hours anyway.
  - If hardly any channel ends up with listings, nothing is published and
    the guide that is already out stays.

Built so that it never shows another channel's programmes
---------------------------------------------------------
  - A channel is matched to a listing by hand in guide_sources.json, never by
    a guess at its name.
  - The "ae" file gives many channels that have no schedule of their own a
    copy of some other channel's. A listing that also sits under a different
    channel of the same line-up is thrown out, and so is one that only repeats
    a single title all day (not_its_own).
  - Where the file has a channel under several ids, the first good one sets
    the times. Another only adds its titles if it tells the same story.
  - The satellite line-up in that file has the right programmes at the wrong
    hour for some channels (checked against elcinema.com and the channels'
    own pages, December 2026). So a listing that rests on the satellite
    line-up alone is not used: another source for the same channel has to
    agree with it, or its id carries a "!" in guide_sources.json, which means
    it was checked by hand against a second guide.
  - A second source is only allowed to carry a channel further ahead if it
    agrees with the first about the hours they both cover.
  - Some channels only publish when a programme starts (MTV Lebanon's
    "Midnight News" then seems to run until breakfast). Outside the news
    channels a programme listed as longer than four hours keeps its first two;
    the rest shows as unknown.
A channel with no listing simply shows "No programme details" in the app.

Usage: python3 scripts/build_guide.py OUTDIR [--if-older MINUTES]
       (testing: --offline DIR reads saved answers, --save DIR keeps them, --now EPOCH)
"""
import gzip, html, io, json, os, re, sys, time, urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sync_streams as ss

PAGE = os.path.join(HERE, "..", "libnan-tv.html")
MAP = os.path.join(HERE, "guide_sources.json")
BRANCH = "https://raw.githubusercontent.com/Battbox/Battbox/libnan-guide/"
AGENT = "LibnanTV-guide/1.0 (+https://github.com/Battbox/Battbox)"
AHEAD = 30 * 3600            # how far ahead the guide goes
LONGEST = 12 * 3600          # anything longer is a placeholder and not a programme
STRETCHED = 4 * 3600         # outside news channels: longer than this is a start time stretched to the next one ...
SHOWN = 2 * 3600             # ... and is shown for this long
MIN_CHANNELS = 12            # fewer channels with listings than this: keep the old guide
ARABIC = re.compile(r"[\u0600-\u06FF]")
NOTHING = re.compile(r"^(?:TV guide is not available|No (?:programme )?information(?: available)?|To be announced|TBA|"
                     r"\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4})\.?$", re.I)      # what a source writes when it has no title
MARKS = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")      # invisible direction marks

SHARE = "https://epgshare01.online/epgshare01/epg_ripper_%s.xml.gz"
FILES = {
    "aj": SHARE % "ALJAZEERA1",
    "ae": SHARE % "AE1",
    "sa": SHARE % "SA2",
    "sam": "https://raw.githubusercontent.com/matthuisman/i.mjh.nz/master/SamsungTVPlus/ae.xml.gz",
}
EVERY = {"shahid": 1, "aj": 6, "ae": 4, "sa": 6, "sam": 6}       # hours an answer is good for
SHAHID = ("https://api2.shahid.net/proxy/v2.1/shahid-epg-api/?csvChannelIds=%s&from=%sT00:00:00.000Z"
          "&to=%sT23:59:59.999Z&country=SA&language=%s&Accept-Language=%s")

# What the satellite line-up glues to the front of a description ("Debate Lively morning segments ...")
TAGS = ("Action|Adventure|Animals|Animation|Arts|Athletics|Basketball|Biography|Business|Children|Comedy|Cooking|Crime|Culture|"
        "Cycling|Debate|Documentary|Drama|Economy|Education|Entertainment|Environment|Equestrian|Family|Fantasy|Fashion|Finance|"
        "Football|Health|History|Horror|Investigation|Islam|Lifestyle|Magazine|Medecine|Medicine|Motor Sports|Music|Mystery|"
        "Nature|Nautical|Newscast|People|Politics|Prayers|Religion|Romance|Science|Sciences|Show|Society|Sport|Sports|"
        "Talk shows|Team Sports|Technology|Tennis|Thriller|Travel|Travels|War|Water Sports|Western|Wrestling")
LEAD = re.compile(r"^(?:%s)(?:, (?:%s))* (?=[A-Z0-9\"'‘“])" % (TAGS, TAGS))
NAME = r"(?:[A-Z][\w'’.-]*|al|el|bin|ibn|abu|abd|de|del|van|von|da|di|la|le)"
CAST = re.compile(r"(?:^|(?<=[.!?]) )%s(?:,? %s){1,14}\.?$" % (NAME, NAME))


class Net:
    """Fetches addresses. With offline it reads saved answers instead; with keep it saves them."""
    def __init__(self, offline=None, keep=None):
        self.offline, self.keep = offline, keep

    def get(self, name, url, timeout=90, tries=3):
        if self.offline:
            with open(os.path.join(self.offline, name), "rb") as f:
                return f.read()
        req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "*/*"})
        for attempt in range(tries):
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    body = r.read()
                break
            except Exception:
                if attempt == tries - 1:
                    raise
                time.sleep(5 * (attempt + 1))
        if self.keep:
            os.makedirs(self.keep, exist_ok=True)
            with open(os.path.join(self.keep, name), "wb") as f:
                f.write(body)
        return body


# ─── small helpers ─────────────────────────────────────────
def is_arabic(s):
    return bool(ARABIC.search(s or ""))


def tidy(s):
    return re.sub(r"\s+", " ", MARKS.sub("", html.unescape(s or ""))).strip()


def shorten(s, n=170):
    s = tidy(s)
    if len(s) <= n:
        return s
    return s[:n - 1].rsplit(" ", 1)[0].rstrip(",;:.،؛ ") + "…"


def episode(season, number):
    """"Ep 12" or "S2 Ep 12" from whatever the source gave."""
    s, e = re.sub(r"\D", "", str(season or "")), re.sub(r"\D", "", str(number or ""))
    if not e or not int(e) or (s and int(s) > 200):      # a "season" that is a year: a daily programme, not a series
        return ""
    return ("S%d Ep %d" % (int(s), int(e))) if s and int(s) > 1 else "Ep %d" % int(e)


def split_episode(text):
    """Takes "S1 , E427 : " / "م1 ، ح427 : " / "Episode 5. " off the front of a description. Returns (episode, rest)."""
    text = re.sub(r"^[\s.,;:]+", "", text)
    m = (re.match(r"^S\s*(\d+)\s*,\s*E\s*(\d+)\s*:\s*\.?\s*", text) or re.match(r"^م\s*(\d+)\s*،\s*ح\s*(\d+)\s*:\s*\.?\s*", text))
    if m:
        return episode(m.group(1), m.group(2)), text[m.end():]
    m = re.match(r"^Episode\s+(\d+)\.\s*", text)
    if m:
        return episode(0, m.group(1)), text[m.end():]
    return "", text


def clean_about(text):
    """A description without the genre words glued to its front or the cast list on its end."""
    text = tidy(text)
    if re.match(r"^No Des\w*ription Available\.?$", text, re.I):
        return ""
    text = LEAD.sub("", text)
    text = CAST.sub("", text).strip()
    return text if len(text) > 12 else ""


def clean_title(title):
    """Shahid writes the season and episode into the title; the guide shows them separately."""
    title = tidy(title)
    title = re.sub(r"(?:\s+Season\s+\d+|\s+S\d+)?(?:\s*-)?\s+Episode\s+\d+$", "", title)
    title = re.sub(r"(?:\s+(?:ال)?موسم\s+\d+)?(?:\s*-)?\s+(?:ال)?حلقة\s+\d+$", "", title)
    title = re.sub(r"\s+(?:ال)?موسم\s+\d+$", "", title)
    return title.strip(" -")


def title_episode(title):
    """"أبو العروسة - م01 - ح35" / "طايع: الحلقة 25" -> (the title, the episode)"""
    m = re.search(r"\s*-\s*م\s*(\d+)\s*-\s*ح\s*(\d+)$", title)
    if m:
        return title[:m.start()].strip(), episode(m.group(1), m.group(2))
    m = re.search(r"\s*[:\-]\s*(?:ال)?حلقة\s+(\d+)$", title)
    if m:
        return title[:m.start()].strip(), episode(0, m.group(1))
    return title, ""


def near(start):
    m = start // 60
    return (m, m - 1, m + 1, m - 2, m + 2)


# A show while it is being put together: [start, stop, title, episode, about]
def pair(first, second):
    """Joins two listings of one channel (English and Arabic) into
    [start, stop, English title, Arabic title, episode, about]. `first` sets the times; either may be empty."""
    if not first:
        first, second = second, []
    other = {r[0] // 60: r for r in second}
    return sorted(both(r, next((other[t] for t in near(r[0]) if t in other), None)) for r in first)


def both(a, b):
    titles = [x[2] for x in (a, b) if x and x[2]]
    en = next((t for t in titles if not is_arabic(t)), "")
    ar = next((t for t in titles if is_arabic(t)), "")
    abouts = [x[4] for x in (a, b) if x and x[4]]
    about = next((t for t in abouts if not is_arabic(t)), "") or (abouts[0] if abouts else "")
    ep = next((x[3] for x in (a, b) if x and x[3]), "")
    if any(t and about.lower().startswith(t.lower()) and len(about) < len(t) + 12 for t in (en, ar)):
        about = ""                      # a description that only says the title again
    return [a[0], a[1], en, ar, ep, shorten(about)]


def add_titles(rows, other):
    """Fills what `rows` lack (the title in the other language, the episode, the description) from a second listing."""
    at = {r[0] // 60: r for r in other}
    out = []
    for r in rows:
        m = next((at[t] for t in near(r[0]) if t in at), None)
        if m:
            arabic = is_arabic(m[2])
            r = [r[0], r[1], r[2] or ("" if arabic else m[2]), r[3] or (m[2] if arabic else ""), r[4] or m[3], r[5] or shorten(m[4])]
        out.append(r)
    return out


def agree(a, b):
    """Do two listings tell the same story? The share of start times they have in common
    over the hours both cover, or None when they hardly overlap."""
    if not a or not b:
        return None
    lo, hi = max(a[0][0], b[0][0]), min(a[-1][1], b[-1][1])
    x, y = [r[0] // 60 for r in a if lo <= r[0] < hi], [r[0] // 60 for r in b if lo <= r[0] < hi]
    if min(len(x), len(y)) < 6:
        return None

    def share(mine, theirs):
        theirs = set(theirs)
        return sum(any(t + d in theirs for d in (-2, -1, 0, 1, 2)) for t in mine) / len(mine)
    return max(share(x, y), share(y, x))


# ─── Shahid ────────────────────────────────────────────────
def read_shahid(body):
    if body[:2] == b"\x1f\x8b":
        body = gzip.decompress(body)
    out = {}
    for ch in (json.loads(body).get("items") or []):
        rows = []
        for p in ch.get("items") or []:
            if p.get("emptySlot") or not p.get("title") or NOTHING.match(tidy(p["title"])):
                continue
            try:
                a = int(datetime.fromisoformat((p.get("actualFrom") or p["from"]).replace("Z", "+00:00")).timestamp())
                b = int(datetime.fromisoformat((p.get("actualTo") or p["to"]).replace("Z", "+00:00")).timestamp())
            except (KeyError, ValueError):
                continue
            rows.append([a, b, clean_title(p["title"]), episode(p.get("seasonNumber"), p.get("episodeNumber")), tidy(p.get("description"))])
        if rows:
            out[str(ch.get("channelId"))] = rows
    return out


def load_shahid(net, keys, now):
    days = [time.strftime("%Y-%m-%d", time.gmtime(now + d * 86400)) for d in (0, 1)]
    got = {"en": {}, "ar": {}}
    for lang in ("en", "ar"):
        for day in days:
            for i in range(0, len(keys), 12):
                name = "shahid_%s_%s_part%d.json" % (lang, day, i // 12)
                try:
                    part = read_shahid(net.get(name, SHAHID % (",".join(keys[i:i + 12]), day, day, lang, lang), timeout=40))
                except Exception as e:
                    print("::warning::Shahid %s %s part %d: %s" % (lang, day, i // 12, e))
                    continue
                for k, rows in part.items():
                    got[lang].setdefault(k, []).extend(rows)
    return {k: pair(sorted(got["en"].get(k, [])), sorted(got["ar"].get(k, []))) for k in keys if k in got["en"] or k in got["ar"]}


# ─── XMLTV files ───────────────────────────────────────────
def stamp(s):
    s = s.strip()
    return int(datetime.strptime(s[:14] + (s[14:].strip() or "+0000"), "%Y%m%d%H%M%S%z").timestamp())


def read_xmltv(body, wanted=None):
    """({channel id: [shows]}, {channel id: name}); with wanted, only those channels' shows are kept."""
    if body[:2] == b"\x1f\x8b":
        body = gzip.decompress(body)
    names, shows = {}, {}
    for _, el in ET.iterparse(io.BytesIO(body)):
        if el.tag == "channel":
            names[el.get("id")] = tidy(el.findtext("display-name"))
        elif el.tag == "programme":
            cid = el.get("channel")
            if wanted is None or cid in wanted:
                try:
                    a, b = stamp(el.get("start")), stamp(el.get("stop"))
                except (TypeError, ValueError):
                    a = b = 0
                title = tidy(el.findtext("title"))
                if title and b > a and not NOTHING.match(title):
                    ep, about = split_episode(tidy(el.findtext("desc")))
                    num = next((tidy(n.text) for n in el.findall("episode-num") if n.get("system") == "onscreen"), "")
                    m = re.match(r"^(?:S(\d+)\s*)?E(?:P|p)?\s*(\d+)$", num)
                    title, tail = title_episode(title)
                    shows.setdefault(cid, []).append([a, b, title, ep or (episode(m.group(1), m.group(2)) if m else "") or tail, clean_about(about)])
            el.clear()
    return {k: sorted(v) for k, v in shows.items()}, names


def lineup(cid):
    """Which line-up inside the "ae" file an id belongs to: e& in English, e& in Arabic, or the satellite one."""
    return cid[:3].lower() if cid[:3].lower() in ("en:", "ar:") else "sat"


def plain(cid):
    """"MBC.1.HD.ae" and "MBC.1.ae" are the same channel."""
    return re.sub(r"\.(?:hd|sd|fhd|uhd|4k)(?=\.|$)", "", cid.lower())


def not_its_own(shows):
    """Ids in the "ae" file whose listing cannot be trusted: it also sits under a different channel
    of the same line-up (the file fills channels that have no schedule with a neighbour's),
    or it is one title repeated all day."""
    prints = {cid: {(r[0], r[2]) for r in rows} for cid, rows in shows.items()}
    where = {}
    for cid, p in prints.items():
        for item in p:
            where.setdefault((lineup(cid), item), []).append(cid)
    bad = set()
    for cid, p in prints.items():
        if len({t for _, t in p}) <= 2 and len(p) >= 6:
            bad.add(cid)
            continue
        tally = Counter(o for item in p for o in where[(lineup(cid), item)] if plain(o) != plain(cid))
        if tally:
            other, n = tally.most_common(1)[0]
            if n >= 0.6 * min(len(p), len(prints[other])):
                bad.add(cid)
    return bad


def load_file(net, kind, keys, now):
    """keys are "id" or "id|id|..." (one channel under several ids, the most trusted first).
    Returns ({key: shows}, [keys that rest on the satellite line-up alone and still need confirming])."""
    wanted = {i.rstrip("!") for k in keys for i in k.split("|")}
    shows, names = read_xmltv(net.get(kind + ".xml.gz", FILES[kind], timeout=180), None if kind == "ae" else wanted)
    bad = not_its_own(shows) if kind == "ae" else set()
    out, loose, copies = {}, [], 0
    for key in keys:
        checked = {i[:-1] for i in key.split("|") if i.endswith("!")}       # checked by hand against a second guide
        ids = [i for i in (j.rstrip("!") for j in key.split("|")) if shows.get(i)]
        good = [i for i in ids if i not in bad]
        if not good:
            copies += bool(ids)
            continue
        if kind == "ae" and lineup(good[0]) == "sat" and good[0] not in checked:
            loose.append(key)
        rows = pair(shows[good[0]], [])
        for other in good[1:]:
            if (agree(shows[good[0]], shows[other]) or 0) >= 0.7:
                rows = add_titles(rows, shows[other])
            else:
                print("        %s tells a different story from %s, so only %s is used" % (other, good[0], good[0]))
        out[key] = rows
    if copies:
        print("        %d channels are left out: today the file only has another channel's listing, or filler, under their name" % copies)
    return out, loose


LOADERS = {"shahid": load_shahid}


# ─── putting the guide together ────────────────────────────
def gather(net, wanted, now, cache):
    """Asks each source (or reuses its last answer). Returns {kind: {"at": when, "asked": [...], "rows": {key: [shows]}}}."""
    answers = {}
    for kind in EVERY:
        keys = sorted(wanted.get(kind, []))
        if not keys:
            continue
        old = cache.get(kind) or {}
        if old.get("rows") and now - old.get("at", 0) < EVERY[kind] * 3600 and not (set(keys) - set(old.get("asked", []))):
            answers[kind] = old
            print("%-7s kept from %d min ago" % (kind, (now - old["at"]) / 60))
            continue
        loose = []
        try:
            rows = (LOADERS.get(kind) or (lambda n, k, t: load_file(n, kind, k, t)))(net, keys, now)
            if isinstance(rows, tuple):
                rows, loose = rows
        except Exception as e:
            print("::warning::%s: %s" % (kind, e))
            rows = {}
        live = sum(1 for v in rows.values() if any(r[0] <= now < r[1] for r in v))
        print("%-7s asked for %d channels: %d have listings, %d say what is on now" % (kind, len(keys), len(rows), live))
        if not live and old.get("rows"):
            print("::warning::%s gave nothing usable, so its answer from %d hours ago is used" % (kind, (now - old.get("at", 0)) / 3600))
            answers[kind] = old
        else:
            missing = [k.split("|")[0] for k in keys if k not in rows]
            if missing:
                print("        nothing for: " + ", ".join(missing))
            answers[kind] = {"at": now, "asked": keys, "rows": rows, "loose": sorted(loose)}
    return answers


def confirmed(src, full, sources, answers):
    """Is a listing that rests on the satellite line-up alone backed by another source for the same channel?"""
    for other in sources:
        kind, key = other.split(":", 1)
        rows = (answers.get(kind) or {}).get("rows", {}).get(key)
        if other != src and rows and (agree(rows, full) or 0) >= 0.7:
            return True
    return False


def listing(sources, answers, now, say=None, news=False):
    """([[start, stop, English title, Arabic title, episode, about]], the source it starts with)"""
    rows, first, lead = [], None, None
    for late in (False, True):          # second time round, a listing that only picks up later will do
        for src in sources:
            kind, key = src.split(":", 1)
            full = (answers.get(kind) or {}).get("rows", {}).get(key) or []
            if full and key in ((answers.get(kind) or {}).get("loose") or []) and not confirmed(src, full, sources, answers):
                if say and not late:
                    say("%s is only in the satellite line-up and nothing confirms it, so it is not used" % src)
                continue
            got = [r for r in full if r[1] > now and r[0] < now + AHEAD and 60 <= r[1] - r[0] <= LONGEST]
            if not rows:
                if not got or (got[0][0] > now + 300 and not late):
                    continue
                first, lead = src, full
            else:
                same = agree(lead, full)
                if same is not None and same < 0.5:     # it tells a different story: not this channel after all
                    if say:
                        say("%s does not agree with %s, so it is not used" % (src, first))
                    continue
            last = rows[-1][1] if rows else 0
            rows += [list(r) for r in got if r[0] >= last - 60]
        if rows:
            break
    out = []
    for r in rows:
        if out and out[-1][2:] == r[2:] and r[0] - out[-1][1] <= 120:
            out[-1][1] = r[1]           # the same programme listed in two pieces
        else:
            out.append(r)
    for i in range(len(out) - 1):       # no overlaps, and no slivers of nothing between programmes
        if out[i + 1][0] - out[i][1] <= 900:
            out[i][1] = out[i + 1][0]
    if not news:                        # a start time stretched all the way to the next one: keep the part we can believe
        for r in out:
            if r[1] - r[0] > STRETCHED:
                r[1] = r[0] + SHOWN
    return [r for r in out if r[1] - r[0] >= 60 and r[1] > now], first


def fetch_json(url):
    try:
        req = urllib.request.Request(url + "?t=%d" % time.time(), headers={"User-Agent": AGENT})
        return json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception:
        return {}


def main(out, if_older=0, offline=None, keep=None, now=None):
    now = now or int(time.time())
    last = {} if offline else fetch_json(BRANCH + "guide.json")
    if if_older and now - last.get("updated", 0) < if_older * 60:
        print("The guide is only %d minutes old, so it can wait." % ((now - last["updated"]) / 60))
        return
    with open(PAGE, encoding="utf-8") as f:
        channels = ss.read_channels(f.read())
    with open(MAP, encoding="utf-8") as f:
        book = json.load(f)["channels"]
    wanted = {}
    for cid, sources in book.items():
        for src in sources:
            kind, key = src.split(":", 1)
            wanted.setdefault(kind, set()).add(key)
    cache = {} if offline else fetch_json(BRANCH + "sources.json")
    answers = gather(Net(offline, keep), wanted, now, cache)

    guide, origin, none = {}, {}, []
    for c in channels:
        rows, src = listing(book.get(c["id"], []), answers, now, news=c.get("cat") == "News",
                            say=lambda m, cid=c["id"]: print("        %s: %s" % (cid, m)))
        if rows:
            guide[c["id"]], origin[c["id"]] = rows, src.split(":")[0]
        else:
            none.append(c["id"])
    on_now = sum(1 for v in guide.values() if v[0][0] <= now)
    print("%d of %d channels have listings (%d say what is on now). None for: %s" % (len(guide), len(channels), on_now, ", ".join(none)))
    if len(guide) < MIN_CHANNELS:
        sys.exit("Only %d channels have listings, so the guide that is already out stays." % len(guide))
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "guide.json"), "w", encoding="utf-8") as f:
        json.dump({"updated": now, "from": origin, "channels": guide}, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(out, "sources.json"), "w", encoding="utf-8") as f:
        json.dump(answers, f, ensure_ascii=False, separators=(",", ":"))
    ahead = sorted((v[-1][1] - now) / 3600 for v in guide.values())
    print("Listings run %.1f to %.1f hours ahead (middle %.1f); guide.json is %d KB" % (
        ahead[0], ahead[-1], ahead[len(ahead) // 2], os.path.getsize(os.path.join(out, "guide.json")) / 1024))


if __name__ == "__main__":
    args = sys.argv[1:]

    def take(name, cast=str):
        if name not in args:
            return None
        i = args.index(name)
        value = cast(args[i + 1])
        del args[i:i + 2]
        return value

    older, offline, keep, now = take("--if-older", int) or 0, take("--offline"), take("--save"), take("--now", int)
    main(args[0] if args else "guide-out", older, offline, keep, now)
