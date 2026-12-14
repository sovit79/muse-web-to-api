import sys, time
sys.path.insert(0, "/home/sovit/muse-web-to-api")
from muse_client import MuseClient
c = MuseClient(); c.connect()
page = c.page
page.keyboard.press("Escape")
tid = "77573fde-fffd-4591-931d-d8d7cb6b7caa"
page.goto(f"https://muse.ai/thread/{tid}", wait_until="domcontentloaded")
page.wait_for_timeout(4000)
print("url:", page.url, flush=True)
items = c.all_assistant()
print("assistant msgs in old thread:", len(items), flush=True)
for it in items:
    print("  ", it["id"], it["text"][:80].replace("\n"," "), flush=True)
page.screenshot(path="/home/sovit/muse-web-to-api/shots/20-reopen.png")
# thread row links
print(page.evaluate("""() => Array.from(document.querySelectorAll('[data-testid="hatch-thread-row"]')).map(r => ({t:(r.innerText||'').trim().slice(0,30).replace(/\\n/g,' | '), id:r.getAttribute('data-thread-id'), href:(r.querySelector('a')||{}).getAttribute ? (r.querySelector('a')||{}).getAttribute('href') : null}))"""), flush=True)
