import sys
sys.path.insert(0, "/home/sovit/muse-web-to-api")
from muse_client import MuseClient
c = MuseClient(); c.connect()
page = c.page
page.goto("https://muse.ai/", wait_until="domcontentloaded")
page.wait_for_timeout(3000)
page.click('[data-testid="hatch-dock-more"]')
page.wait_for_timeout(1500)
page.screenshot(path="/home/sovit/muse-web-to-api/shots/25-settings.png")
print(page.evaluate("""() => Array.from(document.querySelectorAll('[role=menu] *, [role=menuitem], [data-testid*=setting]')).map(e=>(e.innerText||'').trim()).filter(Boolean).slice(0,40)"""), flush=True)
print("--- thread view header ---", flush=True)
page.keyboard.press("Escape")
page.goto("https://muse.ai/thread/new", wait_until="domcontentloaded")
page.wait_for_timeout(3000)
print(page.evaluate("""() => Array.from(document.querySelectorAll('button')).map(b => (b.getAttribute('aria-label')||'')+' | '+(b.getAttribute('title')||'')+' | '+(b.getAttribute('data-testid')||'')).filter(s=>s.replace(/[| ]/g,'')).slice(0,25)"""), flush=True)
