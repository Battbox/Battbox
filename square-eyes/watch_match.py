"""Checks whether two live streams are showing the same thing, by comparing their pictures.

Used by repair_guide.py: a listing with the right name is only trusted for a channel when the
stream that listing belongs to shows the same pictures, at the same time, as the stream the app plays.
"""
import re, shutil, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin
import repair_streams as rs

FPS, SECONDS, SLIP = 2, 60, 90             # frames a second, how long to watch, most seconds apart
MOST = 30000000                            # bytes in one piece of video
W, H = 9, 8


def tool():
    """ffmpeg, from the system or from the imageio-ffmpeg package."""
    path = shutil.which("ffmpeg")
    try:
        return path or __import__("imageio_ffmpeg").get_ffmpeg_exe()
    except ImportError:
        return None


FFMPEG = tool()


def levels(url):
    """The quality levels of a stream, smallest first. The smallest is plenty for this, and quick to fetch."""
    where, text, _ = rs.playlist(url)
    found = re.findall(r"#EXT-X-STREAM-INF:([^\n]*)\n(?:\s*#[^\n]*\n|\s*\n)*([^\n#]+)", text)

    def size(level):
        m = re.search(r"(?<!-)BANDWIDTH=(\d+)", level[0])
        return int(m.group(1)) if m else 0
    found.sort(key=lambda l: ("RESOLUTION" not in l[0], size(l)))
    return [urljoin(where, l[1].strip()) for l in found] or [where]


def fingerprints(video):
    """One 64-bit fingerprint per frame, or None for a black or blank one."""
    cmd = [FFMPEG, "-v", "error", "-flags", "+output_corrupt", "-flags2", "+showall", "-i", "pipe:0", "-an", "-sn", "-vf",
           "fps=%d,crop=iw*0.7:ih*0.7,scale=%d:%d:flags=area,format=gray" % (FPS, W, H), "-f", "rawvideo", "pipe:1"]
    try:
        raw = subprocess.run(cmd, input=video, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=40).stdout
    except subprocess.TimeoutExpired:
        return []
    out = []
    for k in range(0, len(raw) - W * H + 1, W * H):
        f = raw[k:k + W * H]
        bits = 0
        for y in range(H):
            for x in range(W - 1):
                bits = bits << 1 | (f[y * W + x] > f[y * W + x + 1])
        out.append(bits if max(f) - min(f) >= 24 else None)
    return out


def record(url):
    """Downloads a minute or so of a stream. Returns [(length in seconds, video or None)] with nothing skipped."""
    got, stop = {}, time.time() + SECONDS
    try:
        level = None
        for option in levels(url)[:3]:                        # the first one that has a picture and not only sound
            where, text, _ = rs.playlist(option)
            if re.search(r"#EXT-X-KEY:METHOD=(?!NONE)", text):
                return []
            first = rs.pieces(text)
            start = re.search(r'#EXT-X-MAP:URI="([^"]+)"', text)
            head = rs.get(urljoin(where, start.group(1)))[1] if start else b""
            if first and fingerprints(head + rs.get(urljoin(where, first[-1]), limit=MOST)[1]):
                level = option
                break
        if not level:
            return []
        while True:
            where, text, _ = rs.playlist(level)
            n = int((re.search(r"#EXT-X-MEDIA-SEQUENCE:(\d+)", text) or [0, 0])[1])
            pieces = re.findall(r"#EXTINF:([\d.]+)[^\n]*\n(?:\s*#[^\n]*\n|\s*\n)*([^\n#]+)", text)
            for i, (secs, piece) in list(enumerate(pieces))[-12:]:
                if n + i not in got:
                    try:
                        got[n + i] = float(secs), head + rs.get(urljoin(where, piece.strip()), limit=MOST)[1]
                    except rs.Bad:
                        got[n + i] = float(secs), None
            if time.time() > stop:
                break
            time.sleep(3)
    except rs.Bad:
        pass
    if not got:
        return []
    usual = sorted(s for s, _ in got.values())[len(got) // 2]
    return [got.get(k, (usual, None)) for k in range(min(got), max(got) + 1)][-60:]


def frames(recording):
    out = []
    for secs, video in recording:
        want = max(1, round(secs * FPS))
        out += ((fingerprints(video) if video else []) + [None] * want)[:want]      # a missing piece still takes up its time
    return out


def compare(a, b):
    """Returns (same, seconds apart, share of frames that match, how many were compared)."""
    best = (False, 0, 0.0, 0)
    for slip in range(-SLIP * FPS, SLIP * FPS + 1):
        pairs = [(a[i], b[i + slip]) for i in range(max(0, -slip), min(len(a), len(b) - slip))]
        pairs = [(p, q) for p, q in pairs if p is not None and q is not None]
        if len(pairs) < 20 * FPS:
            continue
        hits = [p for p, q in pairs if bin(p ^ q).count("1") <= 10]
        share = len(hits) / len(pairs)
        # a still slide would match anything that shows the same slide, so the picture has to change
        cuts = sum(bin(x ^ y).count("1") > 14 for x, y in zip(hits, hits[1:]))
        if share > best[2]:
            best = (share >= 0.7 and cuts >= 4, slip / FPS, share, len(pairs))
    return best


def watch(urls):
    """{address: fingerprints}, all recorded over the same minute or so."""
    with ThreadPoolExecutor(max(1, len(urls))) as pool:
        tapes = list(pool.map(record, urls))
    with ThreadPoolExecutor(2) as pool:                      # working out the pictures is the slow part
        return dict(zip(urls, pool.map(frames, tapes)))
