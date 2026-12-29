#!/usr/bin/env python3
"""Temporary (try-out branch only): what is inside the new channels' streams (codecs, segment type,
and whether a web page is allowed to fetch the segments)?"""
import os, re, sys, urllib.parse
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import sync_streams as ss

with open(ss.HTML_FILE, encoding="utf-8") as f:
    channels = [c for c in ss.read_channels(f.read()) if c.get("stvp") or c["id"] in ("alarabiya", "zee-alwan", "bab-al-hara")]

def text(body):
    return ss._playlist_text(body) or ""

for c in channels:
    u = c["streams"][0]
    try:
        _, h, body, final = ss._get(u)
        master = text(body)
        infs = [l for l in master.splitlines() if l.startswith("#EXT-X-STREAM-INF")]
        codecs = sorted({m.group(1) for l in infs for m in [re.search(r'CODECS="([^"]+)"', l)] if m})
        res = sorted({m.group(1) for l in infs for m in [re.search(r"RESOLUTION=(\d+x\d+)", l)] if m})
        audio = [l[:160] for l in master.splitlines() if l.startswith("#EXT-X-MEDIA")][:2]
        var = next((l.strip() for l in master.splitlines() if l.strip() and not l.startswith("#")), "")
        vurl = urllib.parse.urljoin(final, var) if var else final
        _, vh, vbody, vfinal = ss._get(vurl) if var else (0, h, body, final)
        media = text(vbody)
        tags = sorted({l.split(":")[0] for l in media.splitlines() if l.startswith("#EXT") })
        seg = next((l.strip() for l in media.splitlines() if l.strip() and not l.startswith("#")), "")
        surl = urllib.parse.urljoin(vfinal, seg)
        try:
            _, sh, sbody, sfinal = ss._get(surl, byte_range=(0, 1023), limit=2048)
            sinfo = "seg %s type=%s acao=%s first=%s" % (urllib.parse.urlparse(sfinal).netloc[:60], sh.get("Content-Type") or sh.get("content-type"),
                                                         sh.get("Access-Control-Allow-Origin") or sh.get("access-control-allow-origin"), sbody[:8].hex())
        except Exception as e:
            sinfo = "seg FAILED %s: %s" % (urllib.parse.urlparse(surl).netloc[:60], ss._short(e))
        print("%-18s codecs=%s res=%s | variant acao=%s tags=%s | %s | seg name=%s%s" % (
            c["id"], codecs, res[-1:] + res[:1], vh.get("Access-Control-Allow-Origin") or vh.get("access-control-allow-origin"),
            ",".join(t.replace("#EXT-X-", "").replace("#EXT", "") for t in tags)[:150], sinfo, seg.split("?")[0][-40:], (" | " + " ".join(audio)) if audio else ""), flush=True)
    except Exception as e:
        print("%-18s FAILED %s" % (c["id"], ss._short(e)), flush=True)
