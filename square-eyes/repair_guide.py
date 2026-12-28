#!/usr/bin/env python3
"""Nightly repair for the Square Eyes TV guide. Runs after repair_streams.py.

What it does each night
  1. For every channel with listings, looks for spare listings of the same channel, so there is
     something to fall back on. A spare has to agree with the one in use, show by show.
  2. For every channel with none, looks for listings with the same channel name and only accepts one when
       - it carries on exactly where the lost listing left off, or
       - the stream it belongs to shows the same pictures at the same time as ours (watch_match.py).
     A matching name alone is never enough: different countries often run different schedules
     under one name.
  3. Checks picture matches again every couple of weeks, and drops one that has stopped matching.
It writes guide-sources.json, which build_guide.py reads. It never touches the page.

Usage: python3 repair_guide.py [--dry-run]
"""
import json, sys, time
from datetime import date
import build_guide as bg
import repair_streams as rs
import watch_match as wm

SPARES, ROUNDS, PAUSE, AT_ONCE, MOST_TONIGHT = 2, 3, 150, 5, 20
GIVE_UP, AGAIN, RECHECK = 3, 14, 14        # nights in a row to try a listing, then days to leave it; days a match stands
SPEAKS_ENGLISH = ("US", "GB", "CA", "IN", "AU", "NZ")
# The streams that go with each set of listings.
STREAMS = {"S:US": "us_samsung", "S:GB": "uk_samsung", "S:CA": "ca_samsung", "S:IN": "in_samsung",
           "S:AU": "au_samsung", "S:NZ": "nz_samsung", "R": "us_roku", "P": "us_plex"}
CALLED = {"S": "Samsung TV Plus", "R": "Roku", "P": "Plex", "G": "Plex", "L": "LG Channels", "X": "Xumo"}


def names_for(c):
    return {rs.norm(n) for n in rs.NAMES.get(c["id"], []) + [c["name"].replace("\\", "")]}


def by_name(g):
    """{tidied name: [listing]} over every guide."""
    out = {}
    for kind, (names, _) in g.data.items():
        for key, name in names.items():
            if kind == "S" and not key.startswith(SPEAKS_ENGLISH):
                continue
            if kind in bg.PLEX:
                if not key.startswith(bg.PLEX[kind]):
                    continue
                key = key[len(bg.PLEX[kind]):]
            out.setdefault(rs.norm(name), []).append("%s:%s" % (kind, key))
    return out


def stream_lists():
    out = {}
    for key, name in STREAMS.items():
        try:
            _, body, _ = rs.get(rs.IPTV % name, limit=8000000, timeout=40)
        except rs.Bad as e:
            print("::warning::could not read the %s list (%s)" % (name, e.why))
            continue
        for title, url in rs.read_list(body.decode("utf-8", "replace")):
            url = rs.usable(url)
            if url:
                out.setdefault(key, {}).setdefault(rs.norm(title), url)
    return out


def stream_of(src, wanted, lists, g):
    """The stream a listing belongs to, if we know one."""
    kind, key = src.split(":", 1)
    if kind == "L":
        at = next((a for a, k in g.at.items() if k == key), None)
        return at and at[0] + ("?ads.xumo_channelId=" + at[1] if at[1] else "")
    known = lists.get("S:" + key[:2] if kind == "S" else kind, {})
    return next((known[n] for n in wanted if n in known), None)


def days(since, today):
    return (today - date.fromisoformat(since)).days if since else 10 ** 6


def spares_for(cid, trusted, others, g):
    """Listings that agree with the trusted one, most useful first."""
    rows = g.ahead(trusted)
    fits = [s for s in others if bg.agree(g.ahead(s), rows)]
    return sorted(fits, key=lambda s: bg.detail(s, g), reverse=True)[:SPARES]


