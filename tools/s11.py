import sys, time
sys.path.insert(0, "/home/sovit/muse-web-to-api")
from muse_client import MuseClient
c = MuseClient(); c.connect()
page = c.page
print("thread url now:", page.url, flush=True)
page.screenshot(path="/home/sovit/muse-web-to-api/shots/12-thread.png")
# try direct navigation to a fresh thread
page.goto("https://muse.ai/thread/new", wait_until="domcontentloaded")
page.wait_for_timeout(2500)
print("direct goto url:", page.url, flush=True)
print("composer:", page.query_selector('textarea[aria-label="Message"]') is not None, flush=True)
print("msg count:", len(c.msg_ids()), flush=True)
page.screenshot(path="/home/sovit/muse-web-to-api/shots/13-direct-new.png")
