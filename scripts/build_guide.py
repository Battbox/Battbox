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

    shahid:387238            MBC's Shahid service, its own programme guide
    aj:AlJazeera.Arabic.net  Al Jazeera's own schedule (a public XMLTV file)
    sat:MBC 1                sat.tv, the Arabsat / Nilesat channel guide
    osn:BBC.Arabic.sa        OSN's line-up (public XMLTV files, Arabic + English)
    eg:LBCI.eg|إل.بي.سي.آي.eg  elcinema.com's guide (a public XMLTV file; English id | Arabic id)
    sam:AE1600002NG          Samsung TV Plus, for its free Arabic channels

Built so that one source going away never empties the guide
-----------------------------------------------------------
  - A channel takes the first source that knows what is on right now; later
    sources only extend it further ahead.
  - Every source's answer is kept in sources.json beside the guide. If a
    source cannot be read on a later run, its last answer is used until the
    programmes in it are over. The slow-changing sources are only asked every
    few hours anyway.
  - If hardly any channel ends up with listings, nothing is published and
    the guide that is already out stays.
  - There is NO guessing: a channel is matched to a listing by hand in
    guide_sources.json. One with no listing simply shows "Live" in the app.

Usage: python3 scripts/build_guide.py OUTDIR [--if-older MINUTES]
       (testing: --offline DIR reads saved answers, --save DIR keeps them, --now EPOCH)
