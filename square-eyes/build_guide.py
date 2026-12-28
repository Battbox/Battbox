#!/usr/bin/env python3
"""Builds guide.json, the TV guide for Square Eyes.

Each channel lists where its schedule comes from, best source first:
  S = Samsung TV Plus, R = Roku, P = Plex US, G = Plex UK (all public XMLTV files).
Most matches were checked by comparing the listing with the picture on screen; the rest
are the same broadcaster's own channel. If a listing looks wrong, change its source here.
Channels with no entry here had no listing that matched, so the app shows a plain
"back to back episodes" block for them instead of guessing.

Usage: python3 build_guide.py guide.json
"""
import gzip, json, re, sys, time, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime

BASE = "https://raw.githubusercontent.com/matthuisman/i.mjh.nz/master/"
FILES = {"S": "SamsungTVPlus/all.xml.gz", "R": "Roku/all.xml.gz", "P": "Plex/us.xml.gz", "G": "Plex/gb.xml.gz"}
PLEX = {"P": "6a1610bebdf296985fd95603-", "G": "64305451fc3be5947773c339-"}
HOURS_AHEAD = 24

# channel id in index.html: (name, [sources])
CHANNELS = {
    "pokemon": ("Pokémon", ["S:GB4200002K6"]),
    "yugioh": ("Yu-Gi-Oh!", ["S:GB1300002DM"]),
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


def load(path):
    """Returns ({channel id: name}, {channel id: [(start, stop, title, episode, about)]})."""
    req = urllib.request.Request(BASE + path, headers={"User-Agent": "square-eyes-guide"})
    for attempt in range(4):
        try:
            raw = urllib.request.urlopen(req, timeout=90).read()
            break
        except Exception:
            if attempt == 3:
                raise
            time.sleep(10 * (attempt + 1))
    root = ET.fromstring(gzip.decompress(raw))
    names = {c.get("id"): (c.findtext("display-name") or "").strip() for c in root.findall("channel")}
    shows = {}
    for p in root.findall("programme"):
        shows.setdefault(p.get("channel"), []).append((
            stamp(p.get("start")), stamp(p.get("stop")),
            p.findtext("title") or "", p.findtext("sub-title") or "", p.findtext("desc") or ""))
    return names, shows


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
    m = re.match(r"^S0?(\d+) E0?(\d+)$", title)
    if m:
        return channel, "Season %s, episode %s" % m.groups()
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
    return s[:n].rsplit(" ", 1)[0].rstrip(",;:. ") + "…"


def main(out):
    data = {}
    for key, path in FILES.items():
        try:
            data[key] = load(path)
            print("%s: %d channels" % (path, len(data[key][0])))
        except Exception as e:
            print("::warning::could not read %s: %s" % (path, e))
            data[key] = ({}, {})
    now = int(time.time())
    guide = {}
    for cid, (name, sources) in CHANNELS.items():
        rows = []
        for src in sources:
            kind, ref = src.split(":", 1)
            names, shows = data[kind]
            if ref.startswith("@"):
                region, _, want = ref[1:].rpartition(":") if kind == "S" else ("", "", ref[1:])
                ref = next((i for i, n in names.items() if n == want and i.startswith(region)), "")
            elif kind in PLEX:
                ref = PLEX[kind] + ref
            last = rows[-1][1] if rows else 0
            for start, stop, title, ep, about in sorted(shows.get(ref, [])):
                if stop <= now or start >= now + HOURS_AHEAD * 3600 or start < last - 60 or stop - start < 60:
                    continue
                if not rows and start > now:
                    break                               # nothing on now from this source: try the next one
                t, e = label(name, title, ep)
                if not e:
                    show = next((s for s, who in SHOWS.get(cid, []) if re.search(who, about)), "")
                    t, e = (show, t) if show else (t, e)
                rows.append([start, stop, t or name, e, shorten(about)])
                last = stop
        # one long show split by the feed into equal pieces reads better as one
        merged = []
        for r in rows:
            if merged and merged[-1][2:4] == r[2:4] and merged[-1][4] == r[4] and abs(r[0] - merged[-1][1]) < 120:
                merged[-1][1] = r[1]
            else:
                merged.append(r)
        if merged:
            guide[cid] = merged
        else:
            print("::warning::no listings right now for %s" % cid)
    if len(guide) < len(CHANNELS) * 0.4:
        sys.exit("Only %d channels have listings, so the old guide is kept." % len(guide))
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"updated": now, "channels": guide}, f, ensure_ascii=False, separators=(",", ":"))
    ahead = sorted((v[-1][1] - now) / 3600 for v in guide.values())
    print("%d of %d channels, listings run %.1f to %.1f hours ahead (middle %.1f)" % (
        len(guide), len(CHANNELS), ahead[0], ahead[-1], ahead[len(ahead) // 2]))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "guide.json")
