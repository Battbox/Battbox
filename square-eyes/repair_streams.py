#!/usr/bin/env python3
"""Nightly repair for Square Eyes: tests every stream in index.html and fixes dead ones.

What it does each night
  1. Tests every address: playlist, quality level, a real piece of video, and that it keeps moving.
  2. If a channel's main address is dead and a backup plays, the backup becomes the main one.
  3. If nothing plays, it looks for the same channel, by exact name, in the official platform
     lists (Samsung TV Plus, Vizio, Xumo, Roku, Rakuten and so on), tests what it finds, and adds it.

What it will not do
  - Act on one bad night. A missing stream (404, or the server no longer exists) needs two nights
    in a row; errors and timeouts need four.
  - Remove a stream that only refused us (401, 403, 451). This runs outside Australia, so that
    usually means "not from here". A replacement is added behind it instead of in front.
  - Add anything encrypted, anything outside the official platform lists, or anything with a
    different channel name.
  - Change a word of the page outside the stream addresses.
The app still tests every channel from the viewer's own connection and hides what won't play there.

Usage: python3 repair_streams.py [--dry-run]
"""
import json, os, re, socket, sys, time, unicodedata, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from urllib.parse import urljoin, urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.join(HERE, "index.html")
HEALTH = os.path.join(HERE, "stream-health.json")
ORIGIN = "https://battbox.github.io"
AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"

GONE_NIGHTS, SHAKY_NIGHTS, DROP_NIGHTS = 1, 3, 30     # nights after the first bad one
MOST_ADDRESSES, MOST_CHANGES = 4, 12

IPTV = "https://raw.githubusercontent.com/iptv-org/iptv/master/streams/%s.m3u"
# Official platform line-ups in English, most likely to play in Australia first.
LISTS = ["au_samsung", "nz_samsung", "uk_samsung", "uk_rakuten", "us_vizio", "us_xumo", "us_samsung",
         "us_roku", "us_plex", "us_firetv", "us_amagi", "us_stirr", "us_distro", "ca_samsung"]
# LG Channels line-ups. The Australian one is read first, because everything in it is meant to play here.
FIRST = {"lg_au": "https://www.apsattv.com/aulg.m3u"}
EXTRA = {"lg_uk": "https://raw.githubusercontent.com/Llorchico/LG/main/gblg.m3u",
         "lg_us": "https://raw.githubusercontent.com/Llorchico/LG/main/uslg.m3u"}
# Only delivery networks those platforms use.
NETWORKS = re.compile(r"(^|\.)(amagi\.tv|wurl\.tv|wurl\.com|transmit\.live|frequency\.stream|cloudfront\.net|"
                      r"fast\.nbcuni\.com|sofast\.tv|mediatailor\.[a-z0-9-]+\.amazonaws\.com)$")

