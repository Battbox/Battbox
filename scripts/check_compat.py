#!/usr/bin/env python3
"""Fails if the page uses CSS that older Android TV / Fire TV browser engines drop silently.

Usage: python3 scripts/check_compat.py libnan-tv.html"""
import re, sys
html = open(sys.argv[1], encoding="utf-8").read()
css = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.S))
css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
bad = []
for m in re.finditer(r"([a-z-]+)\s*:\s*([^;{}]*\d(?:dvh|svh|lvh|dvw)[^;{}]*)", css):
    prop = m.group(1)
    before = css[max(0, m.start() - 160):m.start()]
    block = before[before.rfind("{") + 1:]
    if not re.search(r"(?:^|;)\s*" + re.escape(prop) + r"\s*:[^;]*\d(?:vh|vw|%|px)\s*;?\s*$", block):
        bad.append("%s:%s has no plain fallback before it" % (prop, m.group(2)))
for pat, why in ((r"\binset\s*:", "inset: (before Chrome 87)"), (r":has\(", ":has()"), (r"@container", "@container"),
                 (r"color-mix\(", "color-mix()"), (r"@layer", "@layer"), (r"(?<![\w-])aspect-ratio\s*:", "aspect-ratio (before Chrome 88)"),
                 (r"&\s*[.:#\[>+~]", "CSS nesting")):
    n = len(re.findall(pat, css))
    if n: bad.append("%s used %d time(s)" % (why, n))
if bad:
    print("COMPAT FAIL:\n  " + "\n  ".join(bad)); sys.exit(1)
print("compat OK (%d chars of CSS checked)" % len(css))
