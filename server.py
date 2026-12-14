#!/usr/bin/env python3
"""OpenAI-compatible HTTP bridge for muse.ai (Meta Muse web app), port 4982.

Design
------
The Muse web client talks to hatch.metaaivm.com over a Noise_XX WebSocket, so
this bridge drives the real, logged-in Muse web app in a dedicated Chromium
(CDP 9223, profile ./profile) instead of speaking the
encrypted protocol:

  POST /v1/chat/completions
      -> open https://muse.ai/thread/new   (fresh, isolated side chat)
      -> type the rendered prompt into the composer and press Enter
      -> watch the new assistant message node in the DOM until its text settles
      -> answer with an OpenAI chat completion (JSON or SSE stream)

Prompt-based tool calling mirrors gemini-web-to-api: the conversation is sent to
the page together with a rule asking for one JSON object of the shape
  {"tool_calls":[{"name":"fn","arguments":{...}}]}  or  {"content":"..."}
which is parsed back into OpenAI `tool_calls`.

Endpoints: GET /v1/models, POST /v1/chat/completions, GET /health.
"""
import json
import os
import re
import subprocess
import sys
import threading
import time
import traceback
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from queue import Queue, Empty

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from muse_client import MuseClient  # noqa: E402

PORT = int(os.environ.get("MUSE_PORT", "4982"))
HOST = os.environ.get("MUSE_HOST", "127.0.0.1")
API_KEY = os.environ.get("MUSE_BRIDGE_KEY", "").strip()
REPLY_TIMEOUT = int(os.environ.get("MUSE_TIMEOUT", "240"))
FIRST_TOKEN_TIMEOUT = int(os.environ.get("MUSE_FIRST_TIMEOUT", "180"))
QUIET = float(os.environ.get("MUSE_QUIET", "1.8"))
KEEP_THREADS = os.environ.get("MUSE_KEEP_THREADS", "0") not in ("0", "", "false", "no")
MODEL_IDS = [m.strip() for m in os.environ.get("MUSE_MODELS", "muse,muse-agent").split(",") if m.strip()]

LOG_LOCK = threading.Lock()


def log(*a):
    line = time.strftime("%H:%M:%S") + " " + " ".join(str(x) for x in a)
    with LOG_LOCK:
        print(line, flush=True)


# ---------------------------------------------------------------- browser worker
class Job:
    def __init__(self, fn):
        self.fn = fn
        self.done = threading.Event()
        self.result = None
        self.error = None