def look(queue, today, tried, rounds=ROUNDS, pause=PAUSE):
    """queue is [(channel id, our address, {listing: its stream})]. Watches both sides and returns
    {channel id: listing} for the ones that show the same thing."""
    match, seen = {}, set()
    for n in range(rounds):
        todo = [q for q in queue if q[0] not in match]
        if not todo:
            break
        if n:
            time.sleep(pause)                       # both may have been in an ad break
        for k in range(0, len(todo), AT_ONCE):
            part = todo[k:k + AT_ONCE]
            film = wm.watch(list(dict.fromkeys(u for _, ours, refs in part for u in [ours] + list(refs.values()))))
            for cid, ours, refs in part:
                best = None
                for src, url in refs.items():
                    same, apart, share, compared = wm.compare(film[ours], film[url])
                    print("  %s and %s: %s (%d%% of %d frames, %.0f seconds apart)" % (
                        cid, src, "same" if same else "no match" if film[ours] and film[url] else "could not watch both", share * 100, compared, abs(apart)))
                    if film[ours] and film[url]:
                        seen.add((cid, src))
                    if same and (best is None or abs(apart) < best):       # the closest in time is the closest relative
                        best, match[cid] = abs(apart), src
    for cid, src in seen:
        if match.get(cid) != src:
            t = tried.setdefault(cid, {}).setdefault(src, {"times": 0})
            t["times"], t["last"] = t["times"] % GIVE_UP + 1, today.isoformat()
    return match


