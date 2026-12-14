import sys, json
sys.path.insert(0, "/home/sovit/muse-web-to-api")
from muse_client import MuseClient
c = MuseClient(); c.connect()
page = c.page
reqs = []
page.on("request", lambda r: reqs.append((r.method, r.url, (r.post_data or "")[:300]))
        if r.method != "GET" or "/api/" in r.url or "hatch" in r.url else None)
page.goto("https://muse.ai/", wait_until="domcontentloaded")
page.wait_for_timeout(3500)

TARGET = sys.argv[1] if len(sys.argv) > 1 else "Reply with only OK"
rows = page.query_selector_all('[data-testid="hatch-thread-row"]')
row = None
for r in rows:
    t = (r.inner_text() or "").strip()
    if t.split("\n")[0].strip() == TARGET:
        row = r
        break
print("found row:", row is not None, flush=True)
if row:
    row.hover()
    page.wait_for_timeout(300)
    mo = row.query_selector('button[aria-label="More thread actions"]')
    print("row menu button:", mo is not None, flush=True)
    if mo is None:
        mo = row.query_selector('button')
    mo.click()
    page.wait_for_timeout(1000)
    items = page.query_selector_all('[role=menuitem]')
    print("menu items:", [(i.inner_text() or '').strip() for i in items], flush=True)
    page.screenshot(path="/home/sovit/muse-web-to-api/shots/23-del-menu.png")
    for i in items:
        if "delete" in (i.inner_text() or "").strip().lower():
            reqs.clear()
            i.click()
            page.wait_for_timeout(1500)
            page.screenshot(path="/home/sovit/muse-web-to-api/shots/24-del-confirm.png")
            dlg = page.query_selector('[role=alertdialog],[role=dialog]')
            print("dialog:", dlg.inner_text()[:200] if dlg else None, flush=True)
            # confirm button
            for b in page.query_selector_all('button'):
                t = (b.inner_text() or "").strip()
                if t.lower() in ("delete", "삭제"):
                    b.click()
                    break
            page.wait_for_timeout(2500)
            print("requests after delete:", flush=True)
            for m, u, d in reqs[-15:]:
                print(" ", m, u[:160], d[:200], flush=True)
            break
print("remaining titles:", flush=True)
print(page.evaluate("""() => Array.from(document.querySelectorAll('[data-testid="hatch-thread-row"]')).map(r => (r.innerText||'').trim().split('\\n')[0]).slice(0,12)"""), flush=True)
