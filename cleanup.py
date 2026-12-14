import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from muse_client import MuseClient

TARGETS = [
    "Reply with ping",
    "Respond with number one",
    "Winter car battery care tips",
    "Write agent weather response",
    "List numbers one to ten",
    "Write agent json for Seoul weather",
    "Check for prior chat context",
]
NEVER = {"main chat", "whatsapp"}

c = MuseClient(); c.connect()
page = c.page
page.goto("https://muse.ai/", wait_until="domcontentloaded")
page.wait_for_timeout(3000)

def titles():
    return page.evaluate("""() => Array.from(document.querySelectorAll('[data-testid="hatch-thread-row"]')).map(r => (r.innerText||'').trim().split('\\n')[0])""")

for target in TARGETS:
    rows = page.query_selector_all('[data-testid="hatch-thread-row"]')
    hit = None
    for r in rows:
        t = (r.inner_text() or "").strip().split("\n")[0].strip()
        if t == target and t.lower() not in NEVER:
            hit = r
            break
    if hit is None:
        print("SKIP (not found):", target, flush=True)
        continue
    hit.hover()
    page.wait_for_timeout(300)
    btn = hit.query_selector('button[aria-label="More thread actions"]')
    if btn is None:
        print("SKIP (no menu):", target, flush=True)
        continue
    btn.click()
    page.wait_for_timeout(900)
    item = None
    for it in page.query_selector_all('[role=menuitem]'):
        if (it.inner_text() or "").strip().lower() in ("delete", "삭제"):
            item = it
            break
    if item is None:
        print("SKIP (no delete item):", target, flush=True)
        page.keyboard.press("Escape")
        continue
    item.click()
    page.wait_for_timeout(900)
    ok = False
    for b in page.query_selector_all('[role=alertdialog] button, [role=dialog] button'):
        if (b.inner_text() or "").strip().lower() in ("delete", "삭제"):
            b.click()
            ok = True
            break
    page.wait_for_timeout(2000)
    print(("DELETED " if ok else "NO-CONFIRM ") + target, flush=True)

print("remaining:", titles(), flush=True)
page.screenshot(path=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "shots", "28-after-cleanup.png"))
