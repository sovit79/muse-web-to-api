import sys
sys.path.insert(0, "/home/sovit/muse-web-to-api")
from muse_client import MuseClient
c = MuseClient(); c.connect()
page = c.page
tid = sys.argv[1] if len(sys.argv) > 1 else "77573fde-fffd-4591-931d-d8d7cb6b7caa"
page.goto(f"https://muse.ai/thread/{tid}", wait_until="domcontentloaded")
page.wait_for_timeout(3500)
print("url:", page.url, flush=True)
btns = page.query_selector_all('button[aria-label="More options"]')
print("more options buttons:", len(btns), flush=True)
if btns:
    btns[-1].click()
    page.wait_for_timeout(1200)
    page.screenshot(path="/home/sovit/muse-web-to-api/shots/22-thread-menu.png")
    print(page.evaluate("""() => Array.from(document.querySelectorAll('[role=menu] [role=menuitem], [role=menu] button, [role=menuitem]')).map(e => (e.innerText||'').trim()).filter(Boolean)"""), flush=True)
    print(page.evaluate("""() => Array.from(document.querySelectorAll('[role=menu]')).map(m => (m.innerText||'').trim().slice(0,300))"""), flush=True)
