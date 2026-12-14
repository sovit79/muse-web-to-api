import sys, time, json
sys.path.insert(0, "/home/sovit/muse-web-to-api")
from muse_client import MuseClient

c = MuseClient()
c.connect()
print("connected logged_in=%s" % c.logged_in(), flush=True)
items = c.all_assistant()
print("assistant msgs:", len(items), flush=True)
for it in items[-3:]:
    print("  ", it["id"], "|", it["text"][:150].replace("\n", " "), flush=True)
print("composer buttons:", c.composer_state(), flush=True)
print("generating:", c.generating(), flush=True)
c.page.screenshot(path="/home/sovit/muse-web-to-api/shots/09-after-send.png")
