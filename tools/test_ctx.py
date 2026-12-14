import sys, time
sys.path.insert(0, "/home/sovit/muse-web-to-api")
from muse_client import MuseClient
c = MuseClient(); c.connect()
page = c.page
page.goto("https://muse.ai/thread/new", wait_until="domcontentloaded")
page.wait_for_timeout(2500)
before = c.msg_ids()
c.send("이 메시지 이전에 우리가 무슨 대화를 했는지 알고 있나? 이전 대화 맥락이 없으면 NONE 이라고만 답해. 다른 말은 하지 마.")
t0 = time.time(); last=""; stable=0
while time.time()-t0 < 120:
    time.sleep(1.2)
    new = c.new_assistant_msgs(before)
    cur = c.assistant_text(new[-1]["id"]) if new else ""
    if cur and cur == last:
        stable += 1
        if stable >= 2 and not c.generating():
            break
    else:
        stable = 0
    last = cur
print("REPLY:", repr(last), flush=True)
