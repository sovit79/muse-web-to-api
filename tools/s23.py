import sys, time
sys.path.insert(0, "/home/sovit/muse-web-to-api")
from muse_client import MuseClient
c = MuseClient(); c.connect()
page = c.page
page.goto("https://muse.ai/thread/new", wait_until="domcontentloaded")
page.wait_for_timeout(2500)
before = c.msg_ids()
c.send("ping 이라고만 답해")
t0 = time.time(); last=""; stable=0
while time.time()-t0 < 90:
    time.sleep(1.0)
    new = c.new_assistant_msgs(before)
    cur = c.assistant_text(new[-1]["id"]) if new else ""
    if cur and cur == last:
        stable += 1
        if stable >= 2 and not c.generating():
            break
    else:
        stable = 0
    last = cur
print("reply:", repr(last), "url:", page.url, flush=True)
tid = page.url.rsplit("/", 1)[-1]
page.wait_for_timeout(2500)  # let the title/row appear
rows = page.query_selector_all('[data-testid="hatch-thread-row"]')
print("rows:", len(rows), flush=True)
for r in rows[:6]:
    print("  ", r.get_attribute("aria-current"), "|", (r.inner_text() or "").strip().split("\n")[0], flush=True)
page.screenshot(path="/home/sovit/muse-web-to-api/shots/27-current-row.png")
print("tid", tid, flush=True)
