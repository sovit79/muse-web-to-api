<p align="center"><img src="docs/images/banner.png" alt="muse-web-to-api — an OpenAI-compatible API bridge for the Meta Muse (muse.ai) web app" width="100%"/></p>

<h1 align="center">muse-web-to-api — Meta Muse (muse.ai) as an OpenAI-compatible API</h1>

<p align="center">
  <a href="README.md">한국어</a> ·
  <a href="README.en.md">English</a> ·
  <a href="README.ja.md">日本語</a> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="README.es.md">Español</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.13-3776AB" alt="Python 3.13"/>
  <img src="https://img.shields.io/badge/playwright-1.65.2-2EAD33" alt="Playwright 1.65.2"/>
  <img src="https://img.shields.io/badge/OpenAI-compatible-412991" alt="OpenAI-compatible"/>
  <img src="https://img.shields.io/badge/streaming-SSE-0ea5e9" alt="SSE streaming"/>
  <img src="https://img.shields.io/badge/license-MIT-22d3ee" alt="License: MIT"/>
</p>

A local bridge that wraps the **muse.ai (Meta Muse) web app** in an **OpenAI-compatible REST API**. Port **4982**,
bound to `127.0.0.1`. It implements only three endpoints — `/v1/chat/completions`, `/v1/models`, `/health` — and instead
of re-implementing the website's encrypted protocol, it keeps the **real, logged-in Muse web app** open in a dedicated
Chromium and sends every HTTP request through that page's DOM. Point any OpenAI API client — the `openai` Python or
Node SDK, Hermes Agent, OpenClaw, LangChain, LibreChat — at this `base_url` and Muse becomes the LLM backend.

