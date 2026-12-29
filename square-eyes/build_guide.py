#!/usr/bin/env python3
"""Builds guide.json, the TV guide for Square Eyes.

Each channel lists where its schedule comes from, best source first:
  S = Samsung TV Plus, R = Roku, P = Plex US, G = Plex UK (all public XMLTV files),
  L = LG Channels US and X = Xumo (the guides behind their own websites).
Most matches were checked by comparing the listing with the picture on screen; the rest
are the same broadcaster's own channel. If a listing looks wrong, change its source here.

Three things are worked out along the way:
  - Some stream addresses carry their own guide number (Xumo) or appear word for word in LG's guide.
    That listing is certain, so it wins, and any source here that contradicts it is ignored.
  - repair_guide.py runs each night and writes guide-sources.json: spare sources, and new ones
    for channels whose listings have gone.
  - If every source for a channel is empty, what the last guide said is kept until it runs out.
A channel with no listing at all shows a plain "back to back" block in the app instead of a guess.

Usage: python3 build_guide.py guide.json [--if-older MINUTES]
"""
import base64, gzip, json, os, re, sys, time, urllib.request, zlib
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import repair_streams as rs

HERE = os.path.dirname(os.path.abspath(__file__))
FOUND = os.path.join(HERE, "guide-sources.json")
LAST = "https://raw.githubusercontent.com/Battbox/Battbox/square-eyes-guide/guide.json"
BASE = "https://raw.githubusercontent.com/matthuisman/i.mjh.nz/master/"
FILES = {"S": "SamsungTVPlus/all.xml.gz", "R": "Roku/all.xml.gz", "P": "Plex/us.xml.gz", "G": "Plex/gb.xml.gz"}
PLEX = {"P": "6a1610bebdf296985fd95603-", "G": "64305451fc3be5947773c339-"}
LG = "https://api.lgchannels.com/api/v1.0/schedulelist"
XUMO = "https://valencia-app-mds.xumo.com/v2/"
HOURS_AHEAD = 24
LONGEST = 14 * 3600          # anything longer is a placeholder and not a programme

# Feeds that are not in English, known by a mark in their address. watch_english.py looks out for an
# English one to put in front of them.
JAPANESE_DBZ = ("U2Ftc3VuZy1ubF9EcmFnb25iYWxsWmFuZEZyaWVuZHNfSExT", "U2Ftc3VuZy1iZV9EcmFnb25iYWxsWmFuZEZyaWVuZHNfSExT")
# Listings that belong to one feed of a channel and to no other: {source: marks in that feed's address}
GOES_WITH = {"S:NL1200003M6": JAPANESE_DBZ, "S:BE110000311": JAPANESE_DBZ}
# Listings written in another language: the titles are kept, the write-ups are left out.
NOT_ENGLISH = set(GOES_WITH)