# Channel id in index.html: the exact names it goes by in those lists.
NAMES = {
    "pokemon": ["Pokémon"], "yugioh": ["Yu-Gi-Oh!"], "dbz": ["Dragonball Z"],
    "retrocrush": ["RetroCrush"], "franime": ["FilmRise Anime"],
    "sonic": ["Sonic the Hedgehog"], "smurfs": ["Smurf TV", "The Smurfs"], "kartoon": ["Kartoon Channel!"],
    "beantoon": ["Mr. Bean Animated", "Mr. Bean Anime"], "dennis": ["Dennis and Gnasher"], "pop": ["Pop"],
    "strawberry": ["Strawberry Shortcake"], "teletubbies": ["Teletubbies"], "bell": ["Saved by the Bell"],
    "nbcvault": ["NBC Comedy Vault"], "bean": ["Mr Bean Live Action"], "snl": ["SNL Vault"],
    "seinfeld": ["Sony One Comedy TV"], "anger": ["Anger Management Channel", "Anger Management"],
    "awty": ["Are We There Yet?"], "afv": ["America's Funniest Home Videos", "AFV"], "osbournes": ["The Osbournes"],
    "conan": ["Conan O'Brien TV"], "mst3k": ["Mystery Science Theater 3000"], "rifftrax": ["RiffTrax"],
    "gags": ["Just for Laughs Gags"], "cats": ["8 Out of 10 Cats"], "action": ["Universal Action"],
    "dawson": ["Dawson's Creek & Party of Five", "Dawson's Creek"], "unsolved": ["Unsolved Mysteries"],
    "midsomer": ["Midsomer Murders"], "witness": ["Silent Witness & New Tricks"], "murder": ["Murder She Wrote"],
    "meddet": ["Medical Detectives"], "who": ["Doctor Who Classic", "Classic Doctor Who"], "topgear": ["Top Gear"],
    "mythbusters": ["MythBusters"], "dog": ["Dog the Bounty Hunter"], "ghost": ["Ghost Hunters"], "nosey": ["Nosey"],
    "phil": ["Best of Dr. Phil", "Dr. Phil"], "jail": ["Jail"], "hells": ["Hell's Kitchen"],
    "runway": ["Project Runway"], "dine": ["Come Dine with Me"], "ice": ["Ice Road Truckers"],
    "ross": ["The Bob Ross Channel"], "fear": ["Fear Factor"], "robotwars": ["Robot Wars by Mech+", "Robot Wars"],
    "deal": ["Deal or No Deal"], "wipeout": ["Wipeout Xtra"], "feud": ["Family Feud Classic", "Family Feud"],
    "buzzr": ["Buzzr"], "wwe": ["WWE Superstar Central"], "monsterjam": ["Monster Jam"],
    "vevo90": ["Vevo '90s & '00s"], "xite90": ["XITE 90s Throwback"], "nowrock": ["Now Rock", "that's ROCK"], "now80": ["Now 80s", "that's 80s"],
    "vevo70": ["Vevo '70s & '80s"], "prairie": ["Little House on the Prairie"], "columbo": ["Universal Crime"],
    "heman": ["He-Man & Masters Of The Universe"], "arthur": ["Arthur"], "barney": ["Barney And Friends", "Barney"],
    "wiggles": ["The Wiggles"], "winx": ["Winx Club TV"], "crunchy": ["Crunchyroll"], "faves": ["Sony One FAVES"],
    "getcom": ["GET Comedy"], "great": ["GREAT Comedy"], "laworder": ["Law & Order"], "nypd": ["NYPD Blue"],
    "stargate": ["Stargate", "Stargate by MGM"], "xena": ["Xena Warrior Princess", "Xena: Warrior Princess"],
    "hercules": ["Hercules: The Legendary Journeys"], "baywatch": ["Baywatch"], "northern": ["Northern Exposure"],
    "vegas": ["Las Vegas"], "shield": ["The Shield - Rescue Me"], "heat": ["In The Heat Of The Night"],
    "heartland": ["Heartland"], "wildheart": ["Wild At Heart"], "cops": ["COPS"], "copsr": ["COPS RELOADED"],
    "cheaters": ["Cheaters"], "loser": ["The Biggest Loser"], "badgirls": ["Bad Girls Club"], "shark": ["Shark Tank"],
    "boss": ["Undercover Boss"], "whisperer": ["Dog Whisperer with Cesar Milan", "Dog Whisperer with Cesar Millan"],
    "bondi": ["Bondi Vet"], "haunted": ["Most Haunted"], "haunting": ["A Haunting"], "fbi": ["The FBI Files"],
    "newdet": ["The New Detectives"], "er": ["Untold Stories of the ER"], "fifth": ["Fifth Gear"],
    "marvels": ["Modern Marvels"], "price": ["The Price Is Right"], "apollo": ["It's Showtime at the Apollo"],
    "comhits": ["Sony One Comedy HITS"], "acthits": ["Sony One Action HITS"], "lampoon": ["National Lampoon"],
    "addams": ["The Addams Family"], "bewitched": ["Bewitched"], "dickvan": ["The Dick Van Dyke Show"],
    "hulk": ["The Incredible Hulk"], "sixmil": ["The Six-Million Dollar Man"], "bionic": ["The Bionic Woman"],
    "hillbillies": ["FilmRise Classic TV"], "carol": ["The Carol Burnett Show"], "carson": ["Johnny Carson TV"],
}


# ---- the page ----
ENTRY = re.compile(r"^(    \['(\w+)', '((?:[^'\\]|\\.)*)', '(?:[^'\\]|\\.)*',\n)"
                   r"((?:      '[^'\n]+'(?: \+ NBCU)?,\n)*      '[^'\n]+'(?: \+ NBCU)?)(\],?\n)", re.M)
ADDRESS = re.compile(r"'([^'\n]+)'( \+ NBCU)?")
SAFE = re.compile(r"^https://[A-Za-z0-9.-]+(?::\d+)?/[^\s'\"\\<>\[\]{}`]*$")


class PageError(Exception):
    pass


