import sys
sys.path.insert(0, "/home/sovit/muse-web-to-api")
from muse_client import MuseClient
c = MuseClient(); c.connect()
page = c.page
print("url:", page.url, flush=True)
btn = page.query_selector('[data-testid="hatch-side-chats-options"]')
print("options btn:", btn is not None, flush=True)
if btn:
    btn.click()
    page.wait_for_timeout(1200)
    page.screenshot(path="/home/sovit/muse-web-to-api/shots/26-sidechat-options.png")
    print(page.evaluate("""() => Array.from(document.querySelectorAll('[role=menu], [role=menuitem], [data-radix-menu-content]')).map(e=>(e.innerText||'').trim()).filter(Boolean).slice(0,10)"""), flush=True)
