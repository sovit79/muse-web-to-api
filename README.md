# muse-web-to-api

muse.ai(Meta Muse) 웹 앱을 OpenAI 호환 API로 감싸는 로컬 브리지. 포트 **4982**, 바인드 `127.0.0.1`.
`/home/sovit/gemini-web-to-api`(4981)와 같은 자리에 같은 규격으로 붙는다.

## 왜 브라우저를 감싸는가

Muse 웹 클라이언트는 `wss://hatch.metaaivm.com/v1/noise`(Noise_XX)로 대화하고
`/api/hatch/token` 같은 HTTP 경로는 쿠키가 있어도 `Forbidden`을 돌려준다. 암호화된
프레임을 다시 구현하는 대신, **로그인된 실제 웹 앱**을 전용 Chromium에 띄워 두고
HTTP 요청마다 그 DOM을 통해 질문을 보내고 응답을 읽는다.

## 구성 요소

| 경로 | 역할 |
| --- | --- |
| `server.py` | OpenAI 호환 HTTP 서버(포트 4982). 모든 페이지 조작은 단일 워커 스레드에서 직렬 실행 |
| `muse_client.py` | CDP(9223)로 붙어 작성창 입력·응답 수집·스레드 정리 |
| `launch.sh` | 전용 Chromium(`--user-data-dir=profile`, `--remote-debugging-port=9223`) 기동 |
| `run.sh` | Chromium 확인 후 `venv/bin/python server.py` 실행 (systemd ExecStart) |
| `profile/` | muse.ai 로그인 세션이 담긴 Chromium 프로필 |
| `.cookies.json` | 로그인 직후 추출한 쿠키(0600). 값은 로그·보고에 출력하지 않는다 |
| `venv/` | uv로 만든 3.13 가상환경(playwright 1.65.2) |
| `smoke.sh` | 모델 목록·텍스트·tool_calls 3종 점검 |

## 서비스

```bash
systemctl --user status muse-web-to-api.service
systemctl --user restart muse-web-to-api.service
journalctl --user -u muse-web-to-api.service -n 50 --no-pager
```

- 유닛: `~/.config/systemd/user/muse-web-to-api.service` (enable 완료, `Restart=always`)
- Chromium이 죽어도 다음 요청에서 `launch.sh`로 자동 재기동한다(프로필이 남아 있어 재로그인 불필요).
- `KillMode=process`라 서비스 재시작 시 Chromium은 유지된다.

## API

### GET /v1/models

```json
{"object":"list","data":[{"id":"muse","object":"model","owned_by":"meta-muse"},{"id":"muse-agent",...}]}
```

### POST /v1/chat/completions

```bash
curl -s http://127.0.0.1:4982/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"muse","messages":[{"role":"user","content":"OK라고만 답해"}]}'
```

- `stream: true`면 SSE(`data: {...}` / `data: [DONE]`)로 델타를 흘린다(Transfer-Encoding: chunked).
- `tools`를 주면 프롬프트 기반 tool 브리지로 동작한다. 모델이
  `{"tool_calls":[{"name":"...","arguments":{...}}]}` 또는 `{"content":"..."}` 한 개를
  ```json 펜스 안에 쓰면 파서가 OpenAI `tool_calls`로 변환한다.
  `tool_choice: "required"`/`{"type":"function","function":{"name":...}}`도 지원.
- `usage` 토큰 수는 문자수/4 추정치다(Muse가 사용량을 주지 않음).

### GET /health

```json
{"ok":true,"busy":false,"queue":0,"service":"muse-web-to-api"}
```

## 요청 처리 흐름

1. `https://muse.ai/thread/new`로 이동 → 빈 사이드챗 확보(기존 대화 맥락 없음, `NONE` 응답으로 확인함)
2. 작성창(`textarea[aria-label="Message"]`)에 프롬프트를 넣고 Enter
3. `[data-message-id^="assistant-msg-"]` 중 새 노드의 텍스트를 폴링, 1.8초 이상 변동이 없고
   생성 표시가 사라지면 완료로 판정
4. 응답 확보 후 **그 스레드를 삭제**(앱이 `aria-current="page"`로 표시한 행만 지운다.
   메인 채팅·WhatsApp은 건드리지 않음) → 사용자 채팅 목록에 브리지 프롬프트가 남지 않는다