def read_page(html):
    """Returns [{id, name, urls, span, code}] for every channel. code maps an address to how the page writes it."""
    try:
        start = html.index("\nconst STACKS = [")
        stop = html.index("\n];", start)
        nbcu = re.search(r"^const NBCU = '([^']+)';", html, re.M).group(1)
    except (ValueError, AttributeError):
        raise PageError("the channel list was not found in the page")
    out = []
    for m in ENTRY.finditer(html, start, stop + 1):
        code = {}
        for a in ADDRESS.finditer(m.group(4)):
            code[a.group(1) + (nbcu if a.group(2) else "")] = a.group(0)
        out.append({"id": m.group(2), "name": m.group(3), "urls": list(code), "code": code, "span": m.span(4)})
    listed = len(re.findall(r"^    \['\w+', ", html[start:stop], re.M))
    if not out or len(out) != listed or len({c["id"] for c in out}) != len(out):
        raise PageError("read %d of %d channels" % (len(out), listed))
    return out


def write_page(html, new):
    """new is {channel id: [addresses]}. Only the addresses change; anything else raises."""
    channels = read_page(html)
    out = html
    for c in reversed(channels):
        if c["id"] in new:
            lines = []
            for u in new[c["id"]]:
                if u not in c["code"] and not SAFE.match(u):
                    raise PageError("unsafe address for %s" % c["id"])
                lines.append("      " + c["code"].get(u, "'%s'" % u))
            out = out[:c["span"][0]] + ",\n".join(lines) + out[c["span"][1]:]
    after = read_page(out)
    if [(c["id"], c["name"], new.get(c["id"], c["urls"])) for c in channels] != [(c["id"], c["name"], c["urls"]) for c in after]:
        raise PageError("the edited page does not read back correctly")

    def bare(h, cs):
        for c in reversed(cs):
            h = h[:c["span"][0]] + h[c["span"][1]:]
        return h
    if bare(html, channels) != bare(out, after) or not out.rstrip().endswith("</html>"):
        raise PageError("something other than stream addresses changed")
    return out


# ---- testing a stream ----
PLAYS, GONE, BLOCKED, SHAKY, LOCKED = "plays", "gone", "blocked", "shaky", "locked"


class Bad(Exception):
    def __init__(self, state, why):
        super().__init__(why)
        self.state, self.why = state, why


def get(url, limit=600000, part=False, timeout=15):
    headers = {"User-Agent": AGENT, "Origin": ORIGIN, "Referer": ORIGIN + "/", "Accept": "*/*"}
    if part:
        headers["Range"] = "bytes=0-2047"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
            return r.geturl(), r.read(limit), r.headers.get("Access-Control-Allow-Origin", "")
    except urllib.error.HTTPError as e:
        state = GONE if e.code in (404, 410) else BLOCKED if e.code in (401, 403, 451) else SHAKY
        raise Bad(state, "HTTP %d" % e.code)
    except urllib.error.URLError as e:
        if isinstance(e.reason, socket.gaierror):
            raise Bad(GONE if e.reason.errno in (socket.EAI_NONAME, getattr(socket, "EAI_NODATA", -5)) else SHAKY, "server not found")
        raise Bad(SHAKY, "no connection")
    except Exception as e:
        raise Bad(SHAKY, type(e).__name__)


def playlist(url):
    where, body, cors = get(url)
    text = body.decode("utf-8", "replace")
    if "#EXTM3U" not in text[:2000]:
        raise Bad(SHAKY, "not a stream")
    if re.search(r"SAMPLE-AES|edef8ba9-79d6-4ace-a3c8-27dcd51d21ed|com\.apple\.streamingkeydelivery|com\.microsoft\.playready", text, re.I):
        raise Bad(LOCKED, "encrypted")
    return where, text, cors


def pieces(text):
    return [l.strip() for l in text.splitlines() if l.strip() and not l.startswith("#")]


def place(text):
    """Where a live playlist is up to; this must move on or the picture is frozen."""
    n = re.search(r"#EXT-X-MEDIA-SEQUENCE:(\d+)", text)
    p = pieces(text)
    return (n.group(1) if n else "0", p[-1].split("?")[0] if p else "")


def probe(url, wait=True):
    """Returns (state, why, usable from the web page)."""
    try:
        where, text, cors = playlist(url)
        open_to_us = cors in ("*", ORIGIN)
        if "#EXT-X-STREAM-INF" in text:
            m = re.search(r"#EXT-X-STREAM-INF[^\n]*\n(?:\s*#[^\n]*\n|\s*\n)*([^\n#]+)", text)
            if not m:
                raise Bad(SHAKY, "no quality levels")
            level = urljoin(where, m.group(1).strip())
        else:
            level = where
        where2, media, cors2 = playlist(level)
        if not pieces(media):
            raise Bad(SHAKY, "no video in it")
        if "#EXT-X-ENDLIST" in media:
            raise Bad(SHAKY, "not live")
        _, chunk, cors3 = get(urljoin(where2, pieces(media)[-1]), limit=2048, part=True)
        if len(chunk) < 188:
            raise Bad(SHAKY, "empty video")
        if wait:
            m = re.search(r"#EXT-X-TARGETDURATION:(\d+)", media)
            pause = min(max(int(m.group(1)) if m else 6, 4) + 3, 15)
            for attempt in range(3):
                time.sleep(pause)
                if place(playlist(level)[1]) != place(media):
                    break
            else:
                raise Bad(SHAKY, "frozen")
        return PLAYS, "", open_to_us and cors2 in ("*", ORIGIN) and cors3 in ("*", ORIGIN)
    except Bad as e:
        return e.state, e.why, False