It shares its ports, layout and wire format with the sibling project
[gemini-web-to-api](https://github.com/sovit79/gemini-web-to-api) (port 4981), so both bridges can run side by side and
be selected by model name.

- **OpenAI-compatible** — `/v1/models`, `/v1/chat/completions`, `stream`, `tools` (JSON `tool_calls`), `/health`
- **SSE streaming** — `data: {...}` deltas → `data: [DONE]`, sent chunked
- **Prompt-based tool bridge** — the OpenAI `tools` schema is rendered into the prompt, and the single `json` fence the
  model writes is parsed back into OpenAI `tool_calls`
- **Serial worker** — all page manipulation runs on one worker thread; concurrent requests queue and run one at a time
- **Auto cleanup** — the thread the bridge opened is deleted as soon as the reply is collected, so your Muse chat list
  never shows bridge traffic
- **Session survives restarts** — if Chromium dies it is relaunched on the next request, and the saved profile means no
  re-login

## Architecture

<p align="center"><img src="docs/images/architecture.png" alt="Flow: OpenAI API client → Python Playwright bridge server (port 4982, serial queue) → dedicated Chromium (CDP 9223) running the muse.ai web app; the reply comes back as JSON" width="100%"/></p>

```
OpenAI API client            bridge (this repo)                 dedicated Chromium
─────────────────            ──────────────────                 ──────────────────
POST /v1/chat/completions ─► server.py :4982 (serial queue)
                                  │  drives CDP :9223
                                  └──────────────────────────►  muse.ai web app (logged-in session)
                              ◄──── reads reply text from DOM ◄─┘
JSON / SSE response  ◄───────────┘
```

*Auto-Cleanup* in the diagram means the **temporary thread is deleted** after the reply. The Chromium process itself
stays up, because it holds the login session: while the profile survives, the next request needs no sign-in.

## Why wrap a browser

The Muse web client talks to `wss://hatch.metaaivm.com/v1/noise` (**Noise_XX**), and plain HTTP paths such as
`/api/hatch/token` return `Forbidden` even with valid cookies. Rather than re-implementing the encrypted frames, the
bridge drives the **real logged-in web app** in a dedicated Chromium and reads the answer from the DOM. From the bridge's
point of view, a Muse protocol change shrinks to "did a selector move?"

## Components

| Path | Role |
| --- | --- |
| `server.py` | OpenAI-compatible HTTP server (port 4982). Every page action runs serially on one worker thread |
| `muse_client.py` | Attaches over CDP (9223): types into the composer, collects the reply, cleans the thread |
| `launch.sh` | Launches the dedicated Chromium (`--user-data-dir=profile`, `--remote-debugging-port=9223`) |
| `run.sh` | Ensures Chromium, then `exec venv/bin/python server.py` (systemd `ExecStart`) |
| `drv.py` | Development driver: open a page, screenshot, run one query |
| `cleanup.py` | Deletes leftover bridge threads in bulk |
| `smoke.sh` | Smoke test: model list, plain text, tool_calls |
| `profile/` | Chromium profile holding the muse.ai login session |
| `.cookies.json` | Cookies exported right after login (0600). Never printed to logs or reports |
| `venv/` | Python 3.13 virtualenv (uv) with playwright 1.65.2 |
| `tools/` | The build trail — `s1.py`…`s24.py`, one step at a time through `drv.py` |

## Requirements

- Linux (desktop or server with systemd `--user` recommended), Python 3.13
- The Chromium that Playwright installs (`playwright install chromium`)
- A profile where a **human has signed in to muse.ai once** — the bridge never walks through the login screen for you

## Install

```bash
git clone https://github.com/sovit79/muse-web-to-api.git
cd muse-web-to-api

# virtualenv + playwright
python3 -m venv venv
./venv/bin/pip install --upgrade pip playwright
./venv/bin/playwright install chromium

# start the dedicated Chromium (CDP 9223), then the server
bash launch.sh
./venv/bin/python server.py
```

The first time, sign in to `https://muse.ai/` while that Chromium is open (see *Re-login* below). The session is stored
in `profile/`, so afterwards requests alone are enough.

## Run as a service (systemd --user)

```ini
# ~/.config/systemd/user/muse-web-to-api.service
[Unit]
Description=Muse Web to API (local OpenAI-compatible bridge, port 4982)
After=network-online.target

[Service]
Type=simple
WorkingDirectory=/home/sovit/muse-web-to-api
Environment=HOME=/home/sovit
Environment=PYTHONUNBUFFERED=1
ExecStart=/home/sovit/muse-web-to-api/run.sh
Restart=always
RestartSec=5
KillMode=process

[Install]
WantedBy=default.target
```

```bash
systemctl --user daemon-reload
systemctl --user enable --now muse-web-to-api.service
systemctl --user status muse-web-to-api.service
systemctl --user restart muse-web-to-api.service
journalctl --user -u muse-web-to-api.service -n 50 --no-pager
```

- Once enabled it starts on boot (`Restart=always`).
- If Chromium dies, the next request relaunches it through `launch.sh`; the saved profile means no re-login.
- `KillMode=process` keeps Chromium alive across service restarts.

## API

### GET /v1/models

```json
{"object":"list","data":[{"id":"muse","object":"model","owned_by":"meta-muse"},{"id":"muse-agent","object":"model","owned_by":"meta-muse"}]}
```

Change the list with `MUSE_MODELS` (default `muse,muse-agent`). The model name is not used for routing — it is echoed
back in the response's `model` field, because the Muse web app is a single account and a single session.

### POST /v1/chat/completions

```bash
curl -s http://127.0.0.1:4982/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"muse","messages":[{"role":"user","content":"Reply with just OK"}]}'
```

```json
{
  "id": "chatcmpl-…", "object": "chat.completion", "model": "muse",
  "choices": [{"index": 0, "message": {"role": "assistant", "content": "OK"}, "finish_reason": "stop"}],
  "usage": {"prompt_tokens": 42, "completion_tokens": 1, "total_tokens": 43}
}
```

- `stream: true` returns SSE (`data: {...}` / `data: [DONE]`) with `Transfer-Encoding: chunked`: a `role` chunk, then
  `content` deltas, then `finish_reason` and `[DONE]`.
- `usage` is an **estimate of characters/4** — Muse does not report token usage.
- With `MUSE_BRIDGE_KEY` set, a request without `Authorization: Bearer <KEY>` gets `401`.

### tools (function calling)

Supplying `tools` switches the bridge into its **prompt-based tool mode**. When the model writes one of

```json
{"tool_calls":[{"name":"...","arguments":{...}}]}
```

or `{"content":"..."}` inside a `json` fence, the parser turns it into OpenAI `tool_calls`.

- `tool_choice: "required"` — if the first reply carries no tool call, the bridge asks once more
- `tool_choice: {"type":"function","function":{"name":"…"}}` — forces that function name
- `tool_choice: "none"` — drops the tool schema from the prompt and answers as plain text
- `response_format: {"type":"json_object"}` — when there is no tool call, `content` comes back as a JSON object
- **Your client executes the tools.** The bridge only returns the intent (`tool_calls`); send the result back as a
  `role: "tool"` message to continue the turn.

```python
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:4982/v1", api_key="not-needed")

tools = [{"type": "function", "function": {
    "name": "get_weather",
    "description": "Get current weather for a city",
    "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]},
}}]

r = client.chat.completions.create(
    model="muse",
    messages=[{"role": "user", "content": "Weather in Seoul?"}],
    tools=tools,
)
print(r.choices[0].message.tool_calls[0].function.name,   # get_weather
      r.choices[0].message.tool_calls[0].function.arguments)  # {"city":"Seoul"}
```

### GET /health

```json
{"ok":true,"busy":false,"queue":0,"service":"muse-web-to-api"}
```

`busy` says whether the worker is mid-request, `queue` how many requests are waiting — enough for uptime checks and
simple monitoring.

## Request flow

1. Navigate to `https://muse.ai/thread/new` to get an empty side chat (no prior context; verified with a `NONE` reply)
2. Type the prompt into the composer (`textarea[aria-label="Message"]`) and press Enter
3. Poll the text of the new `[data-message-id^="assistant-msg-"]` node; declare it complete once the text has not moved
   for 1.8 s and the generating indicator is gone
4. **Delete that thread** (only the row the app marks `aria-current="page"`; the main chat and WhatsApp are untouched)
   so bridge prompts never appear in the user's chat list
5. Return the answer in OpenAI shape — JSON or SSE

Budget: 1.5–2 s page navigation plus 2–30 s of generation. Concurrent requests wait in the queue and run in order.

## Environment variables

| Variable | Default | Meaning |
| --- | --- | --- |
| `MUSE_PORT` | 4982 | listen port |
| `MUSE_HOST` | 127.0.0.1 | bind address |
| `MUSE_BRIDGE_KEY` | (unset) | when set, requires `Authorization: Bearer KEY` |
| `MUSE_TIMEOUT` | 240 | total reply timeout (s) |
| `MUSE_FIRST_TIMEOUT` | 180 | time allowed for the first reply node (s) |
| `MUSE_QUIET` | 1.8 | consider the reply finished after this much silence |
| `MUSE_KEEP_THREADS` | 0 | 1 keeps threads instead of deleting them |
| `MUSE_MODELS` | muse,muse-agent | list served by `/v1/models` |

Variables for relocating the checkout are in *Run it on another machine* below.

## Measured (2026-12-14)

- `GET /v1/models`: 200
- Text: `"OK라고만 답해"` → `"OK"` (~8 s including page navigation)
- tool_calls: `"서울 날씨 알려줘"` + `get_weather` → `tool_calls` `get_weather {"city":"서울"}` (~8 s); a follow-up turn
  carrying the tool result → `"서울은 현재 맑고, 기온은 2°C입니다."`
- Stream: role → 6 content deltas → stop → `[DONE]` (10 s for a long answer)
- Two concurrent requests: serialized, both answered correctly (15.6 s)

## Caveats and limits

- **It is an agent app.** Muse has tools, a VM and connected accounts, so long or imperative prompts can make it try to
  act on its own. The bridge prepends a "no tools, no browser, no accounts — answer in text only" rule, but for anything
  important check the approval notifications on the Muse side.
- **It is slow.** 1.5–2 s navigation plus 2–30 s generation, slower than the Gemini bridge, and concurrency is 1.
- **Session expiry returns 502.** When the `textarea` is missing the bridge answers `502 upstream_error`; see *Re-login*.
- **Not headless-only.** Signing in needs a real window. After login it can keep running with `--headless=new`.
- **Muse creates threads you cannot delete.** Each new thread also gets a "Generate a chat session title" thread that the
  app will not let you remove. (Unless `MUSE_KEEP_THREADS` is set, the question thread itself is deleted right after the reply.)
- **Token counts are estimates.** `usage` is characters/4.
- **Terms and quota are yours to check.** Review the Muse account's terms and usage limits, and keep the call rate sane so
  automation does not get the account suspended. The bridge sends nothing externally (only localhost traffic), but the
  prompt does end up in the Muse web app.

## Security and privacy

- The server binds to `127.0.0.1` by default. If you expose it, set `MUSE_BRIDGE_KEY` — **always**.
- The login session (`profile/`, `.cookies.json`) is in `.gitignore` and never reaches the repository; `.cookies.json` is `0600`.
- Cookie values are never printed, and prompts/responses are not written to disk.
- On a remote machine, prefer an SSH tunnel: `ssh -L 4982:127.0.0.1:4982 …`.

## Run it on another machine

The scripts default to the development machine (`/home/sovit/muse-web-to-api`). Put the checkout elsewhere and override
these:

| Variable | Used by | Default |
| --- | --- | --- |
| `MUSE_DIR` | `launch.sh`, `run.sh` | the scripts' own directory |
| `MUSE_CHROME` | `launch.sh` | `$HOME/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome` |
| `MUSE_PYTHON` | `run.sh` | `<repo>/venv/bin/python` |
| `MUSE_SHOTS` | `drv.py` | `<repo>/shots` |
| `MUSE_CDP` | `muse_client.py` | `http://127.0.0.1:9223` |

`tools/s1.py`…`s24.py` are the build trail, run one step at a time through `drv.py`. Their `sys.path` is pinned to the
development path — change that one line to reuse them elsewhere.

## Re-login (when the session expires)

1. `bash launch.sh` (Chromium on 9223)
2. With `venv/bin/python - <<'PY'`, open `https://muse.ai/`, type the Muse account email into
   `input[placeholder="Mobile number or email"]`, press `button[type=submit]`
3. Enter the 6-digit code from that mailbox (it submits automatically).
   With Gmail: `gog --readonly gmail search --account MUSE_EMAIL "muse OR meta newer_than:1h" --max 5`
4. On the account picker, choose the account you want to drive
5. Save `ctx.cookies()` to `<repo>/.cookies.json` (0600)

## Sibling project

| Repository | Target | Port |
| --- | --- | --- |
| [gemini-web-to-api](https://github.com/sovit79/gemini-web-to-api) | Google Gemini web app | 4981 |
| **muse-web-to-api** (this repo) | Meta Muse (muse.ai) web app | 4982 |

## License

MIT — see [LICENSE](LICENSE).
