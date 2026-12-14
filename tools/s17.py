import sys
sys.path.insert(0, "/home/sovit/muse-web-to-api")
from muse_client import MuseClient
c = MuseClient(); c.connect()
page = c.page
page.goto("https://muse.ai/", wait_until="domcontentloaded")
page.wait_for_timeout(3500)
print(page.evaluate("""() => {
  const panel = document.querySelector('[data-testid="hatch-side-chats-panel-shell"]');
  if (!panel) return 'no panel';
  return Array.from(panel.querySelectorAll('[data-testid="hatch-thread-row"]')).map(r => (r.innerText||'').trim().replace(/\\n/g,' | ').slice(0,60));
}"""), flush=True)