def probe_all(urls, wait=True, again=(40, 80)):
    """Tests addresses side by side. Anything that fails gets two more goes, spread out."""
    results = {}
    with ThreadPoolExecutor(16) as pool:
        for u, r in zip(urls, pool.map(lambda u: probe(u, wait), urls)):
            results[u] = r
        for pause in again:
            bad = [u for u in urls if results[u][0] != PLAYS]
            if not bad:
                break
            time.sleep(pause)
            for u, r in zip(bad, pool.map(lambda u: probe(u, wait), bad)):
                # keep the kindest answer: one good try means it plays, and "gone" must be said every time
                order = [PLAYS, BLOCKED, LOCKED, SHAKY, GONE]
                if order.index(r[0]) < order.index(results[u][0]):
                    results[u] = r
    return results


# ---- finding a replacement ----
def norm(name):
    name = unicodedata.normalize("NFKD", name.lower().replace("&", " and ").replace("’", "'"))
    name = re.sub(r"\[[^\]]*\]|\(\d+[ip]\)", " ", "".join(ch for ch in name if not unicodedata.combining(ch)))
    name = re.sub(r"[^a-z0-9]+", " ", name.replace("'", "")).strip()
    return re.sub(r"^(the|bbc) ", "", name).replace(" ", "")


def read_list(text, numbered=False):
    out, name = [], None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("#EXTINF"):
            name = re.split(r'",', line, maxsplit=1)[-1].strip() if '",' in line else line.split(",", 1)[-1].strip()
            if numbered:
                name = re.sub(r"^\d+ ", "", name)
        elif line and not line.startswith("#") and name:
            out.append((name, line))
            name = None
    return out


def usable(url):
    """Tidies an address from a list, or returns None if it is not one we would use."""
    if "?" in url and "[" in url:                              # ad placeholders for a TV to fill in: drop them all,
        url, query = url.split("?", 1)                         # but on a shared address the number picks the channel
        number = re.search(r"(?:^|&)ads\.xumo_channelId=(\d+)", query)
        url += "?ads.xumo_channelId=" + number.group(1) if number else ""
    host = urlsplit(url).hostname or ""
    return url if SAFE.match(url) and NETWORKS.search(host) and not re.search(r"[?&](jwt|token|sig|hdnts)=", url, re.I) else None


def load_lists():
    """{tidied channel name: [addresses]}, best list first."""
    found, read = {}, 0
    sources = list(FIRST.items()) + [(l, IPTV % l) for l in LISTS] + list(EXTRA.items())
    for key, url in sources:
        try:
            _, body, _ = get(url, limit=8000000, timeout=40)
        except Bad as e:
            print("::warning::could not read the %s list (%s)" % (key, e.why))
            continue
        read += 1
        for name, u in read_list(body.decode("utf-8", "replace"), numbered=key.startswith("lg_")):
            u = usable(u)
            if u and u not in found.setdefault(norm(name), []):
                found[norm(name)].append(u)
    print("Read %d of %d official lists" % (read, len(sources)))
    return found


def same(a, b):
    """The same stream, whatever ad settings are on the end. A channel number on the end does count."""
    def key(u):
        path, _, query = u.partition("?")
        return path.rstrip("/"), "".join(re.findall(r"channel_?id=([^&]+)", query, re.I))
    return key(a) == key(b)


# ---- deciding ----
def nights(health, url, today):
    f = health.get(url)
    return (today - date.fromisoformat(f["since"])).days if f else 0


def is_dead(url, results, health, today):
    state, n = results[url][0], nights(health, url, today)
    return (state == GONE and n >= GONE_NIGHTS) or (state in (SHAKY, LOCKED) and n >= SHAKY_NIGHTS)


def needs_replacement(c, results, health, today):
    """Nothing plays, and that has lasted more than one night."""
    return all(results[u][0] != PLAYS for u in c["urls"]) and any(nights(health, u, today) >= 1 for u in c["urls"])


