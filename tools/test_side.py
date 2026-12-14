import sys, time, json
sys.path.insert(0, "/home/sovit/muse-web-to-api")
from muse_client import MuseClient

c = MuseClient(); c.connect()
page = c.page
print("start url:", page.url, flush=True)
page.keyboard.press("Escape"); page.wait_for_timeout(500)
# open chats panel then click "New side chat"
try:
    page.click('[data-testid="hatch-chat-switcher-trigger"]')
    page.wait_for_timeout(1500)
except Exception as e:
    print("switcher err", e, flush=True)
print("compose btn:", page.query_selector('[data-testid="hatch-chat-compose"]') is not None, flush=True)
page.click('[data-testid="hatch-chat-compose"]')
page.wait_for_timeout(3000)
page.screenshot(path="/home/sovit/muse-web-to-api/shots/10-sidechat.png")
print("after new side chat url:", page.url, flush=True)
print("msg count:", len(c.msg_ids()), flush=True)
print("body head:", page.inner_text("body")[:300].replace("\n", " | "), flush=True)

before = c.msg_ids()
print("BEFORE", len(before), flush=True)
c.send("OK라고만 답해. 다른 말은 하지 마.")
t0 = time.time()
last = ""; stable = 0
while time.time() - t0 < 150:
    time.sleep(1.2)
    new = c.new_assistant_msgs(before)
    cur = c.assistant_text(new[-1]["id"]) if new else ""
    print(json.dumps({"t": round(time.time()-t0,1), "n": len(new), "len": len(cur),
                      "gen": c.generating(), "tail": cur[-80:].replace("\n"," ")}, ensure_ascii=False), flush=True)
    if cur and cur == last:
        stable += 1
        if stable >= 2 and not c.generating():
            break
    else:
        stable = 0
    last = cur
print("FINAL:", repr(last), flush=True)
page.screenshot(path="/home/sovit/muse-web-to-api/shots/11-sidechat-reply.png")