def main(dry):
    today = date.today()
    channels = rs.read_page(open(rs.PAGE, encoding="utf-8").read())
    try:
        book = json.load(open(bg.FOUND, encoding="utf-8"))
    except (OSError, ValueError):
        book = {}
    found, tried, wrong = {}, book.get("tried", {}), {}
    old = bg.last_guide()
    g = bg.Guides()
    if sum(bool(names) for names, _ in g.data.values()) < 3:
        print("Most of the guides could not be read, so nothing was changed.")
        return
    g.load_xumo({bg.number(c["urls"][0]): [] for c in channels if bg.number(c["urls"][0])})
    names, notes, queue, lost = by_name(g), [], [], []

    for c in channels:
        cid, main_url = c["id"], c["urls"][0]
        hand = bg.CHANNELS.get(cid, ("", []))[1]
        said = []
        exact = g.exact(main_url)
        if exact and g.ahead(exact):                # the stream's own guide is there to judge the others by
            sources = bg.pick_sources(cid, c["urls"], g, dict(book, wrong={}), said.append)
            bad = [s for s in hand if s not in sources]
            if bad and bad != book.get("wrong", {}).get(cid):
                notes += said
        else:
            sources = bg.pick_sources(cid, c["urls"], g, book, said.append)
            bad = book.get("wrong", {}).get(cid, [])
        if bad:
            wrong[cid] = bad
        had = [f for f in book.get("channels", {}).get(cid, []) if rs.same(f["for"], main_url)]
        wanted = names_for(c)
        others = [s for n in wanted for s in names.get(n, []) if s not in sources and s not in wrong.get(cid, []) and g.ahead(s)]
        entry = lambda s, how: {"source": s, "from": CALLED[s[0]], "how": how, "for": main_url, "since": today.isoformat()}

        live = [s for s in sources if g.ahead(s)]
        if not live:
            # did one of them carry on from the listing we lost?
            rows = [r for r in old.get("channels", {}).get(cid, []) if r[1] > g.now]
            heir = next((s for s in sorted(others, key=lambda s: bg.detail(s, g), reverse=True) if bg.agree(g.ahead(s), rows)), None)
            if heir:
                had, live = had + [entry(heir, "carries on from the listing that went")], [heir]
                others.remove(heir)
                notes.append("%s: listings found again in %s" % (cid, CALLED[heir[0]]))
        if live:
            # keep the spares that still agree, and top them up
            spare = [f for f in had if f["how"] == "agrees with the one in use"]
            solid = [f for f in had if f not in spare]
            spare = [f for f in spare if bg.agree(g.ahead(f["source"]), g.ahead(live[0])) is not False][:SPARES]
            if len(spare) < SPARES:
                new = spares_for(cid, live[0], [s for s in others if s not in [f["source"] for f in had]], g)
                spare += [entry(s, "agrees with the one in use") for s in new[:SPARES - len(spare)]]
            had = solid + spare
            due = [f for f in solid if f["how"] == "same pictures" and days(f.get("checked", f["since"]), today) >= RECHECK]
        else:
            lost.append(cid)
            due = []
        found[cid] = had
        if due:
            queue.append((cid, main_url, {due[0]["source"]: due[0]["source"]}))
        elif not live:
            rest = [s for s in sorted(others, key=lambda s: bg.detail(s, g), reverse=True)
                    if tried.get(cid, {}).get(s, {}).get("times", 0) < GIVE_UP or days(tried[cid][s].get("last"), today) >= AGAIN]
            if rest:
                queue.append((cid, main_url, {s: s for s in rest}))

    # the ones that need watching
    if queue and wm.FFMPEG:
        lists, ready = stream_lists(), []
        for cid, ours, refs in queue:
            wanted = names_for(next(c for c in channels if c["id"] == cid))
            refs = {s: stream_of(s, wanted, lists, g) for s in refs}
            refs = dict([(s, u) for s, u in refs.items() if u][:4])
            if refs:
                ready.append((cid, ours, refs))
        # longest since the last look goes first
        ready.sort(key=lambda q: max([t.get("last", "") for t in tried.get(q[0], {}).values()] or [""]))
        print("Watching %d channels to compare pictures" % len(ready[:MOST_TONIGHT]))
        match = look(ready[:MOST_TONIGHT], today, tried)
        for cid, ours, refs in ready[:MOST_TONIGHT]:
            src = match.get(cid)
            known = next((f for f in found[cid] if f["source"] in refs), None)
            if src and known:
                known["checked"] = today.isoformat()
                known.pop("misses", None)
            elif src:
                found[cid].append({"source": src, "from": CALLED[src[0]], "how": "same pictures", "for": ours, "since": today.isoformat()})
                wanted = names_for(next(c for c in channels if c["id"] == cid))
                others = [s for n in wanted for s in names.get(n, []) if s != src]
                for s in spares_for(cid, src, others, g):
                    found[cid].append({"source": s, "from": CALLED[s[0]], "how": "agrees with the one in use", "for": ours, "since": today.isoformat()})
                # episode names beat bare ones, so the fullest of the matching listings leads
                found[cid].sort(key=lambda f: bg.detail(f["source"], g), reverse=True)
                notes.append("%s: listings found in %s, same pictures as our stream" % (cid, CALLED[src[0]]))
                tried.pop(cid, None)
            elif known:
                known["misses"] = known.get("misses", 0) + 1
                if known["misses"] >= GIVE_UP:
                    found[cid] = []
                    notes.append("%s: its listings stopped matching the stream, so they were dropped" % cid)
    elif queue:
        print("::warning::no ffmpeg here, so nothing could be compared by picture")

    found = {k: v for k, v in found.items() if v}
    tried = {k: v for k, v in tried.items() if k in {c["id"] for c in channels} and k not in found}
    still = [c for c in lost if c not in found]
    count = sum(len(v) for v in found.values())
    report = ["# Square Eyes guide check, %s" % today, "",
              "%d of %d channels have listings, with %d spare or found sources on file." % (len(channels) - len(still), len(channels), count), ""]
    report += ["- " + n for n in notes] or ["Nothing needed fixing."]
    report += ["", "No listings yet: " + ", ".join(still)] if still else []
    print("\n".join(report))
    rs.finish(report)
    if dry:
        print("\nDry run: nothing saved.")
        return
    with open(bg.FOUND, "w", encoding="utf-8") as f:
        json.dump({"note": "Written by repair_guide.py: where else each channel's listings can come from, and how we know.",
                   "channels": dict(sorted(found.items())), "wrong": dict(sorted(wrong.items())), "tried": dict(sorted(tried.items()))},
                  f, indent=1, ensure_ascii=False)
        f.write("\n")


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
