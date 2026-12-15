<p align="center"><img src="docs/images/banner.png" alt="muse-web-to-api — Meta Muse(muse.ai) 웹 앱을 OpenAI 호환 API로 감싸는 로컬 브리지" width="100%"/></p>

<h1 align="center">muse-web-to-api — Meta Muse(muse.ai)를 OpenAI 호환 API로</h1>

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

**muse.ai(Meta Muse)** 웹 앱을 **OpenAI 호환 REST API**로 감싸는 로컬 브리지다. 포트 **4982**, 바인드 `127.0.0.1`.
`/v1/chat/completions`·`/v1/models`·`/health` 세 개의 엔드포인트만 있으면 되고, 브라우저를 직접 자동화하는 대신
**로그인된 실제 Muse 웹 앱**을 전용 Chromium에 띄워 두고 HTTP 요청마다 그 DOM을 통해 질문을 보내고 응답을 읽는다.
덕분에 `openai` 파이썬/노드 SDK, Hermes Agent, OpenClaw, LangChain, LibreChat 같은 **OpenAI API 클라이언트에
`base_url`만 바꿔 끼우면** Muse가 그대로 LLM 백엔드가 된다.

같은 자리(4981)의 자매 프로젝트 [gemini-web-to-api](https://github.com/sovit79/gemini-web-to-api)와 **같은 규격·같은 구조**라,
두 브리지를 동시에 띄워 두고 모델 이름만 바꿔 쓰는 식으로 운용할 수 있다.

- **OpenAI 호환** — `/v1/models`, `/v1/chat/completions`, `stream`, `tools`(JSON `tool_calls`), `/health`
- **SSE 스트리밍** — `data: {...}` 델타 → `data: [DONE]` (chunked)
- **프롬프트 기반 툴 브리지** — OpenAI `tools` 스키마를 프롬프트로 옮기고, 모델이 쓴 `json` 펜스 한 개를 OpenAI `tool_calls`로 되돌린다
- **직렬 워커** — 페이지 조작은 단일 워커 스레드에서 하나씩. 동시 요청은 큐에 쌓여 순서대로 처리된다
- **자동 정리** — 응답을 받은 뒤 브리지가 만든 스레드는 즉시 삭제(사용자 채팅 목록에 남지 않는다)
- **세션 유지** — Chromium이 죽어도 다음 요청에서 재기동. 프로필이 남아 있어 재로그인이 필요 없다

## 아키텍처

<p align="center"><img src="docs/images/architecture.png" alt="구조: OpenAI API 클라이언트 → Python Playwright 브리지 서버(4982, 직렬 큐) → 전용 Chromium(CDP 9223)의 muse.ai 웹 앱, 응답은 JSON으로 회신" width="100%"/></p>

```
OpenAI API 클라이언트          브리지(이 저장소)                 전용 Chromium
───────────────────           ────────────────                ──────────────
POST /v1/chat/completions ──►  server.py :4982 (직렬 큐)
                                   │  CDP :9223 제어
                                   └──────────────────────────►  muse.ai 웹 앱 (로그인된 세션)
                               ◄──── DOM에서 응답 텍스트 수집 ◄──┘
JSON / SSE 응답  ◄────────────┘
```

다이어그램의 *Auto-Cleanup*은 응답이 끝난 **임시 스레드를 지우는** 동작을 뜻한다. 로그인 세션을 유지해야 하므로
**Chromium 프로세스 자체는 계속 떠 있다**(프로필이 남아 있으면 재로그인 없이 다음 요청을 받는다).

## 왜 브라우저를 감싸는가

Muse 웹 클라이언트는 `wss://hatch.metaaivm.com/v1/noise`(**Noise_XX**)로 대화하고,
`/api/hatch/token` 같은 HTTP 경로는 쿠키가 있어도 `Forbidden`을 돌려준다. 암호화된 프레임을 다시 구현하는 대신,
**로그인된 실제 웹 앱**을 전용 Chromium에 띄워 두고 HTTP 요청마다 그 DOM을 통해 질문을 보내고 응답을 읽는다.
브리지 입장에서 Muse 쪽 프로토콜 변경은 "DOM 셀렉터가 바뀌었는지" 정도의 문제로 줄어든다.

## 구성 요소

| 경로 | 역할 |
| --- | --- |
| `server.py` | OpenAI 호환 HTTP 서버(포트 4982). 모든 페이지 조작은 단일 워커 스레드에서 직렬 실행 |
| `muse_client.py` | CDP(9223)로 붙어 작성창 입력·응답 수집·스레드 정리 |
| `launch.sh` | 전용 Chromium(`--user-data-dir=profile`, `--remote-debugging-port=9223`) 기동 |
| `run.sh` | Chromium 확인 후 `venv/bin/python server.py` 실행 (systemd `ExecStart`) |
| `drv.py` | 개발용 드라이버(페이지 열기·스크린샷·1회 질의) |
| `cleanup.py` | 남아 있는 브리지 스레드 일괄 정리 |
| `smoke.sh` | 모델 목록·텍스트·tool_calls 3종 점검 |
| `profile/` | muse.ai 로그인 세션이 담긴 Chromium 프로필 |
| `.cookies.json` | 로그인 직후 추출한 쿠키(0600). 값은 로그·보고에 출력하지 않는다 |
| `venv/` | uv로 만든 3.13 가상환경(playwright 1.65.2) |
| `tools/` | 브리지를 만들며 `drv.py`로 한 단계씩 실행한 기록(`s1.py`~`s24.py`) |

## 요구사항

- Linux(권장: systemd `--user`를 쓰는 데스크톱/서버), Python 3.13
- Playwright가 내려받은 Chromium (`playwright install chromium`)
- muse.ai에 **한 번은 사람이 로그인해 둔 프로필** — 브리지는 로그인 화면을 대신 통과하지 않는다

## 설치

```bash
git clone https://github.com/sovit79/muse-web-to-api.git
cd muse-web-to-api

# 가상환경 + playwright
python3 -m venv venv
./venv/bin/pip install --upgrade pip playwright
./venv/bin/playwright install chromium

# 전용 Chromium 기동(CDP 9223) 후 서버 실행
bash launch.sh
./venv/bin/python server.py
```

처음 한 번은 Chromium이 뜬 상태에서 `https://muse.ai/`에 로그인한다(아래 *재로그인 절차*). 로그인 세션은 `profile/`에 남고,
이후에는 재로그인 없이 요청만으로 동작한다.

## 서비스로 돌리기 (systemd --user)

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

- 유닛을 enable해 두면 부팅 후 자동 기동한다(`Restart=always`).
- Chromium이 죽어도 다음 요청에서 `launch.sh`로 **자동 재기동**한다(프로필이 남아 있어 재로그인 불필요).
- `KillMode=process`라 서비스 재시작 시 Chromium 프로세스는 유지된다.

## API

### GET /v1/models

```json
{"object":"list","data":[{"id":"muse","object":"model","owned_by":"meta-muse"},{"id":"muse-agent","object":"model","owned_by":"meta-muse"}]}
```

목록은 `MUSE_MODELS`로 바꾼다(기본 `muse,muse-agent`). 모델 이름은 라우팅에 쓰이지 않고 응답의 `model` 필드에 그대로 돌아간다 —
Muse 웹 앱은 한 계정·한 세션이라 모델별 분기가 없다.

### POST /v1/chat/completions

```bash
curl -s http://127.0.0.1:4982/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"muse","messages":[{"role":"user","content":"OK라고만 답해"}]}'
```

```json
{
  "id": "chatcmpl-…", "object": "chat.completion", "model": "muse",
  "choices": [{"index": 0, "message": {"role": "assistant", "content": "OK"}, "finish_reason": "stop"}],
  "usage": {"prompt_tokens": 42, "completion_tokens": 1, "total_tokens": 43}
}
```

- `stream: true`면 SSE(`data: {...}` / `data: [DONE]`)로 델타를 흘린다(`Transfer-Encoding: chunked`). 첫 청크는 `role`, 이후 `content` 델타, 마지막은 `finish_reason`과 `[DONE]`.
- `usage` 토큰 수는 **문자수/4 추정치**다(Muse가 사용량을 주지 않는다).
- `MUSE_BRIDGE_KEY`가 설정돼 있으면 `Authorization: Bearer <KEY>`가 없을 때 `401`을 돌려준다.

### tools (함수 호출)

`tools`를 주면 **프롬프트 기반 tool 브리지**로 동작한다. 모델이

```json
{"tool_calls":[{"name":"...","arguments":{...}}]}
```

또는 `{"content":"..."}` 한 개를 `json` 펜스 안에 쓰면 파서가 OpenAI `tool_calls`로 변환한다.

- `tool_choice: "required"` — 첫 응답에 툴 호출이 없으면 한 번 재요청한다(그래도 없으면 텍스트 응답)
- `tool_choice: {"type":"function","function":{"name":"…"}}` — 해당 이름을 강제
- `tool_choice: "none"` — 툴 스키마를 프롬프트에서 빼고 일반 텍스트로 응답
- `response_format: {"type":"json_object"}` — 툴 호출이 없을 때 `content`를 JSON 객체로 받는다
- 툴 실행은 **클라이언트가** 한다. 브리지는 호출 의도(`tool_calls`)만 돌려주고, 결과를 `role: "tool"` 메시지로 다시 보내면 다음 턴을 이어 간다.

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
    messages=[{"role": "user", "content": "서울 날씨 알려줘"}],
    tools=tools,
)
print(r.choices[0].message.tool_calls[0].function.name,   # get_weather
      r.choices[0].message.tool_calls[0].function.arguments)  # {"city":"서울"}