def decide(c, results, health, today, fresh=None):
    """Returns (addresses in their new order, what happened or None)."""
    urls, main = list(c["urls"]), c["urls"][0]
    dead = [u for u in urls if is_dead(u, results, health, today)]
    alive = [u for u in urls if u not in dead]
    plays = [u for u in alive if results[u][0] == PLAYS]
    said = None
    if fresh:
        if main in dead:
            urls, said = [fresh] + alive + dead, "found a new address"
        else:
            urls, said = alive + [fresh] + dead, "added a spare address"
    elif main in dead and plays:
        urls, said = plays + [u for u in alive if u not in plays] + dead, "switched to its backup"
    if plays or fresh:
        old = [u for u in dead if nights(health, u, today) >= DROP_NIGHTS]
        if old:
            urls = [u for u in urls if u not in old]
            said = said or "dropped an address that has been dead for a month"
    while len(urls) > MOST_ADDRESSES:
        urls.remove(next((u for u in reversed(urls) if u in dead), urls[-1]))
    return urls, said if urls != c["urls"] else None


def main(dry):
    today = date.today()
    html = open(PAGE, encoding="utf-8").read()
    channels = read_page(html)
    missing = [c["id"] for c in channels if c["id"] not in NAMES]
    if missing:
        print("::warning::no list names set for: " + ", ".join(missing))
    try:
        health = json.load(open(HEALTH, encoding="utf-8"))["failing"]
    except (OSError, ValueError, KeyError):
        health = {}

    every = [u for c in channels for u in c["urls"]]
    print("Testing %d addresses on %d channels" % (len(every), len(channels)))
    results = probe_all(every)
    mains = [results[c["urls"][0]][0] for c in channels]
    report = ["# Square Eyes nightly check, %s" % today, "",
              "%d of %d channels play from GitHub's servers." % (sum(any(results[u][0] == PLAYS for u in c["urls"]) for c in channels), len(channels)), ""]
    if mains.count(PLAYS) < len(mains) * 0.4:
        report.append("Too many failed at once, which points to this server's connection and not the channels. Nothing was changed.")
        print("\n".join(report))
        finish(report)
        sys.exit(1)

    # who is failing, and since when
    now = {}
    for c in channels:
        for u in c["urls"]:
            if results[u][0] != PLAYS:
                now[u] = health.get(u) or {"channel": c["id"], "since": today.isoformat()}
    health = now

    # look for replacements
    fresh = {}
    wanting = [c for c in channels if needs_replacement(c, results, health, today)]
    if wanting:
        lists = load_lists()
        for c in wanting:
            options = [u for n in NAMES.get(c["id"], []) for u in lists.get(norm(n), []) if not any(same(u, x) for x in c["urls"])][:8]
            tested = probe_all(options, again=()) if options else {}
            fresh[c["id"]] = next((u for u in options if tested[u][0] == PLAYS and tested[u][2]), None)

    new, notes = {}, []
    for c in channels:
        urls, said = decide(c, results, health, today, fresh.get(c["id"]))
        if said and len(new) < MOST_CHANGES:
            new[c["id"]] = urls
            notes.append("- **%s**: %s" % (c["name"].replace("\\", ""), said))
            health = {u: f for u, f in health.items() if f["channel"] != c["id"] or u in urls}
    report += ["## Fixed tonight", ""] + notes + [""] if notes else ["Nothing needed fixing.", ""]
    rows = []
    for c in channels:
        for u in c["urls"]:
            if results[u][0] != PLAYS:
                rows.append("| %s | %s | %s | %s | %d | %s |" % (c["name"].replace("\\", ""), "main" if u == c["urls"][0] else "backup",
                            results[u][0], results[u][1], nights(now, u, today), urlsplit(u).hostname))
    if rows:
        report += ["## Not playing from here", "", "“Blocked” usually means the stream is limited by country, so those are left alone.", "",
                   "| Channel | Address | State | Why | Nights so far | Server |", "|---|---|---|---|---|---|"] + rows
    print("\n".join(report))
    finish(report)

    if dry:
        print("\nDry run: nothing saved.")
        return
    if new:
        with open(PAGE, "w", encoding="utf-8", newline="") as f:
            f.write(write_page(html, new))
    with open(HEALTH, "w", encoding="utf-8") as f:
        json.dump({"note": "Written by repair_streams.py. Addresses that did not play in the nightly check, and since when.",
                   "failing": dict(sorted(health.items()))}, f, indent=1)
        f.write("\n")


def finish(report):
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("\n".join(report) + "\n")


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