# channel id in index.html: (name, [sources])
CHANNELS = {
    "pokemon": ("Pokémon", ["S:GB4200002K6"]),
    "yugioh": ("Yu-Gi-Oh!", ["S:GB1300002DM"]),
    "dbz": ("Dragon Ball Z Kai", ["S:NL1200003M6", "S:BE110000311"]),
    "sonic": ("Sonic the Hedgehog", ["S:USBD3300020PM", "S:GB370000369"]),
    "smurfs": ("The Smurfs", ["S:GBBD1300001WA"]),
    "beantoon": ("Mr Bean", ["S:IN3000010V5", "S:GB900003KR"]),
    "dennis": ("Dennis the Menace and Gnasher", ["S:GB2400008GK"]),
    "pop": ("Pop", ["S:GBBC430000128"]),
    "kartoon": ("Kartoon Channel", ["S:US2900015RO"]),
    "strawberry": ("Strawberry Shortcake", ["S:USBC4400012QS", "S:GB3700002J0"]),
    "teletubbies": ("Teletubbies", ["S:USBD3500015R5", "S:GB2400007FA"]),
    "retrocrush": ("RetroCrush", ["S:USBC36000073J", "P:5ef4e1b40d9ad000423c442a"]),
    "franime": ("FilmRise Anime", ["S:US3500004M7", "P:6449369eb3ff17382cae5819"]),
    "nbcvault": ("NBC Comedy Vault", ["R:4b631847108256fd8c77f6ba3bf3af03"]),
    "bell": ("Saved by the Bell", ["S:US18000096O", "R:05a58f8f0d1b55999a9ab0e9caae8a47"]),
    "seinfeld": ("Sony One Comedy TV", ["S:GB300005ZR", "G:6920e0045cbe620c1f9b6bad"]),
    "snl": ("SNL Vault", ["R:@SNL Vault"]),
    "bean": ("Mr Bean", ["S:GB4000008O5"]),
    "anger": ("Anger Management", ["P:6303ca568a01b5d4dae57d0e", "R:7fbae583c30451e989ea55b4c605e8a9"]),
    "awty": ("Are We There Yet?", ["S:GBBB1600006RS", "P:612919784f53e1002c9aa219"]),
    "afv": ("America's Funniest Home Videos", ["S:US4100039PO"]),
    "osbournes": ("The Osbournes", ["S:GB3600002EB", "P:6515fa752ff655e77635c626"]),
    "conan": ("Conan O'Brien", ["S:GB300001QO"]),
    "mst3k": ("Mystery Science Theater 3000", ["S:US4500004SQ"]),
    "rifftrax": ("RiffTrax", ["S:USAJ3504706A"]),
    "cats": ("8 Out of 10 Cats", ["S:GB1800002FA"]),
    "action": ("Universal Action", ["R:@Universal Action"]),
    "unsolved": ("Unsolved Mysteries", ["S:USBB3200018Q6", "P:6449369eb3ff17382cae5816"]),
    "midsomer": ("Midsomer Murders", ["S:USBC24000134A", "R:@Midsomer Murders"]),
    "witness": ("Silent Witness and New Tricks", ["R:@Silent Witness and New Tricks"]),
    "murder": ("Murder, She Wrote", ["S:US1800001D1", "R:@Murder, She Wrote"]),
    "meddet": ("Medical Detectives", ["S:GB3600001XM"]),
    "who": ("Classic Doctor Who", ["R:@Classic Doctor Who"]),
    "topgear": ("Top Gear", ["R:@Top Gear"]),
    "mythbusters": ("MythBusters", ["S:GB200005LI"]),
    "dog": ("Dog the Bounty Hunter", ["S:GB27000069E"]),
    "ghost": ("Ghost Hunters", ["S:US39000218V", "P:64e405b42b16ff56feb98444"]),
    "nosey": ("Nosey", ["S:USAJ34000022E"]),
    "phil": ("Dr. Phil", ["R:@Best of Dr. Phil"]),
    "jail": ("Jail", ["R:@JAIL"]),
    "ice": ("Ice Road Truckers", ["S:GB2700007YH"]),
    "ross": ("The Joy of Painting", ["R:@The Bob Ross Channel"]),
    "robotwars": ("Robot Wars", ["P:6470477fe536e0faaf10be9d", "S:GBBD500005ZG"]),
    "deal": ("Deal or No Deal", ["S:USBB4400017N3", "R:1e234e88e79d5de99b222cbe4361767a"]),
    "wipeout": ("Total Wipeout UK", ["S:GBBD3000001QB", "P:6515fb621fc969615e69d16e"]),
    "feud": ("Family Feud", ["S:US490000330", "P:64b710b44612b1f48e9ad31a"]),
    "buzzr": ("Buzzr", ["R:@BUZZR"]),
    "wwe": ("WWE Superstar Central", ["S:US700005ID"]),
    "monsterjam": ("Monster Jam", ["S:US44000290Q", "R:@Monster Jam"]),
    "vevo90": ("Vevo 90s & 00s", ["S:GBBC2100002HP"]),
    "xite90": ("XITE 90s Throwback", ["S:CABB2600018T4", "P:6889430a3b7708975e7c07e3"]),
    "now80": ("Now 80s", ["S:@GB:That's 80s"]),
    "vevo70": ("Vevo 70s & 80s", ["S:@GB:Vevo '70s & '80s"]),
    "prairie": ("Little House on the Prairie", ["S:US18000078A", "R:@Little House on the Prairie"]),
    "columbo": ("Universal Crime", ["R:@Universal Crime"]),
    "carol": ("The Carol Burnett Show", ["R:@The Carol Burnett Show"]),
    "carson": ("Johnny Carson TV", ["R:@Johnny Carson TV"]),
    "hillbillies": ("FilmRise Classic TV", ["R:@FilmRise Classic TV"]),
    "arthur": ("Arthur", ["G:65a061008b6d8fe79ee1ddc9"]),
    "barney": ("Barney & Friends", ["S:US1600011FY"]),
    "wiggles": ("The Wiggles", ["G:68e0371d8bbd79d66c631ab2"]),
    "faves": ("Sony One FAVES", ["S:GB300007J7", "G:6920df415cbe620c1f9b6bab"]),
    "getcom": ("GET Comedy", ["R:1da659db3ce914b59c2823fbe6529d76"]),
    "great": ("GREAT Comedy", ["R:efdf5e2effd5aa4cee1792593d9cc629"]),
    "laworder": ("Law & Order", ["S:US3000015O4", "R:0e8076d22d4711f94cd261087500576a"]),
    "stargate": ("Stargate", ["P:686ece9798f4de63d27483b9"]),
    "vegas": ("Las Vegas", ["S:US180001143", "R:1c4a9f1c7a21521ab83fbf968ee9ae7f"]),
    "heat": ("In the Heat of the Night", ["R:108bd1c824eaca47592ec02c00f0a18a"]),
    "wildheart": ("Wild at Heart", ["S:GB24000118Y"]),
    "loser": ("The Biggest Loser", ["G:6515ff231fc969615e69d170"]),
    "badgirls": ("Bad Girls Club", ["S:US1800008PZ", "R:c43c911ff23d5f29bad3ae4cfa1ee819"]),
    "whisperer": ("Dog Whisperer", ["G:652a8b001b5c74bc83cf727c"]),
    "haunted": ("Most Haunted", ["G:692719bf5d6063fc5b96b699"]),
    "er": ("Untold Stories of the ER", ["S:GB3700009AO"]),
    "marvels": ("Modern Marvels", ["G:6a3000fa1864992bf479f3f4"]),
    "price": ("The Price Is Right", ["S:US5000052H1", "R:57716baa323e2fb356d638f04e5b277e"]),
    "comhits": ("Sony One Comedy HITS", ["S:GB300003UI", "G:6920d9db5028288613484a78"]),
    "acthits": ("Sony One Action HITS", ["S:GB3000041I", "G:692111d750fe592fd6d5b7da"]),
    "lampoon": ("National Lampoon", ["S:US1800015K5", "P:661fcbcf414d94009d1206ee"]),
    "addams": ("The Addams Family", ["P:689fb7110a486aeba3c7917c"]),
    "bewitched": ("Bewitched", ["G:6adf8f78cb8d426c748aed33"]),
    "dickvan": ("The Dick Van Dyke Show", ["R:b84d4953c086589c9d5202b7895552a7"]),
}