```

### GET /health

```json
{"ok":true,"busy":false,"queue":0,"service":"muse-web-to-api"}
```

`busy`는 워커가 요청을 처리 중인지, `queue`는 대기 중인 요청 수다. 모니터링·업타임 체크용.

## 요청 처리 흐름

1. `https://muse.ai/thread/new`로 이동 → 빈 사이드챗 확보(기존 대화 맥락 없음, `NONE` 응답으로 확인함)
2. 작성창(`textarea[aria-label="Message"]`)에 프롬프트를 넣고 Enter
3. `[data-message-id^="assistant-msg-"]` 중 새 노드의 텍스트를 폴링, 1.8초 이상 변동이 없고 생성 표시가 사라지면 완료로 판정
4. 응답 확보 후 **그 스레드를 삭제**(앱이 `aria-current="page"`로 표시한 행만 지운다. 메인 채팅·WhatsApp은 건드리지 않음) → 사용자 채팅 목록에 브리지 프롬프트가 남지 않는다
5. 응답을 OpenAI 형식(JSON 또는 SSE)으로 회신

페이지 이동 1.5–2초 + 응답 생성 2–30초가 기본 예산이다. 동시에 들어온 요청은 1번부터 순서대로 큐에서 처리된다.

## 환경변수

| 변수 | 기본 | 설명 |
| --- | --- | --- |
| `MUSE_PORT` | 4982 | listen 포트 |
| `MUSE_HOST` | 127.0.0.1 | 바인드 주소 |
| `MUSE_BRIDGE_KEY` | (없음) | 있으면 `Authorization: Bearer KEY` 요구 |
| `MUSE_TIMEOUT` | 240 | 응답 전체 대기(초) |
| `MUSE_FIRST_TIMEOUT` | 180 | 첫 응답 노드까지 대기(초) |
| `MUSE_QUIET` | 1.8 | 응답이 이만큼 조용하면 완료 판정 |
| `MUSE_KEEP_THREADS` | 0 | 1이면 스레드를 지우지 않고 남긴다 |
| `MUSE_MODELS` | muse,muse-agent | `/v1/models` 목록 |

