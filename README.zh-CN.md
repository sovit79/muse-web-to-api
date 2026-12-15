<p align="center"><img src="docs/images/banner.png" alt="muse-web-to-api — 把 Meta Muse(muse.ai)网页应用包装成 OpenAI 兼容 API 的本地桥接服务" width="100%"/></p>

<h1 align="center">muse-web-to-api — 把 Meta Muse(muse.ai)变成 OpenAI 兼容 API</h1>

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

这是一个把 **muse.ai(Meta Muse)** 网页应用封装成 **OpenAI 兼容 REST API** 的本地桥接服务。端口 **4982**，
绑定在 `127.0.0.1`，只有 `/v1/chat/completions`、`/v1/models`、`/health` 三个端点。它不重新实现网站的加密协议，
而是把**已登录的真实 Muse 网页应用**放在专用 Chromium 里常驻，每次 HTTP 请求都通过页面 DOM 发送问题并读取回答。
只要把 `openai` 的 Python/Node SDK、Hermes Agent、OpenClaw、LangChain、LibreChat 等 **OpenAI API 客户端的
`base_url` 换掉**，Muse 就成了你的 LLM 后端。

本仓库与姊妹项目 [gemini-web-to-api](https://github.com/sovit79/gemini-web-to-api)(端口 4981)**结构相同、规格相同**，
可以同时运行两个桥接，用模型名切换。

- **OpenAI 兼容** — `/v1/models`、`/v1/chat/completions`、`stream`、`tools`(JSON `tool_calls`)、`/health`
- **SSE 流式输出** — `data: {...}` 增量 → `data: [DONE]`(chunked)
- **提示词驱动的工具桥** — 把 OpenAI 的 `tools` schema 渲染进提示词，再把模型写出的一个 `json` 代码块解析回 OpenAI `tool_calls`
- **串行工作线程** — 所有页面操作在同一个工作线程里依次执行，并发请求排队处理
- **自动清理** — 取到回答后立即删除桥接创建的会话，用户聊天列表里不会留下痕迹
- **会话保持** — Chromium 崩了下一个请求会自动重启；配置文件保留，无需重新登录

## 架构

<p align="center"><img src="docs/images/architecture.png" alt="结构：OpenAI API 客户端 → Python Playwright 桥接服务器(4982，串行队列) → 专用 Chromium(CDP 9223)中的 muse.ai 网页应用，回答以 JSON 返回" width="100%"/></p>

```
OpenAI API 客户端             桥接服务(本仓库)                专用 Chromium
─────────────────            ──────────────────              ──────────────
POST /v1/chat/completions ──► server.py :4982(串行队列)
                                   │ 通过 CDP :9223 控制
                                   └──────────────────────────► muse.ai 网页应用(已登录)
                               ◄──── 从 DOM 读取回答文本 ◄──────┘
JSON / SSE 响应  ◄────────────────┘
```

图中的 *Auto-Cleanup* 指的是**删除应答结束后的临时会话**；为了保持登录状态，**Chromium 进程本身会一直驻留**
(配置文件还在，下一个请求无需重新登录)。

## 为什么要包一层浏览器

Muse 网页客户端通过 `wss://hatch.metaaivm.com/v1/noise`(**Noise_XX**)通信，而 `/api/hatch/token` 这类 HTTP 路径
即使带着 cookie 也会返回 `Forbidden`。与其重新实现加密帧，不如让**已登录的真实网页应用**在专用 Chromium 里运行，
从 DOM 读取回答。这样 Muse 侧的协议变化，最多只是“选择器有没有变”的问题。

## 组成

| 路径 | 作用 |
| --- | --- |
| `server.py` | OpenAI 兼容 HTTP 服务器(端口 4982)。所有页面操作在单一工作线程中串行执行 |
| `muse_client.py` | 通过 CDP(9223)连接：输入框填写、回答收集、会话清理 |
| `launch.sh` | 启动专用 Chromium(`--user-data-dir=profile`、`--remote-debugging-port=9223`) |
| `run.sh` | 确认 Chromium 后执行 `venv/bin/python server.py`(systemd `ExecStart`) |
| `drv.py` | 开发用驱动：打开页面、截图、单次提问 |
| `cleanup.py` | 批量清理残留的桥接会话 |
| `smoke.sh` | 模型列表、文本、tool_calls 三项自检 |
| `profile/` | 保存 muse.ai 登录会话的 Chromium 配置文件 |
| `.cookies.json` | 登录后导出的 cookie(0600)，其值不会出现在日志或报告里 |
| `venv/` | 用 uv 创建的 3.13 虚拟环境(playwright 1.65.2) |
| `tools/` | 搭建过程记录——用 `drv.py` 一步步执行的 `s1.py`~`s24.py` |

## 环境要求

- Linux(建议使用带 systemd `--user` 的桌面或服务器)、Python 3.13
- Playwright 下载的 Chromium(`playwright install chromium`)
- **由人工登录过一次** muse.ai 的配置文件——桥接不会替你走登录流程

## 安装

```bash
git clone https://github.com/sovit79/muse-web-to-api.git
cd muse-web-to-api

# 虚拟环境 + playwright
python3 -m venv venv
./venv/bin/pip install --upgrade pip playwright
./venv/bin/playwright install chromium

# 先启动专用 Chromium(CDP 9223)，再启动服务器
bash launch.sh
./venv/bin/python server.py
```

第一次需要在 Chromium 里登录 `https://muse.ai/`(见下文*重新登录*)。会话保存在 `profile/`，之后只发请求即可。

## 作为服务运行(systemd --user)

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
journalctl --user -u muse-web-to-api.service -n 50 --no-pager
```

- enable 后开机自动启动(`Restart=always`)。
- Chromium 挂掉时，下一个请求会通过 `launch.sh` 自动重启(配置文件还在，无需重新登录)。
- `KillMode=process` 让服务重启时 Chromium 不被杀掉。

## API

### GET /v1/models

```json
{"object":"list","data":[{"id":"muse","object":"model","owned_by":"meta-muse"},{"id":"muse-agent","object":"model","owned_by":"meta-muse"}]}
```

用 `MUSE_MODELS` 修改列表(默认 `muse,muse-agent`)。模型名不参与路由，只原样回写到响应的 `model` 字段——
因为 Muse 网页应用只有一个账号、一个会话。

### POST /v1/chat/completions

```bash
curl -s http://127.0.0.1:4982/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"muse","messages":[{"role":"user","content":"只回答 OK"}]}'
```

- `stream: true` 时返回 SSE(`data: {...}` / `data: [DONE]`，`Transfer-Encoding: chunked`)：先 `role`，再若干 `content` 增量，最后 `finish_reason` 与 `[DONE]`。
- `usage` 是**按字符数/4 估算**的(Muse 不提供用量)。
- 设置了 `MUSE_BRIDGE_KEY` 时，缺少 `Authorization: Bearer <KEY>` 会返回 `401`。

### tools(函数调用)

传入 `tools` 即进入**提示词驱动的工具模式**。当模型在 `json` 代码块里写出

```json
{"tool_calls":[{"name":"...","arguments":{...}}]}
```

或 `{"content":"..."}` 中的一个时，解析器会转换成 OpenAI 的 `tool_calls`。

- `tool_choice: "required"` — 首次回答没有工具调用时再请求一次
- `tool_choice: {"type":"function","function":{"name":"…"}}` — 强制指定函数名
- `tool_choice: "none"` — 从提示词中去掉工具 schema，按普通文本回答
- `response_format: {"type":"json_object"}` — 没有工具调用时让 `content` 以 JSON 对象返回
- **工具由客户端执行。** 桥接只返回意图(`tool_calls`)，把结果以 `role: "tool"` 消息回传即可继续下一轮。

```python
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:4982/v1", api_key="not-needed")

tools = [{"type": "function", "function": {
    "name": "get_weather",
    "description": "Get current weather for a city",
    "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]},
}}]

r = client.chat.completions.create(model="muse",
    messages=[{"role": "user", "content": "首尔天气怎么样?"}], tools=tools)
print(r.choices[0].message.tool_calls[0].function.name)  # get_weather
```

### GET /health

```json
{"ok":true,"busy":false,"queue":0,"service":"muse-web-to-api"}
```

`busy` 表示工作线程是否正在处理请求，`queue` 是排队数，可用于监控。

## 请求处理流程

1. 打开 `https://muse.ai/thread/new`，取得一个空的侧边会话(没有历史上下文，用 `NONE` 回答验证过)
2. 把提示词填入输入框(`textarea[aria-label="Message"]`)并回车
3. 轮询新的 `[data-message-id^="assistant-msg-"]` 节点文本，超过 1.8 秒没有变化且生成指示消失即判定完成
4. 取到回答后**删除该会话**(只删应用标记 `aria-current="page"` 的那一行，主聊天与 WhatsApp 不受影响)，
   用户聊天列表里不会留下桥接的提示词
5. 按 OpenAI 格式返回(JSON 或 SSE)

耗时预算：页面跳转 1.5–2 秒 + 生成 2–30 秒。并发请求在队列中依次处理。

## 环境变量

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `MUSE_PORT` | 4982 | 监听端口 |
| `MUSE_HOST` | 127.0.0.1 | 绑定地址 |
| `MUSE_BRIDGE_KEY` | (无) | 设置后要求 `Authorization: Bearer KEY` |
| `MUSE_TIMEOUT` | 240 | 整个回答的超时(秒) |
| `MUSE_FIRST_TIMEOUT` | 180 | 首个回答节点的等待(秒) |
| `MUSE_QUIET` | 1.8 | 回答静默这么久即判定完成 |
| `MUSE_KEEP_THREADS` | 0 | 为 1 时保留会话不删除 |
| `MUSE_MODELS` | muse,muse-agent | `/v1/models` 的列表 |

更换部署目录时用到的变量见下文*在其他机器上运行*。

## 实测(2026-12-14)

- `GET /v1/models`: 200
- 文本：`"OK라고만 답해"` → `"OK"`(含页面跳转约 8 秒)
- tool_calls：`"서울 날씨 알려줘"` + `get_weather` → `get_weather {"city":"서울"}`(约 8 秒)；把工具结果回传后的下一轮 → `"서울은 현재 맑고, 기온은 2°C입니다."`
- 流式：role → 6 个 content 增量 → stop → `[DONE]`(长回答约 10 秒)
- 并发 2 个请求：串行处理，两个都正常返回(15.6 秒)

## 注意事项与限制

- **它是智能体应用。** Muse 拥有工具、VM 和已连接账户，提示词较长或带指令性时，它可能自己尝试动手。桥接会在提示词开头
  加入“不要使用工具、浏览器或账户，只用文本回答”的规则，但重要工作仍要查看 Muse 侧的审批通知。
- **速度慢。** 页面跳转 1.5–2 秒 + 生成 2–30 秒，比 Gemini 桥接慢，并发处理量只有 1 件。
- **会话过期返回 502。** 找不到 `textarea` 时返回 `502 upstream_error`,重新登录见下文。
- **不是纯无头模式。** 登录需要真实窗口;登录后可以用 `--headless=new` 长期运行。
- **Muse 会自动建会话。** 每个新会话都会附带一个 "Generate a chat session title" 会话，应用里删不掉。
  (不设置 `MUSE_KEEP_THREADS` 时，提问会话本体会在应答后立即删除。)
- **token 数是估算值。** `usage` 按字符数/4 计算。
- **条款和配额由使用者负责。** 请确认 Muse 账号的使用条款与用量上限，并控制调用频率，避免自动化导致账号被封。
  桥接不向外部发送数据(只有本机进程间通信),但提示词最终会进入 Muse 网页应用。

## 安全与隐私

- 服务器默认只绑定 `127.0.0.1`。若要对外开放,**必须**设置 `MUSE_BRIDGE_KEY`。
- 登录会话(`profile/`、`.cookies.json`)已列入 `.gitignore`,不会进入仓库;`.cookies.json` 权限为 `0600`。
- cookie 值不会出现在日志中，提示词和回答也不写入磁盘。
- 在远程机器上使用时，建议用 SSH 隧道(`ssh -L 4982:127.0.0.1:4982 …`)。

## 在其他机器上运行

脚本的默认值针对开发机(`/home/sovit/muse-web-to-api`)。放到别处时覆盖下列变量:

| 变量 | 使用位置 | 默认 |
| --- | --- | --- |
| `MUSE_DIR` | `launch.sh`、`run.sh` | 脚本所在目录 |
| `MUSE_CHROME` | `launch.sh` | `$HOME/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome` |
| `MUSE_PYTHON` | `run.sh` | `<repo>/venv/bin/python` |
| `MUSE_SHOTS` | `drv.py` | `<repo>/shots` |
| `MUSE_CDP` | `muse_client.py` | `http://127.0.0.1:9223` |

`tools/s1.py`~`s24.py` 是搭建桥接时通过 `drv.py` 一步步执行的记录。`sys.path` 被固定为开发机路径，
在别处使用时只改那一行即可。

## 重新登录(会话过期)

1. `bash launch.sh`(Chromium 9223)
2. 用 `venv/bin/python - <<'PY'` 打开 `https://muse.ai/`,在 `input[placeholder="Mobile number or email"]`
   填入 Muse 账号邮箱 → `button[type=submit]`
3. 输入该邮箱收到的 6 位验证码(输入后自动提交)。若用 Gmail:
   `gog --readonly gmail search --account MUSE_EMAIL "muse OR meta newer_than:1h" --max 5`
4. 在账户选择界面选择要使用的账号
5. 把 `ctx.cookies()` 保存到 `<repo>/.cookies.json`(0600)

## 姊妹项目

| 仓库 | 目标 | 端口 |
| --- | --- | --- |
| [gemini-web-to-api](https://github.com/sovit79/gemini-web-to-api) | Google Gemini 网页应用 | 4981 |
| **muse-web-to-api**(本仓库) | Meta Muse(muse.ai)网页应用 | 4982 |

## 许可证

MIT — 见 [LICENSE](LICENSE)。
