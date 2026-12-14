import sys, time
sys.path.insert(0, "/home/sovit/muse-web-to-api")
from muse_client import MuseClient
c = MuseClient(); c.connect()
page = c.page
print("url:", page.url, flush=True)
page.screenshot(path="/home/sovit/muse-web-to-api/shots/16-state.png")
print("composer:", page.query_selector('textarea[aria-label="Message"]') is not None, flush=True)
print(page.evaluate("""() => Array.from(document.querySelectorAll('button,[data-testid]')).slice(0,30).map(b=>b.getAttribute('data-testid')+' :: '+(b.getAttribute('aria-label')||'')+' :: '+(b.innerText||'').trim().slice(0,30).replace(/\\n/g,' '))"""), flush=True)