# These channels' listings give only the episode, so the characters in the blurb say which show it is.
SHOWS = {
    "seinfeld": [
        ("Seinfeld", r"\b(Jerry|George|Elaine|Kramer|Costanza|Newman)\b|A stand-up comedian and his three"),
        ("The Nanny", r"\b(Fran|Maxwell|Niles|Yetta|Sylvia)\b|\bC\.C\."),
        ("’Til Death", r"\b(Eddie|Joy|Steph|Starks?)\b"),
    ],
    "faves": [
        ("Married… with Children", r"\b(Al|Peg|Peggy|Bundys?|Bud|Marcy|Jefferson)\b"),
        ("I Dream of Jeannie", r"\b(Jeannie|Tony|Bellows|Roger)\b"),
        ("Charlie’s Angels", r"\b(Charlie|Sabrina|Kelly|Kris|Jill|Bosley|Angels)\b"),
    ],
}


def stamp(s):
    return int(datetime.strptime(s, "%Y%m%d%H%M%S %z").timestamp())


def fetch(url, headers={}, tries=4, timeout=90):
    req = urllib.request.Request(url, headers=dict({"User-Agent": "square-eyes-guide"}, **headers))
    for attempt in range(tries):
        try:
            return urllib.request.urlopen(req, timeout=timeout).read()
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(10 * (attempt + 1) if tries > 2 else 1)


