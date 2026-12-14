import sys, time
sys.path.insert(0, "/home/sovit/muse-web-to-api")
from muse_client import MuseClient
c = MuseClient(); c.connect()
page = c.page
page.keyboard.press("Escape")
page.goto("https://muse.ai/", wait_until="domcontentloaded")
page.wait_for_timeout(3000)
page.click('[data-testid="hatch-nav-chat"]', timeout=10000)
page.wait_for_timeout(2500)
page.screenshot(path="/home/sovit/muse-web-to-api/shots/21-chatlist.png")
print("url:", page.url, flush=True)
print(page.evaluate("""() => Array.from(document.querySelectorAll('[role=dialog],[data-testid*=chatlist],[data-testid*=chat-list],nav')).slice(0,6).map(n => (n.innerText||'').slice(0,800))"""), flush=True)
