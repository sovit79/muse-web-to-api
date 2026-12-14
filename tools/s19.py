import sys, json
sys.path.insert(0, "/home/sovit/muse-web-to-api")
from muse_client import MuseClient
c = MuseClient(); c.connect()
page = c.page
page.goto("https://muse.ai/", wait_until="domcontentloaded")
page.wait_for_timeout(3500)
rows = page.query_selector_all('[data-testid="hatch-thread-row"]')
print("rows:", len(rows), flush=True)
for r in rows[:6]:
    html = r.evaluate("e => e.outerHTML")
    print("----", (r.inner_text() or '').strip().replace("\n", " | ")[:50])
    print(html[:600])