## 환경변수

| 변수 | 기본 | 설명 |
| --- | --- | --- |
| `MUSE_PORT` | 4982 | listen 포트 |
| `MUSE_HOST` | 127.0.0.1 | 바인드 주소 |
| `MUSE_BRIDGE_KEY` | (없음) | 있으면 `Authorization: Bearer <key>` 요구 |
| `MUSE_TIMEOUT` | 240 | 응답 전체 대기(초) |
| `MUSE_FIRST_TIMEOUT` | 180 | 첫 응답 노드까지 대기(초) |
| `MUSE_QUIET` | 1.8 | 응답이 이만큼 조용하면 완료 판정 |
| `MUSE_KEEP_THREADS` | 0 | 1이면 스레드를 지우지 않고 남긴다 |
| `MUSE_MODELS` | muse,muse-agent | `/v1/models` 목록 |

## 실측(2026-12-14)

- `GET /v1/models`: 200
- 텍스트: `"OK라고만 답해"` → `"OK"` (약 8초, 페이지 이동 포함)
- tool_calls: `"서울 날씨 알려줘"` + `get_weather` → `tool_calls` `get_weather {"city":"서울"}`
  (약 8초), tool 결과를 넣은 후속 턴 → `"서울은 현재 맑고, 기온은 2°C입니다."`
- 스트림: role → content 델타 6개 → stop → `[DONE]` (긴 답변 10초)
- 동시 2요청: 직렬 처리 후 각각 정상 응답(15.6초)

## 알아둘 것

- **에이전트 앱이다.** Muse는 툴·VM·연결 계정을 가진 에이전트라 프롬프트가 길거나 지시형이면
  스스로 행동하려 할 수 있다. 브리지는 프롬프트 서두에 "툴·브라우저·계정을 쓰지 말고 텍스트로만
  답하라"는 규칙을 넣지만, 중요 작업은 Muse 쪽 승인 알림을 확인해야 한다.
- 속도는 페이지 이동 1.5~2초 + 응답 생성 2~30초. Gemini 브리지보다 느리다.
- 세션이 만료되면(`textarea` 없음) 502를 돌려준다. 재로그인은 아래 절차.
- Muse가 새 스레드마다 자동으로 "Generate a chat session title" 스레드를 만든다(지울 수 없음).

## 다른 머신에서 돌리려면

이 저장소의 스크립트는 기본값이 이 개발 머신(`/home/sovit/muse-web-to-api`)에 맞춰져 있다.
다른 경로에 두면 다음 환경변수로 바꾸면 된다.

| 변수 | 쓰는 곳 | 기본 |
| --- | --- | --- |
| `MUSE_DIR` | `launch.sh`, `run.sh` | 스크립트가 있는 디렉터리 |
| `MUSE_CHROME` | `launch.sh` | `$HOME/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome` |
| `MUSE_PYTHON` | `run.sh` | `<repo>/venv/bin/python` |
| `MUSE_SHOTS` | `drv.py` | `<repo>/shots` |
| `MUSE_CDP` | `muse_client.py` | `http://127.0.0.1:9223` |

`tools/` 아래 `s1.py`~`s24.py`는 브리지를 만들며 `drv.py`로 한 단계씩 실행한 기록이다.
`sys.path`가 개발 머신 경로로 박혀 있으므로 다른 곳에서 쓰려면 그 줄만 고치면 된다.

## 재로그인 절차(세션 만료 시)

1. `bash launch.sh` (Chromium 9223)
2. `venv/bin/python - <<'PY'` 로 `https://muse.ai/` 접속 → `input[placeholder="Mobile number or email"]`에
   Muse 계정 이메일 입력 → `button[type=submit]`
3. 그 메일로 온 6자리 코드를 확인해 입력한다(입력 후 자동 제출됨).
   Gmail을 쓰면 `gog --readonly gmail search --account <MUSE_EMAIL> "muse OR meta newer_than:1h" --max 5`로 읽을 수 있다.
4. 계정 선택 화면에서 프롬프트를 돌릴 계정을 고른다.
5. `ctx.cookies()`를 `<repo>/.cookies.json`(0600)로 저장

`.cookies.json`·`profile/`·`shots/`·`venv/`는 `.gitignore`에 들어 있어 저장소에 올라가지 않는다.