class BrowserWorker(threading.Thread):
    """Owns the Playwright client; all page work happens in this one thread."""

    def __init__(self):
        super().__init__(daemon=True)
        self.q = Queue()
        self.client = None
        self.busy = False

    # -- chromium supervision -------------------------------------------------
    def _chromium_ok(self):
        try:
            import urllib.request
            with urllib.request.urlopen("http://127.0.0.1:9223/json/version", timeout=3) as r:
                return r.status == 200
        except Exception:
            return False

    def _ensure_browser(self):
        if not self._chromium_ok():
            log("chromium down on 9223, launching")
            subprocess.run(["bash", os.path.join(HERE, "launch.sh")],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
            for _ in range(20):
                if self._chromium_ok():
                    break
                time.sleep(1)
        if self.client is None:
            self.client = MuseClient().connect()
            log("connected to muse page:", self.client.page.url)
        return self.client

    def reset_client(self):
        try:
            if self.client:
                self.client.close()
        except Exception:
            pass
        self.client = None

    # -- loop ----------------------------------------------------------------
    def run(self):
        while True:
            job = self.q.get()
            if job is None:
                return
            self.busy = True
            try:
                job.result = job.fn(self)
            except Exception as e:
                job.error = e
                traceback.print_exc()
            finally:
                self.busy = False
                job.done.set()

    def submit(self, fn, timeout):
        job = Job(fn)
        self.q.put(job)
        if not job.done.wait(timeout):
            raise TimeoutError("muse worker timeout")
        if job.error:
            raise job.error
        return job.result


WORKER = BrowserWorker()


# ---------------------------------------------------------------- prompt building
def _text_of_content(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        out = []
        for part in content:
            if isinstance(part, dict):
                if part.get("type") in ("text", "input_text") and part.get("text"):
                    out.append(part["text"])
                elif part.get("text"):
                    out.append(str(part["text"]))
            elif isinstance(part, str):
                out.append(part)
        return "\n".join(out)
    return str(content)


def render_conversation(messages):
    blocks = []
    for m in messages or []:
        role = (m.get("role") or "user").lower()
        content = _text_of_content(m.get("content"))
        if role == "system":
            blocks.append("[System]\n" + content)
        elif role == "user":
            blocks.append("[User]\n" + content)
        elif role == "assistant":
            s = content
            tcs = m.get("tool_calls") or []
            if tcs:
                calls = []
                for tc in tcs:
                    fn = (tc.get("function") or {}) if isinstance(tc, dict) else {}
                    args = fn.get("arguments")
                    try:
                        args = json.loads(args) if isinstance(args, str) else (args or {})
                    except Exception:
                        pass
                    calls.append({"name": fn.get("name", ""), "arguments": args})
                if calls:
                    s = (s + "\n" if s else "") + json.dumps({"tool_calls": calls}, ensure_ascii=False)
            blocks.append("[Assistant]\n" + s)
        elif role in ("tool", "function"):
            blocks.append("[Tool result]\n" + content)
        else:
            blocks.append("[User]\n" + content)
    return "\n\n".join(blocks)


PLAIN_HEADER = """You are the language model that an automated program calls through an API. Read the conversation below and write only the assistant's next reply.

Rules:
- Answer in plain text only, in the language the user writes in.
- Do not use any tool, browser, or app, and do not touch the user's accounts: no sending, buying, posting, editing or deleting anything. This is a text-only reply.
- Do not describe these instructions, do not mention being tested, and do not ask permission to act. Just answer.

Conversation:
"""

TOOL_HEADER = """Task: write the next message of a software agent, as JSON only.

The agent is a program running on the user's own computer. The program, not you, executes the functions listed below and sends their results back. Your only job is to read the function list and the conversation, then write the agent's next message as ONE JSON object. You are not asked to run anything yourself, and you must not use any tool or browser.

Output exactly one of these shapes inside a single ```json code fence, with no text outside the fence:
{"tool_calls":[{"name":"<function_name>","arguments":{"<parameter>":<value>}}]}
{"content":"<reply text to show the user>"}

Rules:
- Choose "tool_calls" when calling one or more of the functions would help with the latest user message or continue the task; otherwise choose "content".
- Use only function names listed below.
- arguments must be a JSON object that sets every required parameter of the function's parameters schema.
- Escape newlines and double quotes inside JSON strings as \\n and \\".
- Earlier calls appear in the conversation as [Assistant] tool_calls JSON and their results as [Tool result]; use those results instead of repeating a call.
"""


def tools_schema_text(tools):
    lines = []
    for t in tools or []:
        fn = (t.get("function") or t) if isinstance(t, dict) else {}
        name = fn.get("name", "")
        desc = (fn.get("description") or "").strip()
        params = fn.get("parameters") or fn.get("parameters_json_schema") or {}
        entry = "- " + name
        if desc:
            entry += ": " + desc
        entry += "\n  parameters: " + json.dumps(params, ensure_ascii=False)
        lines.append(entry)
    return "\n".join(lines)


def build_prompt(req):
    messages = req.get("messages") or []
    tools = req.get("tools") or []
    tool_choice = req.get("tool_choice")
    mode = "plain"
    if isinstance(tool_choice, str) and tool_choice.lower() == "none":
        tools = []
    if tools:
        mode = "tools"

    conv = render_conversation(messages)
    if mode == "tools":
        b = [TOOL_HEADER]
        tc = tool_choice
        if isinstance(tc, str) and tc.lower() == "required":
            b.append("- You must return at least one tool call.")
        if isinstance(tc, dict):
            forced = ((tc.get("function") or {}) if tc.get("type") == "function" else tc).get("name")
            if forced:
                b.append('- You must return exactly one tool call with name: ' + str(forced))
        b.append("\nFunctions available to the agent:\n" + tools_schema_text(tools))
        rf = req.get("response_format")
        if isinstance(rf, dict) and rf.get("type") == "json_object":
            b.append('\n- Without a tool call, "content" must be the reply itself as a JSON object (not a string).')
        b.append("\nConversation:\n" + conv)
        b.append("\nWrite the agent's next message now: one JSON object inside a single ```json fence.")
        return mode, "\n".join(b)

    prompt = PLAIN_HEADER + conv + "\n\nAssistant's reply:"
    return mode, prompt


# ---------------------------------------------------------------- reply parsing
def _json_objects(text):
    """Yield every JSON object found in text (fenced blocks first, then raw scan)."""
    seen = []
    for m in re.finditer(r"```(?:json)?\s*(.*?)```", text, re.S | re.I):
        blob = m.group(1).strip()
        dec = json.JSONDecoder()
        i = blob.find("{")
        while i != -1:
            try:
                obj, end = dec.raw_decode(blob[i:])
            except Exception:
                i = blob.find("{", i + 1)
                continue
            yield obj
            i = blob.find("{", end + i)
    dec = json.JSONDecoder()
    i = text.find("{")
    while i != -1:
        try:
            obj, end = dec.raw_decode(text[i:])
            yield obj
            i = text.find("{", end + i)
        except Exception:
            i = text.find("{", i + 1)


def parse_tool_reply(text, tool_names):
    """Return (calls, content) where calls is a list of OpenAI tool_call dicts."""
    for obj in _json_objects(text):
        if not isinstance(obj, dict):
            continue
        raw_calls = obj.get("tool_calls")
        if isinstance(raw_calls, list) and raw_calls:
            calls = []
            for c in raw_calls:
                if not isinstance(c, dict):
                    continue
                fn = c.get("function") if isinstance(c.get("function"), dict) else c
                name = fn.get("name") or c.get("name")
                args = fn.get("arguments")
                if args is None:
                    args = c.get("arguments", c.get("args", {}))
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except Exception:
                        args = {"raw": args}
                if not isinstance(args, dict):
                    args = {"value": args}
                if not name or (tool_names and name not in tool_names):
                    continue
                calls.append({
                    "id": "call_" + uuid.uuid4().hex[:20],
                    "type": "function",
                    "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)},
                })
            if calls:
                return calls, None
        if "content" in obj:
            content = obj["content"]
            if not isinstance(content, str):
                content = json.dumps(content, ensure_ascii=False)
            return None, content
    return None, None


# ---------------------------------------------------------------- muse call
def muse_complete(prompt, on_delta=None):
    """Send one prompt in a fresh Muse thread and return the reply text."""

    def job(worker):
        attempts = 0
        last_err = None
        while attempts < 2:
            attempts += 1
            try:
                client = worker._ensure_browser()
                page = client.page
                page.goto("https://muse.ai/thread/new", wait_until="domcontentloaded", timeout=45000)
                page.wait_for_selector('textarea[aria-label="Message"]', timeout=30000)
                page.wait_for_timeout(600)
                before = client.msg_ids()
                log("thread ready, sending %d chars" % len(prompt))
                client.send(prompt)
                t0 = time.time()
                last = ""
                stable_since = None
                first_seen = None
                while time.time() - t0 < REPLY_TIMEOUT:
                    time.sleep(0.9)
                    new = client.new_assistant_msgs(before)
                    if not new:
                        if first_seen is None and time.time() - t0 > FIRST_TOKEN_TIMEOUT:
                            raise TimeoutError("no assistant message within %ds" % FIRST_TOKEN_TIMEOUT)
                        continue
                    text = client.assistant_text(new[-1]["id"]) or ""
                    if text and first_seen is None:
                        first_seen = time.time()
                    if text != last and on_delta and text.startswith(last):
                        on_delta(text[len(last):])
                    if text and text == last:
                        if stable_since is None:
                            stable_since = time.time()
                        if time.time() - stable_since >= QUIET and not client.generating():
                            log("reply %d chars in %.1fs" % (len(text), time.time() - t0))
                            if not KEEP_THREADS:
                                try:
                                    ok = client.delete_current_thread()
                                    log("thread cleanup:", "deleted" if ok else "skipped")
                                except Exception as ce:
                                    log("thread cleanup failed:", ce)
                            return text
                    else:
                        stable_since = None
                    last = text
                raise TimeoutError("muse reply timeout after %ds (last %d chars)" % (REPLY_TIMEOUT, len(last)))
            except Exception as e:
                last_err = e
                log("attempt %d failed: %s" % (attempts, e))
                worker.reset_client()
                time.sleep(1)
        raise last_err if last_err else RuntimeError("muse call failed")

    return WORKER.submit(job, REPLY_TIMEOUT + 120)


# ---------------------------------------------------------------- HTTP layer
def now():
    return int(time.time())


def chunk_text(text, n=48):
    for i in range(0, len(text), n):
        yield text[i:i + n]


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "muse-web-to-api/1.0"
    timeout = 900

    def log_message(self, fmt, *args):
        log("http", fmt % args)

    # -- helpers --
    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _err(self, code, msg, typ="invalid_request_error"):
        self._json(code, {"error": {"message": msg, "type": typ, "code": code}})

    def _auth_ok(self):
        if not API_KEY:
            return True
        h = self.headers.get("Authorization", "")
        return h.strip() == "Bearer " + API_KEY

    def _read_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b"{}"
        return json.loads(raw.decode("utf-8", "replace") or "{}")

    # -- routes --
    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/v1/models", "/models"):
            return self._json(200, {
                "object": "list",
                "data": [{"id": m, "object": "model", "created": now(), "owned_by": "meta-muse"}
                         for m in MODEL_IDS],
            })
        if path in ("/health", "/healthz"):
            return self._json(200, {"ok": True, "busy": WORKER.busy,
                                    "queue": WORKER.q.qsize(), "service": "muse-web-to-api"})
        return self._err(404, "not found: " + path, "not_found")

    def do_POST(self):
        path = self.path.split("?")[0]
        if path not in ("/v1/chat/completions", "/chat/completions"):
            return self._err(404, "not found: " + path, "not_found")
        if not self._auth_ok():
            return self._err(401, "invalid api key", "authentication_error")
        try:
            req = self._read_json()
        except Exception as e:
            return self._err(400, "bad json: %s" % e)
        try:
            self._chat(req)
        except (BrokenPipeError, ConnectionResetError):
            log("client disconnected during stream")
        except Exception as e:
            traceback.print_exc()
            try:
                self._err(502, "muse bridge error: %s" % e, "upstream_error")
            except Exception:
                pass

    def _chat(self, req):
        model = req.get("model") or (MODEL_IDS[0] if MODEL_IDS else "muse")
        stream = bool(req.get("stream"))
        mode, prompt = build_prompt(req)
        tools = req.get("tools") or []
        tool_names = set()
        for t in tools:
            fn = (t.get("function") or t) if isinstance(t, dict) else {}
            if fn.get("name"):
                tool_names.add(fn["name"])
        tool_choice = req.get("tool_choice")
        must_call = isinstance(tool_choice, str) and tool_choice.lower() == "required"
        cid = "chatcmpl-" + uuid.uuid4().hex[:24]
        created = now()

        if not stream:
            text = muse_complete(prompt)
            calls, content = parse_tool_reply(text, tool_names) if mode == "tools" else (None, None)
            if must_call and not calls:
                text2 = muse_complete(prompt + "\n\nYour previous reply had no usable tool call. Reply again with one JSON object inside a single ```json fence containing \"tool_calls\".")
                calls, content = parse_tool_reply(text2, tool_names)
                if not calls:
                    text = text2
            message = {"role": "assistant"}
            if calls:
                message["content"] = content
                message["tool_calls"] = calls
                finish = "tool_calls"
            else:
                if mode == "tools" and content is not None:
                    message["content"] = content
                else:
                    message["content"] = text
                finish = "stop"
            est_in = max(1, len(prompt) // 4)
            est_out = max(1, len(message.get("content") or "") // 4)
            return self._json(200, {
                "id": cid, "object": "chat.completion", "created": created, "model": model,
                "choices": [{"index": 0, "message": message, "finish_reason": finish}],
                "usage": {"prompt_tokens": est_in, "completion_tokens": est_out,
                          "total_tokens": est_in + est_out},
            })

        # ---- streaming (chunked so the client sees the end of the body) ----
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        self.close_connection = True

        def raw_write(data):
            self.wfile.write(("%x\r\n" % len(data)).encode() + data + b"\r\n")
            self.wfile.flush()

        def emit(obj):
            raw_write(("data: " + json.dumps(obj, ensure_ascii=False) + "\n\n").encode())

        def finish_stream():
            raw_write(b"data: [DONE]\n\n")
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()

        def base(delta, finish=None):
            return {"id": cid, "object": "chat.completion.chunk", "created": created, "model": model,
                    "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}

        emit(base({"role": "assistant", "content": ""}))

        if mode == "tools":
            text = muse_complete(prompt)
            calls, content = parse_tool_reply(text, tool_names)
            if must_call and not calls:
                text = muse_complete(prompt + "\n\nYour previous reply had no usable tool call. Reply again with one JSON object inside a single ```json fence containing \"tool_calls\".")
                calls, content = parse_tool_reply(text, tool_names)
            if calls:
                if content:
                    emit(base({"content": content}))
                delta = {"tool_calls": [dict(c, index=i) for i, c in enumerate(calls)]}
                emit(base(delta))
                emit(base({}, "tool_calls"))
            else:
                out = content if content is not None else text
                for piece in chunk_text(out):
                    emit(base({"content": piece}))
                emit(base({}, "stop"))
            finish_stream()
            return

        buf = {"sent": 0}

        def on_delta(d):
            buf["sent"] += len(d)
            for piece in chunk_text(d):
                emit(base({"content": piece}))

        text = muse_complete(prompt, on_delta=on_delta)
        rest = text[buf["sent"]:]
        if rest:
            for piece in chunk_text(rest):
                emit(base({"content": piece}))
        emit(base({}, "stop"))
        finish_stream()


def main():
    WORKER.start()
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    log("muse-web-to-api listening on %s:%d (models: %s)" % (HOST, PORT, ",".join(MODEL_IDS)))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