실행 경로를 바꿀 때 쓰는 변수는 아래 *다른 머신에서 돌리려면* 절에 정리했다.

## 실측 (2026-12-14)

- `GET /v1/models`: 200
- 텍스트: `"OK라고만 답해"` → `"OK"` (약 8초, 페이지 이동 포함)
- tool_calls: `"서울 날씨 알려줘"` + `get_weather` → `tool_calls` `get_weather {"city":"서울"}` (약 8초),
  tool 결과를 넣은 후속 턴 → `"서울은 현재 맑고, 기온은 2°C입니다."`
- 스트림: role → content 델타 6개 → stop → `[DONE]` (긴 답변 10초)
- 동시 2요청: 직렬 처리 후 각각 정상 응답(15.6초)

## 알아둘 것 / 한계

- **에이전트 앱이다.** Muse는 툴·VM·연결 계정을 가진 에이전트라 프롬프트가 길거나 지시형이면 스스로 행동하려 할 수 있다.
  브리지는 프롬프트 서두에 "툴·브라우저·계정을 쓰지 말고 텍스트로만 답하라"는 규칙을 넣지만,
  중요 작업은 Muse 쪽 승인 알림을 확인해야 한다.
- **느리다.** 페이지 이동 1.5–2초 + 응답 생성 2–30초. Gemini 브리지보다 느리고, 동시 요청은 직렬이라 처리량이 1건씩이다.
- **세션 만료 시 502.** `textarea`가 없으면 `502 upstream_error`를 돌려준다. 재로그인은 아래 절차.
- **헤드리스 전용이 아니다.** 로그인에는 실제 화면이 필요하다. 로그인 후에는 `--headless=new`로 계속 돌 수 있다.
- **Muse가 자동으로 스레드를 만든다.** 새 스레드마다 "Generate a chat session title" 스레드가 생기며 앱에서 지울 수 없다.
  (`MUSE_KEEP_THREADS`로 남기지 않는 한 질문 스레드 자체는 응답 직후 삭제된다.)
