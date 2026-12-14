import sys, time
sys.path.insert(0, "/home/sovit/muse-web-to-api")
from muse_client import MuseClient
c = MuseClient(); c.connect()
page = c.page
page.goto("https://muse.ai/", wait_until="domcontentloaded")
page.wait_for_timeout(3000)
page.screenshot(path="/home/sovit/muse-web-to-api/shots/17-main.png")
try:
    page.click('[data-testid="hatch-chat-switcher-trigger"]', timeout=8000)
    page.wait_for_timeout(2000)
except Exception as e:
    print("switcher:", e, flush=True)
page.screenshot(path="/home/sovit/muse-web-to-api/shots/18-panel.png")
print(page.evaluate("""() => {
  const panel = document.querySelector('[data-testid="hatch-side-chats-panel-shell"]');
  if (!panel) return 'no panel';
  return Array.from(panel.querySelectorAll('[role=button], button, a, [data-testid]')).map(b => (b.getAttribute('data-testid')||'')+' :: '+(b.innerText||'').trim().slice(0,40).replace(/\\n/g,' | ')).filter(s=>s.split('::')[1].trim()).slice(0,30);
}"""), flush=True)
btns = page.query_selector_all('button[aria-label="More thread actions"]')
print("thread-action buttons:", len(btns), flush=True)
if btns:
    btns[0].click()
    page.wait_for_timeout(1500)
    page.screenshot(path="/home/sovit/muse-web-to-api/shots/19-menu.png")
    print(page.evaluate("""() => Array.from(document.querySelectorAll('[role=menu] *')).map(e=>(e.innerText||'').trim()).filter(Boolean).slice(0,20)"""), flush=True)
