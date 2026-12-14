#!/usr/bin/env python3
"""Drive the dedicated muse chromium (CDP 9223) with a snippet file.

Usage: drv.py snippet.py
The snippet runs with globals: p, browser, ctx, page.
Screenshots default to <repo>/shots/ (override with MUSE_SHOTS).
"""
import sys, os, json, time
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.environ.get("MUSE_SHOTS", os.path.join(HERE, "shots"))
os.makedirs(SHOTS, exist_ok=True)

def shot(name):
    path = os.path.join(SHOTS, name if name.endswith(".png") else name + ".png")
    page.screenshot(path=path, full_page=False)
    print("SHOT", path)

def text(sel=None, limit=4000):
    t = page.inner_text(sel) if sel else page.inner_text("body")
    print(t[:limit])

if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://127.0.0.1:9223")
        ctx = browser.contexts[0] if browser.contexts else browser.new_context()
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.set_default_timeout(20000)
        g = {"p": p, "browser": browser, "ctx": ctx, "page": page,
             "shot": shot, "text": text, "time": time, "json": json, "os": os}
        code = open(sys.argv[1], encoding="utf-8").read()
        exec(compile(code, sys.argv[1], "exec"), g)