"""
import gzip, html, io, json, os, re, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sync_streams as ss

PAGE = os.path.join(HERE, "..", "libnan-tv.html")
MAP = os.path.join(HERE, "guide_sources.json")
BRANCH = "https://raw.githubusercontent.com/Battbox/Battbox/libnan-guide/"
AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
         "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")
AHEAD = 30 * 3600            # how far ahead the guide goes
LONGEST = 12 * 3600          # anything longer is a placeholder and not a programme
MIN_CHANNELS = 12            # fewer channels with listings than this: keep the old guide
ARABIC = re.compile(r"[\u0600-\u06FF]")

SHARE = "https://epgshare01.online/epgshare01/epg_ripper_%s.xml.gz"
# kind: (how many hours an answer is good for, where it comes from)
EVERY = {"shahid": 1, "aj": 4, "sat": 4, "osn": 4, "eg": 4, "sam": 4}
XMLTV = {
    "aj": [SHARE % "ALJAZEERA1"],
    "osn": [SHARE % "SA1", SHARE % "SA2"],
    "eg": [SHARE % "EG1"],
    "sam": ["https://raw.githubusercontent.com/matthuisman/i.mjh.nz/master/SamsungTVPlus/ae.xml.gz"],
}
SHAHID = ("https://api2.shahid.net/proxy/v2.1/shahid-epg-api/?csvChannelIds=%s&from=%sT00:00:00.000Z"
          "&to=%sT23:59:59.999Z&country=SA&language=%s&Accept-Language=%s")
SAT = "https://www.sat.tv/wp-content/themes/twentytwenty-child/ajax_chaines.php"
SAT_LINEUP = ("1", "33")     # Nilesat's line-up: it carries nearly every channel we show


class Net:
    """Fetches addresses. With offline it reads saved answers instead; with keep it saves them."""
    def __init__(self, offline=None, keep=None):
        self.offline, self.keep = offline, keep

    def get(self, name, url, data=None, headers=None, timeout=90, tries=3):
        if self.offline:
            with open(os.path.join(self.offline, name), "rb") as f:
                return f.read()
        req = urllib.request.Request(url, data=data, headers=dict({"User-Agent": AGENT, "Accept": "*/*"}, **(headers or {})))
        for attempt in range(tries):
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    body = r.read()
                break
            except Exception:
                if attempt == tries - 1:
                    raise
                time.sleep(4 * (attempt + 1))
        if self.keep:
            os.makedirs(self.keep, exist_ok=True)
            with open(os.path.join(self.keep, name), "wb") as f:
                f.write(body)
        return body


# ─── small helpers ─────────────────────────────────────────
def is_arabic(s):
    return bool(ARABIC.search(s or ""))


def tidy(s):
    return re.sub(r"\s+", " ", html.unescape(s or "")).strip()


def shorten(s, n=170):
    s = tidy(s)
    if len(s) <= n:
        return s
    return s[:n - 1].rsplit(" ", 1)[0].rstrip(",;:.،؛ ") + "…"


def is_list(line):
    """A line of genres or of names ("Drama, Thriller" / "Mahmoud Yassin, Soher Ramzy") and not a sentence."""
    parts = re.split(r"[,،]", line)
    return not re.search(r"[.!?؟]", line) and all(len(p.split()) <= 4 for p in parts) and (len(parts) > 1 or len(line.split()) <= 3)


def western(s):
    """Arabic-Indic digits to 0-9."""
    return s.translate({0x660 + i: 48 + i for i in range(10)})


# A show while it is being put together: [start, stop, title, episode, about]
def pair(first, second):
    """Joins the English and Arabic listings of one channel into
    [start, stop, English title, Arabic title, episode, about]. Either list may be empty."""
    other = {r[0]: r for r in second}
    out, used = [], set()
    for r in first:
        m = other.get(r[0]) or next((other[t] for t in (r[0] - 60, r[0] + 60, r[0] - 120, r[0] + 120) if t in other), None)
        if m:
            used.add(m[0])
        out.append(both(r, m))
    out += [both(m, None) for m in second if m[0] not in used and not first]
    return sorted(out)


def both(a, b):
    titles = [x[2] for x in (a, b) if x and x[2]]
    en = next((t for t in titles if not is_arabic(t)), "")
    ar = next((t for t in titles if is_arabic(t)), "")
    abouts = [x[4] for x in (a, b) if x and x[4]]
    about = next((t for t in abouts if not is_arabic(t)), "") or (abouts[0] if abouts else "")
    ep = next((x[3] for x in (a, b) if x and x[3]), "")
    return [a[0], a[1], en, ar, ep, shorten(about)]


# ─── Shahid ────────────────────────────────────────────────
def read_shahid(body):
    out = {}
    for ch in (json.loads(body).get("items") or []):
        rows = []
        for p in ch.get("items") or []:
            if p.get("emptySlot") or not p.get("title"):
                continue
            try:
                a = int(datetime.fromisoformat((p.get("actualFrom") or p["from"]).replace("Z", "+00:00")).timestamp())
                b = int(datetime.fromisoformat((p.get("actualTo") or p["to"]).replace("Z", "+00:00")).timestamp())
            except (KeyError, ValueError):
                continue
            s, e = str(p.get("seasonNumber") or ""), str(p.get("episodeNumber") or "")
            ep = ("S%s Ep %s" % (s, e) if s not in ("", "0", "1") else "Ep " + e) if e not in ("", "0") else ""
            rows.append([a, b, tidy(p["title"]), ep, tidy(p.get("description"))])
        if rows:
            out[str(ch.get("channelId"))] = rows
    return out


def load_shahid(net, keys, now):
    days = [time.strftime("%Y-%m-%d", time.gmtime(now + d * 86400)) for d in (0, 1)]
    got = {"en": {}, "ar": {}}

    def ask(ids, day, lang, tag):
        try:
            return read_shahid(net.get("shahid_%s_%s_%s.json" % (lang, day, tag), SHAHID % (",".join(ids), day, day, lang, lang), timeout=40))
        except Exception as e:
            print("::warning::Shahid %s %s %s: %s" % (lang, day, tag, e))
            return {}

    for lang in ("en", "ar"):
        for day in days:
            answered = {}
            for i in range(0, len(keys), 12):
                answered.update(ask(keys[i:i + 12], day, lang, "part%d" % (i // 12)))
            # if it only answers for one channel at a time, ask for the rest one by one
            rest = [k for k in keys if k not in answered]
            if rest and len(answered) <= len(keys) // 12 + 1 and not net.offline:
                with ThreadPoolExecutor(4) as pool:
                    for part in pool.map(lambda k: ask([k], day, lang, k), rest):
                        answered.update(part)
            for k, rows in answered.items():
                got[lang].setdefault(k, []).extend(rows)
    return {k: pair(sorted(got["en"].get(k, [])), sorted(got["ar"].get(k, []))) for k in keys if k in got["en"] or k in got["ar"]}


# ─── sat.tv ────────────────────────────────────────────────
def read_sat(body, day, zone):
    """One page of sat.tv: {channel number: (name, [shows])}. Times on the page are in `zone`."""
    out = {}
    for block in body.decode("utf-8", "replace").split("<div class='container-channel-events")[1:]:
        name = re.search(r"<span class='channel-title'>(.*?)</span>", block, re.S)
        num = re.search(r"<span class='channel-num'>(.*?)</span>", block, re.S)
        if not name:
            continue
        rows = []
        for when, title, about, info in re.findall(
                r"<span class='event-data-date'>(.*?)</span>\s*<span class='event-data-title'>(.*?)</span>\s*"
                r"<span class='event-data-desc'[^>]*>(.*?)</span>\s*<span class='event-data-info'>(.*?)</span>", block, re.S):
            m = re.search(r"(\d{1,2})/(\d{1,2})\s+(\d{1,2}):(\d{2})", western(when))
            d = re.search(r"(\d{1,2})h(\d{2})", info)
            if not m or not d:
                continue
            dd, mm, hh, mi = map(int, m.groups())
            year = day.year + (1 if mm == 1 and day.month == 12 else -1 if mm == 12 and day.month == 1 else 0)
            try:
                start = int(datetime(year, mm, dd, hh, mi, tzinfo=zone).timestamp())
            except ValueError:
                continue
            length = int(d.group(1)) * 3600 + int(d.group(2)) * 60
            title, ep = tidy(title), ""
            e = re.search(r"\s*\((?:Ep|جزء|حلقة)\s*(\d+)\)\s*$", title)
            if e:
                title, ep = title[:e.start()], "Ep " + e.group(1)
            # the blurb is lines of genres, the year, the description and the cast: keep the description
            lines = [x for x in (tidy(x) for x in html.unescape(about).split("\n")) if len(x) > 20 and not is_list(x)]
            text = max(lines, key=len) if lines else ""
            if title and length >= 60:
                rows.append([start, start + length, title, ep, text])
        key = (tidy(num.group(1)) if num else "") or tidy(name.group(1))
        out[key] = (tidy(name.group(1)), rows)
    return out


def load_sat(net, keys, now):
    from zoneinfo import ZoneInfo
    zone = ZoneInfo("Europe/London")
    local = datetime.fromtimestamp(now, zone)
    pages = {"en": {}, "ar": {}}
    for lang in ("en", "ar"):
        for n in (0, 1):
            day = local + timedelta(days=n)
            form = urllib.parse.urlencode({
                "dateFiltre": day.strftime("%Y-%m-%d"), "hoursFiltre": "0", "satLineup": SAT_LINEUP[1], "satSatellite": SAT_LINEUP[0],
                "userDateTime": str(now * 1000), "userTimezone": "Europe/London"}).encode()
            try:
                body = net.get("sat_%s_%d.html" % (lang, n), SAT, form, {
                    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", "Cookie": "pll_language=" + lang}, timeout=150, tries=2)
            except Exception as e:
                print("::warning::sat.tv %s day %d: %s" % (lang, n, e))
                continue
            for num, (name, rows) in read_sat(body, day, zone).items():
                slot = pages[lang].setdefault(num, [name, []])
                slot[1] += [r for r in rows if not slot[1] or r[0] >= slot[1][-1][1] - 60]
    # the English page names the channels; the Arabic page has the same channels under the same numbers
    out, wanted = {}, set(keys)
    for num, (name, rows) in pages["en"].items():
        if name in wanted:
            out[name] = pair(rows, pages["ar"].get(num, ["", []])[1])
    return {k: v for k, v in out.items() if v}


# ─── XMLTV files ───────────────────────────────────────────
def stamp(s):
    s = s.strip()
    return int(datetime.strptime(s[:14] + (s[14:].strip() or "+0000"), "%Y%m%d%H%M%S%z").timestamp())


def read_xmltv(body, wanted):
    """{channel id: [shows]} for the ids in wanted (None = every channel), and the names of every channel in the file."""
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
                if title and b > a:
                    ep = tidy(el.findtext("sub-title"))
                    num = next((tidy(n.text) for n in el.findall("episode-num") if n.get("system") == "onscreen"), "")
                    shows.setdefault(cid, []).append([a, b, title, ep or num, tidy(el.findtext("desc"))])
            el.clear()
    return {k: sorted(v) for k, v in shows.items()}, names


def load_xmltv(net, kind, keys):
    """keys are "id" or "English id|Arabic id". A second file is the same line-up in the other language."""
    files = []
    for n, url in enumerate(XMLTV[kind]):
        try:
            files.append(read_xmltv(net.get("%s_%d.xml.gz" % (kind, n), url, timeout=150), None if n else set(i for k in keys for i in k.split("|")))[0])
        except Exception as e:
            print("::warning::%s file %d: %s" % (kind, n, e))
            files.append({})
    out = {}
    for key in keys:
        ids = key.split("|")
        first = files[0].get(ids[0], [])
        second = files[0].get(ids[1], []) if len(ids) > 1 else []
        if len(files) > 1:      # the other-language file names the same channel with a prefix (en##...)
            second = next((rows for cid, rows in files[1].items() if cid == ids[0] or cid.endswith("#" + ids[0])), second)
        rows = pair(first, second) if first else pair(second, [])
        if rows:
            out[key] = rows
    return out


LOADERS = {"shahid": load_shahid, "sat": load_sat}


# ─── putting the guide together ────────────────────────────
def gather(net, wanted, now, cache):
    """Asks each source (or reuses its last answer). Returns {kind: {"at": when, "rows": {key: [shows]}}}."""
    answers = {}
    for kind in EVERY:
        keys = sorted(wanted.get(kind, []))
        if not keys:
            continue
        old = cache.get(kind) or {}
        fresh = old.get("rows") and now - old.get("at", 0) < EVERY[kind] * 3600 and not (set(keys) - set(old.get("asked", [])))
        if fresh:
            answers[kind] = old
            print("%-7s kept from %d min ago" % (kind, (now - old["at"]) / 60))
            continue
        try:
            rows = LOADERS[kind](net, keys, now) if kind in LOADERS else load_xmltv(net, kind, keys)
        except Exception as e:
            print("::warning::%s: %s" % (kind, e))
            rows = {}
        live = sum(1 for v in rows.values() if any(r[0] <= now < r[1] for r in v))
        print("%-7s asked for %d channels: %d answered, %d have something on now" % (kind, len(keys), len(rows), live))
        if not live and old.get("rows"):
            print("::warning::%s gave nothing usable, so its answer from %d hours ago is used" % (kind, (now - old.get("at", 0)) / 3600))
            answers[kind] = old
        else:
            missing = [k for k in keys if k not in rows]
            if missing:
                print("        no listing for: " + ", ".join(missing))
            answers[kind] = {"at": now, "asked": keys, "rows": rows}
    return answers


def align(answers, book):
    """sat.tv's clock is checked against Shahid's on the channels both of them list: the same
    programme (same words in its name) should start at the same time in both. If on most of
    those channels it is out by the same number of half hours, sat.tv's times are moved to match."""
    sat = (answers.get("sat") or {}).get("rows") or {}
    shahid = (answers.get("shahid") or {}).get("rows") or {}
    words = lambda r: set(re.findall(r"[^\W\d_]{3,}", (r[2] + " " + r[3]).lower()))
    votes = {}
    for sources in book.values():
        a = next((x[4:] for x in sources if x.startswith("sat:")), None)
        b = next((x[7:] for x in sources if x.startswith("shahid:")), None)
        if a not in sat or b not in shahid:
            continue
        theirs = {}
        for r in shahid[b]:
            theirs.setdefault(r[0] // 300, set()).update(words(r))
        same = lambda d: sum(bool(words(r) & theirs.get((r[0] + d) // 300, set())) for r in sat[a])
        best = max(range(-4 * 3600, 4 * 3600 + 1, 1800), key=lambda d: (same(d), -abs(d)))
        if same(best) >= 3:
            votes[best] = votes.get(best, 0) + 1
    if not votes:
        print("sat.tv's clock could not be checked against Shahid's this time")
        return
    shift, n = max(votes.items(), key=lambda kv: kv[1])
    if shift and n >= 3 and n >= 0.7 * sum(votes.values()):
        print("::warning::sat.tv's times are %+.1f hours out on %d channels: moved to match Shahid's" % (-shift / 3600, n))
        for rows in sat.values():
            for r in rows:
                r[0] += shift
                r[1] += shift
    else:
        print("sat.tv's clock agrees with Shahid's on %d of the %d channels that could be compared" % (votes.get(0, 0), sum(votes.values())))


def listing(sources, answers, now):
    """([[start, stop, English title, Arabic title, episode, about]], the source it starts with)"""
    rows, first = [], None
    for late in (False, True):          # second time round, a listing that only picks up later will do
        for src in sources:
            kind, key = src.split(":", 1)
            got = [r for r in (answers.get(kind, {}).get("rows", {}).get(key) or [])
                   if r[1] > now and r[0] < now + AHEAD and 60 <= r[1] - r[0] <= LONGEST]
            if not rows:
                if not got or (got[0][0] > now + 300 and not late):
                    continue
                first = src
            last = rows[-1][1] if rows else 0
            rows += [list(r) for r in got if r[0] >= last - 60]
        if rows:
            break
    for i in range(len(rows) - 1):      # no overlaps
        rows[i][1] = min(rows[i][1], rows[i + 1][0])
    return [r for r in rows if r[1] - r[0] >= 60], first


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
    align(answers, book)

    guide, origin, none = {}, {}, []
    for c in channels:
        rows, src = listing(book.get(c["id"], []), answers, now)
        if rows:
            guide[c["id"]], origin[c["id"]] = rows, src.split(":")[0]
        else:
            none.append(c["id"])
    on_now = sum(1 for v in guide.values() if v[0][0] <= now)
    print("%d of %d channels have listings (%d on now). None for: %s" % (len(guide), len(channels), on_now, ", ".join(none)))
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
