import sys, time, json
sys.path.insert(0, "/home/sovit/muse-web-to-api")
from muse_client import MuseClient

c = MuseClient()
c.connect()
print("connected", flush=True)
before = c.msg_ids()
print("before count", len(before), flush=True)
text = sys.argv[1] if len(sys.argv) > 1 else "OK라고만 답해. 다른 말은 하지 마."
print("sending:", text, flush=True)
c.send(text)
t0 = time.time()
last = ""
stable = 0
while time.time() - t0 < 180:
    time.sleep(1.5)
    new = c.new_assistant_msgs(before)
    cur = new[-1]["text"] if new else ""
    state = {
        "t": round(time.time() - t0, 1),
        "n_new": len(new),
        "len": len(cur),
        "tail": cur[-120:].replace("\n", " "),
        "buttons": c.composer_state(),
    }
    print(json.dumps(state, ensure_ascii=False), flush=True)
    if cur and cur == last:
        stable += 1
        if stable >= 2 and not c.generating():
            break
    else:
        stable = 0
    last = cur
print("FINAL_TEXT_START", flush=True)
print(last, flush=True)
print("FINAL_TEXT_END", flush=True)
