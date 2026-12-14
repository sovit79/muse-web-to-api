import sys, time
sys.path.insert(0, "/home/sovit/muse-web-to-api")
from muse_client import MuseClient
c = MuseClient(); c.connect()
page = c.page
page.click('[data-testid="hatch-chat-switcher-trigger"]')
page.wait_for_timeout(2000)
page.screenshot(path="/home/sovit/muse-web-to-api/shots/14-list.png")
print(page.evaluate("""() => {
  const items = [];
  document.querySelectorAll('[data-testid*="thread"], [data-thread-id], [role=button]').forEach(n=>{});
  const panel = document.querySelector('[data-testid="hatch-side-chats-panel-shell"]') || document.body;
  return Array.from(panel.querySelectorAll('button, a')).map(b => (b.innerText||'').trim().slice(0,50).replace(/\\n/g,' | ')).filter(Boolean).slice(0,40);
}"""), flush=True)
# open "More thread actions" of the first thread item to inspect menu
btns = page.query_selector_all('button[aria-label="More thread actions"]')
print("thread action buttons:", len(btns), flush=True)
if btns:
    btns[0].click()
    page.wait_for_timeout(1200)
    page.screenshot(path="/home/sovit/muse-web-to-api/shots/15-thread-menu.png")
    print(page.evaluate("""() => Array.from(document.querySelectorAll('[role=menu] button, [role=menuitem]')).map(b => (b.innerText||'').trim())"""), flush=True)