# Every source gives rows of (start, stop, title, episode, about).
def load(path):
    """Returns ({listing id: name}, {listing id: [rows]}) from an XMLTV file."""
    root = ET.fromstring(gzip.decompress(fetch(BASE + path)))
    names = {c.get("id"): (c.findtext("display-name") or "").strip() for c in root.findall("channel")}
    shows = {}
    for p in root.findall("programme"):
        shows.setdefault(p.get("channel"), []).append((
            stamp(p.get("start")), stamp(p.get("stop")),
            p.findtext("title") or "", p.findtext("sub-title") or "", p.findtext("desc") or ""))
    return names, shows


def number(url):
    """The channel number on the end of a Xumo address, or ""."""
    return (re.findall(r"xumo_channelId=(\d+)", url) or [""])[0]


def load_lg():
    """LG's own guide. Also returns {(address, number): listing id}, which is an exact match and not a guess."""
    raw = fetch(LG, {"x-device-country": "US", "x-device-language": "en"}, timeout=40)
    when = lambda s: int(datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z").timestamp())
    names, shows, at = {}, {}, {}
    for group in json.loads(zlib.decompress(base64.b64decode(raw)))["categories"]:
        for c in group.get("channels") or []:
            key, url = c["channelId"], c.get("mediaStaticUrl") or ""
            names[key] = (c.get("channelName") or "").strip()
            at[url.split("?")[0], number(url)] = key
            shows[key] = [(when(p["startDateTime"]), when(p["endDateTime"]), p.get("programTitle") or "", "", p.get("description") or "")
                          for p in c.get("programs") or []]
    return names, shows, at


def load_xumo(channel, now, had=()):
    """The schedule for one Xumo channel number. It is asked for hour by hour, for today in UTC;
    rows we already had are reused, so only the new ones are looked up."""
    had = {r[0]: (r[0], r[1], r[3] or r[2], "", r[4]) for r in had}      # back to how Xumo words it
    today = now - now % 86400
    begin = max([now] + [r[1] for r in had.values()])
    slots = {}
    for hour in range(begin // 3600 * 3600, today + 86400, 3600):
        try:
            for a in json.loads(fetch(XUMO + "channels/channel/%s/broadcast.json?hour=%d" % (channel, hour % 86400 // 3600), tries=2, timeout=20))["assets"]:
                slots[a["timestamps"]["start"]] = a["id"], a["timestamps"]["end"]
        except Exception:
            break
    rows = [r for r in had.values() if r[1] > now]
    for start in sorted(slots):
        if start in had:
            continue
        key, stop = slots[start]
        try:
            a = json.loads(fetch(XUMO + "assets/asset/%s.json?f=title&f=descriptions" % key, tries=2, timeout=20))
        except Exception:
            continue
        about = a.get("descriptions") or {}
        rows.append((start, stop, a.get("title") or "", "", next((about[k] for k in ("medium", "small", "large", "tiny") if about.get(k)), "")))
    rows.sort()
    # these end when the show does, and the ads that follow would leave a hole in the guide
    return [tuple(r[:1]) + ((rows[i + 1][0] if i + 1 < len(rows) and 0 < rows[i + 1][0] - r[1] < 1500 else r[1]),) + tuple(r[2:])
            for i, r in enumerate(rows)]


class Guides:
    """Every listing we can read, looked up as "S:GB300005ZR", "L:…", "X:99984056" and so on."""
    def __init__(self, now=None):
        self.now, self.data, self.at, self.xumo = now or int(time.time()), {}, {}, {}
        for key, path in FILES.items():
            try:
                self.data[key] = load(path)
                print("%s: %d channels" % (path, len(self.data[key][0])))
            except Exception as e:
                print("::warning::could not read %s: %s" % (path, e))
                self.data[key] = ({}, {})
        try:
            names, shows, self.at = load_lg()
            self.data["L"] = names, shows
            print("LG Channels: %d channels" % len(names))
        except Exception as e:
            print("::warning::could not read LG's guide: %s" % e)
            self.data["L"] = ({}, {})

    def load_xumo(self, wanted):
        """wanted is {channel number: rows from last time}"""
        with ThreadPoolExecutor(6) as pool:
            for n, rows in zip(wanted, pool.map(lambda n: load_xumo(n, self.now, wanted[n]), wanted)):
                self.xumo[n] = rows
        print("Xumo: %d of %d channels" % (sum(bool(r) for r in self.xumo.values()), len(wanted)))

    def rows(self, src):
        kind, ref = src.split(":", 1)
        if kind == "X":
            return self.xumo.get(ref, [])
        names, shows = self.data[kind]
        if ref.startswith("@"):
            region, _, want = ref[1:].rpartition(":") if kind == "S" else ("", "", ref[1:])
            ref = next((i for i, n in names.items() if n == want and i.startswith(region)), "")
        elif kind in PLEX:
            ref = PLEX[kind] + ref
        return sorted(r for r in shows.get(ref, []) if r[1] - r[0] < LONGEST)

    def ahead(self, src):
        """What is on now and later, or nothing if there is a hole right now."""
        rows = [r for r in self.rows(src) if r[1] > self.now]
        return rows if rows and rows[0][0] <= self.now else []

    def exact(self, url):
        """The listing that belongs to this very stream address, if there is one."""
        if number(url):
            return "X:" + number(url)
        key = self.at.get((url.split("?")[0], ""))
        return "L:" + key if key else None


def agree(a, b):
    """Do two listings describe the same channel? True, False, or None when there is too little to compare."""
    if not a or not b:
        return None
    since, until = max(a[0][0], b[0][0]) - 60, min(a[-1][1], b[-1][1]) - 60
    a, b = [r for r in a if since <= r[0] < until], [r for r in b if since <= r[0] < until]
    if len(a) > len(b):
        a, b = b, a
    if len(a) < 4:
        return None
    pairs = [(r, next((q for q in b if abs(q[0] - r[0]) <= 150), None)) for r in a]
    hits = [(r, q) for r, q in pairs if q]
    if len(hits) < 0.8 * len(a):
        return False
    # start times on the half hour can match by chance, so then the episode names have to match as well
    if sum(r[0] % 1800 < 60 for r, _ in hits) > 0.5 * len(hits):
        def words(rows):
            sets = [set(re.findall(r"[a-z0-9]{3,}", (r[2] + " " + r[3]).lower())) for r in rows]
            every = {w for s in sets for w in s if sum(w in t for t in sets) > 0.5 * len(sets)}     # the show's own name
            return [s - every for s in sets]
        named = [(x, y) for x, y in zip(words([r for r, _ in hits]), words([q for _, q in hits])) if x and y]
        if len(named) < 3:
            return None
        return sum(bool(x & y) for x, y in named) >= 0.6 * len(named)
    return True


def detail(src, g):
    """How useful a listing is: how many different episodes it names, then how far ahead it goes."""
    rows = g.ahead(src)
    told = {(r[2], r[3]) for r in rows[:12] if not re.match(r"^(S\d+ ?E\d+|(Season \d+,? )?Episode \d+|)$", r[3] or r[2], re.I)}
    return len(told), rows[-1][1] if rows else 0


def signature(channels):
    """Changes whenever a channel or an address does. The app works out the same number from its own list."""
    h = 5381
    for ch in "\n".join(c["id"] + " " + " ".join(c["urls"]) for c in channels):
        h = (h * 33 ^ ord(ch)) & 0xffffffff
    return h


def tidy(s):
    s = re.sub(r"\s{2,}", "; ", s.strip())            # the feeds drop semicolons and leave double spaces
    return re.sub(r"\s+", " ", s).strip(" ;")


def plain(s):
    return re.sub(r"[^a-z0-9]", "", s.lower().replace("é", "e").replace("the ", ""))


def label(channel, title, ep):
    """Leads with the useful part: on the Pokémon channel that is the episode, not "Pokémon"."""
    title = " ".join(title.split()).replace("Menance", "Menace")
    title = re.sub(r" \(English Dub\)$| \[English.*?(\]|$)| Season 0?\d+$", "", title)
    ep = re.sub(r" \[English.*?(\]|$)", "", ep)
    title = re.sub(r"^S\d+ E\d+ (?=\S)", "", title)
    ep = " ".join(ep.split()).lstrip(":! ").strip()
    m = re.match(r"^(.+?) - (S\d+ E\d+)$", title)
    if m and not ep:                                    # "Show - S1 E38": the show, then which episode
        title, ep = m.group(1).replace("Dragonball", "Dragon Ball"), m.group(2)
    m = re.match(r"^S0?(\d+) E0?(\d+)$", title)
    if m:
        return channel, "Season %s, episode %s" % m.groups()
    m = re.match(r"^(?:Season (\d+),? )?Episode (\d+)$", title, re.I)
    if m and not ep:
        return channel, ("Season %s, episode %s" % m.groups()) if m.group(1) else "Episode " + m.group(2)
    if plain(ep) == plain(title):
        ep = ""
    m = re.match(r"^(?:A: ?)?Episode:? ?(\d+)$", ep)
    n = re.match(r"^S0?(\d+) E0?(\d+)$", ep)
    if m:
        ep = "Episode " + m.group(1)
    elif n:
        ep = "Season %s, episode %s" % n.groups()
    elif ep and plain(title) and (plain(title) in plain(channel) or plain(channel) in plain(title)):
        title, ep = ep, ""
    return title, ep


def shorten(s, n=170):
    s = tidy(s)
    if len(s) <= n:
        return s
    return s[:n - 1].rsplit(" ", 1)[0].rstrip(",;:. ") + "…"


def fits(src, urls):
    """False for listings that belong to another feed than the one this channel leads with."""
    return src not in GOES_WITH or any(mark in urls[0] for mark in GOES_WITH[src])


def hand_set(cid, urls):
    """The sources set by hand for a channel, as far as they go with the feed it is playing."""
    return [s for s in CHANNELS.get(cid, ("", []))[1] if fits(s, urls)]


def pick_sources(cid, urls, g, book, say=print):
    """The sources for a channel, best first."""
    wrong = book.get("wrong", {}).get(cid, [])
    hand = [s for s in hand_set(cid, urls) if s not in wrong]
    more = [f["source"] for f in book.get("channels", {}).get(cid, []) if any(rs.same(f["for"], u) for u in urls[:1])]
    listed = hand + [s for s in more if s not in hand]
    exact = g.exact(urls[0])
    truth = g.ahead(exact) if exact else []
    if truth:
        for s in listed[:]:
            if agree(g.ahead(s), truth) is False:
                say("%s: %s is not this channel, going by the stream's own guide" % (cid, s))
                listed.remove(s)
        # Xumo's own guide names every episode; LG's only gives the show, so there the others go first
        listed = [exact] + listed if exact[0] == "X" else listed + [exact]
    # these all describe the same channel, so if the first is short on episode names a fuller one can lead
    live = [s for s in listed if g.ahead(s)]
    if live and detail(live[0], g)[0] <= 2:
        best = max(live, key=lambda s: detail(s, g)[0])
        if detail(best, g)[0] >= 4:
            listed = [best] + [s for s in listed if s != best]
    return listed


def listing(cid, name, sources, g, late=False):
    """Returns ([[start, stop, title, episode, about]], the source it starts with).
    With late, a listing that only picks up again later on will do."""
    rows, first = [], None
    for src in sources:
        last = rows[-1][1] if rows else 0
        for start, stop, title, ep, about in g.rows(src):
            if stop <= g.now or start >= g.now + HOURS_AHEAD * 3600 or start < last - 60 or stop - start < 60:
                continue
            if not rows and start > g.now and not late:
                break                               # nothing on now from this source: try the next one
            t, e = label(name, title, ep)
            if not e:
                show = next((s for s, who in SHOWS.get(cid, []) if re.search(who, about)), "")
                t, e = (show, t) if show else (t, e)
            first = first or src
            rows.append([start, stop, t or name, e, "" if src in NOT_ENGLISH else shorten(about)])
            last = stop
    # one long show split by the feed into equal pieces reads better as one
    merged = []
    for r in rows:
        if merged and merged[-1][2:4] == r[2:4] and merged[-1][4] == r[4] and abs(r[0] - merged[-1][1]) < 120:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    return merged, first


def last_guide():
    try:
        return json.loads(fetch(LAST + "?t=%d" % time.time(), tries=2, timeout=30))
    except Exception:
        return {}


def main(out, if_older=0):
    old = last_guide()
    now = int(time.time())
    if if_older and now - old.get("updated", 0) < if_older * 60:
        print("The guide is only %d minutes old, so it can wait." % ((now - old["updated"]) / 60))
        return
    try:
        book = json.load(open(FOUND, encoding="utf-8"))
    except (OSError, ValueError):
        book = {}
    channels = rs.read_page(open(rs.PAGE, encoding="utf-8").read())
    before, came_from = old.get("channels", {}), old.get("from", {})
    g = Guides(now)
    g.load_xumo({number(c["urls"][0]): before.get(c["id"], []) if came_from.get(c["id"]) == "X:" + number(c["urls"][0]) else []
                 for c in channels if number(c["urls"][0])})
    guide, origin, kept, none = {}, {}, [], []
    for c in channels:
        cid = c["id"]
        name = CHANNELS[cid][0] if cid in CHANNELS else c["name"].replace("\\", "")
        sources = pick_sources(cid, c["urls"], g, book)
        rows, src = listing(cid, name, sources, g)
        if not rows:
            rows, src = [r for r in before.get(cid, []) if r[1] > now], came_from.get(cid)
            if rows and rows[0][0] <= now and fits(src, c["urls"]):
                kept.append(cid)
            else:
                rows, src = listing(cid, name, sources, g, late=True)
                if not rows:
                    none.append(cid)
                    continue
        guide[cid], origin[cid] = rows, src
    if kept:
        print("::warning::running on the last guide for: " + ", ".join(kept))
    print("No listings for %d: %s" % (len(none), ", ".join(none)))
    if len(guide) < len(CHANNELS) * 0.4:
        sys.exit("Only %d channels have listings, so the old guide is kept." % len(guide))
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"updated": now, "page": signature(channels), "from": origin, "channels": guide}, f, ensure_ascii=False, separators=(",", ":"))
    ahead = sorted((v[-1][1] - now) / 3600 for v in guide.values())
    print("%d of %d channels, listings run %.1f to %.1f hours ahead (middle %.1f)" % (
        len(guide), len(channels), ahead[0], ahead[-1], ahead[len(ahead) // 2]))


if __name__ == "__main__":
    args = sys.argv[1:]
    older = int(args.pop(args.index("--if-older") + 1)) if "--if-older" in args else 0
    main(next((a for a in args if not a.startswith("--")), "guide.json"), older)
