import sys, time
sys.path.insert(0, "/home/sovit/muse-web-to-api")
from muse_client import MuseClient
c = MuseClient(); c.connect()
page = c.page
page.goto("https://muse.ai/", wait_until="domcontentloaded")
page.wait_for_timeout(3000)
print(page.evaluate("""() => Array.from(document.querySelectorAll('[data-testid="hatch-thread-row"]')).map(r => (r.innerText||'').trim().split('\\n')[0])"""), flush=True)