- **토큰 수는 추정치다.** `usage`는 문자수/4.
- **약관·쿼터는 사용자 책임.** Muse 계정의 이용 조건과 사용량 한도를 확인하고, 자동화가 계정 정지로 이어지지 않도록 호출 빈도를 조절한다.
  브리지는 외부로 아무 데이터도 보내지 않지만(로컬 프로세스 사이 통신만), 최종적으로는 Muse 웹 앱에 프롬프트가 전달된다.

## 보안·프라이버시

- 서버는 기본적으로 `127.0.0.1`에만 바인드된다. 외부에 열려면 `MUSE_BRIDGE_KEY`를 **반드시** 설정한다.
- 로그인 세션(`profile/`, `.cookies.json`)은 `.gitignore`에 포함되어 저장소에 올라가지 않는다. `.cookies.json`은 `0600`.
- 로그·응답 어디에도 쿠키 값을 출력하지 않는다. 프롬프트와 응답은 디스크에 저장하지 않는다.
- 원격 머신에 두고 쓸 때는 SSH 터널(`ssh -L 4982:127.0.0.1:4982 …`)로 접속하는 편이 안전하다.

## 다른 머신에서 돌리려면

이 저장소의 스크립트는 기본값이 개발 머신(`/home/sovit/muse-web-to-api`)에 맞춰져 있다.
다른 경로에 두면 다음 환경변수로 바꾸면 된다.

| 변수 | 쓰는 곳 | 기본 |
| --- | --- | --- |
| `MUSE_DIR` | `launch.sh`, `run.sh` | 스크립트가 있는 디렉터리 |
| `MUSE_CHROME` | `launch.sh` | `$HOME/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome` |
| `MUSE_PYTHON` | `run.sh` | `저장소/venv/bin/python` |
| `MUSE_SHOTS` | `drv.py` | `저장소/shots` |
| `MUSE_CDP` | `muse_client.py` | `http://127.0.0.1:9223` |

`tools/` 아래 `s1.py`~`s24.py`는 브리지를 만들며 `drv.py`로 한 단계씩 실행한 기록이다.
`sys.path`가 개발 머신 경로로 박혀 있으므로 다른 곳에서 쓰려면 그 줄만 고치면 된다.

## 재로그인 절차 (세션 만료 시)

1. `bash launch.sh` (Chromium 9223)
2. `venv/bin/python - <<'PY'` 로 `https://muse.ai/` 접속 → `input[placeholder="Mobile number or email"]`에
   Muse 계정 이메일 입력 → `button[type=submit]`
3. 그 메일로 온 6자리 코드를 확인해 입력한다(입력 후 자동 제출됨).
   Gmail을 쓰면 `gog --readonly gmail search --account MUSE_EMAIL "muse OR meta newer_than:1h" --max 5`로 읽을 수 있다.
4. 계정 선택 화면에서 프롬프트를 돌릴 계정을 고른다.
5. `ctx.cookies()`를 `저장소/.cookies.json`(0600)로 저장

## 자매 프로젝트

| 저장소 | 대상 | 포트 |
| --- | --- | --- |
| [gemini-web-to-api](https://github.com/sovit79/gemini-web-to-api) | Google Gemini 웹 앱 | 4981 |
| **muse-web-to-api** (이 저장소) | Meta Muse(muse.ai) 웹 앱 | 4982 |

## 라이선스

MIT — [LICENSE](LICENSE) 참고.
