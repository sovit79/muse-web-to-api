<p align="center"><img src="docs/images/banner.png" alt="muse-web-to-api — puente local que expone la app web Meta Muse (muse.ai) como API compatible con OpenAI" width="100%"/></p>

<h1 align="center">muse-web-to-api — Meta Muse (muse.ai) como API compatible con OpenAI</h1>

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

Un puente local que envuelve la **app web de muse.ai (Meta Muse)** en una **API REST compatible con OpenAI**. Puerto
**4982**, escucha solo en `127.0.0.1`. Expone tres rutas — `/v1/chat/completions`, `/v1/models` y `/health` — y en lugar de
reimplementar el protocolo cifrado del sitio, mantiene la **app web real, ya autenticada**, abierta en un Chromium
dedicado y envía cada petición HTTP a través del DOM de esa página. Cambia el `base_url` en cualquier cliente de la API de
OpenAI —el SDK `openai` de Python o Node, Hermes Agent, OpenClaw, LangChain, LibreChat— y Muse pasa a ser tu backend LLM.

Comparte puerto, estructura y formato con el proyecto hermano
[gemini-web-to-api](https://github.com/sovit79/gemini-web-to-api) (puerto 4981), así que los dos puentes pueden convivir y
elegirse por nombre de modelo.

- **Compatible con OpenAI** — `/v1/models`, `/v1/chat/completions`, `stream`, `tools` (`tool_calls` en JSON), `/health`
- **Streaming SSE** — deltas `data: {...}` → `data: [DONE]`, enviados en chunked
- **Puente de tools por prompt** — el esquema `tools` de OpenAI se vuelca en el prompt y el único bloque `json` que
  escribe el modelo se parsea de vuelta a `tool_calls`
- **Worker serial** — toda la manipulación de la página corre en un solo hilo; las peticiones concurrentes se encolan
- **Limpieza automática** — el hilo que abrió el puente se borra en cuanto llega la respuesta, así tu lista de chats de
  Muse nunca muestra el tráfico del puente
- **Sesión persistente** — si Chromium cae, se relanza en la siguiente petición; el perfil guardado evita volver a entrar

## Arquitectura

<p align="center"><img src="docs/images/architecture.png" alt="Flujo: cliente de la API de OpenAI → servidor puente en Python/Playwright (puerto 4982, cola serial) → Chromium dedicado (CDP 9223) con la app web de muse.ai; la respuesta vuelve en JSON" width="100%"/></p>

```
Cliente de la API de OpenAI      puente (este repo)                 Chromium dedicado
──────────────────────────      ──────────────────                 ─────────────────
POST /v1/chat/completions ───►  server.py :4982 (cola serial)
                                    │  controla CDP :9223
                                    └──────────────────────────►  app web muse.ai (sesión iniciada)
                                ◄──── lee la respuesta del DOM ◄──┘
Respuesta JSON / SSE  ◄─────────────┘
```

*Auto-Cleanup* en el diagrama significa que el **hilo temporal se borra** tras la respuesta. El proceso de Chromium sigue
vivo, porque sostiene la sesión: mientras exista el perfil, la siguiente petición no necesita login.

## Por qué envolver un navegador

El cliente web de Muse habla con `wss://hatch.metaaivm.com/v1/noise` (**Noise_XX**) y rutas HTTP como
`/api/hatch/token` devuelven `Forbidden` incluso con cookies válidas. En vez de reimplementar las tramas cifradas, el
puente maneja la **app web real autenticada** en un Chromium dedicado y lee la respuesta del DOM. Desde el punto de vista
del puente, un cambio de protocolo en Muse se reduce a «¿se movió algún selector?».

## Componentes

| Ruta | Función |
| --- | --- |
| `server.py` | Servidor HTTP compatible con OpenAI (puerto 4982). Cada acción de página se ejecuta en serie en un hilo |
| `muse_client.py` | Se conecta por CDP (9223): escribe en el compositor, recoge la respuesta, limpia el hilo |
| `launch.sh` | Lanza el Chromium dedicado (`--user-data-dir=profile`, `--remote-debugging-port=9223`) |
| `run.sh` | Asegura Chromium y ejecuta `venv/bin/python server.py` (`ExecStart` de systemd) |
| `drv.py` | Driver de desarrollo: abrir página, captura, una consulta |
| `cleanup.py` | Borra en bloque los hilos que deja el puente |
| `smoke.sh` | Prueba rápida: lista de modelos, texto, tool_calls |
| `profile/` | Perfil de Chromium con la sesión de muse.ai |
| `.cookies.json` | Cookies exportadas tras el login (0600). Nunca se imprimen en logs ni informes |
| `venv/` | Entorno virtual 3.13 creado con uv (playwright 1.65.2) |
| `tools/` | El rastro de construcción — `s1.py`…`s24.py`, paso a paso con `drv.py` |

## Requisitos

- Linux (escritorio o servidor con systemd `--user`), Python 3.13
- El Chromium que instala Playwright (`playwright install chromium`)
- Un perfil donde **una persona haya iniciado sesión en muse.ai alguna vez** — el puente no recorre el login por ti

## Instalación

```bash
git clone https://github.com/sovit79/muse-web-to-api.git
cd muse-web-to-api

# entorno virtual + playwright
python3 -m venv venv
./venv/bin/pip install --upgrade pip playwright
./venv/bin/playwright install chromium

# arranca el Chromium dedicado (CDP 9223) y luego el servidor
bash launch.sh
./venv/bin/python server.py
```

La primera vez hay que entrar en `https://muse.ai/` con ese Chromium abierto (ver *Reiniciar sesión*). La sesión queda en
`profile/`, así que después basta con enviar peticiones.

## Como servicio (systemd --user)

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

- Habilitado, arranca al iniciar sesión (`Restart=always`).
- Si Chromium muere, la siguiente petición lo relanza con `launch.sh`; el perfil guardado evita el login.
- `KillMode=process` mantiene Chromium vivo al reiniciar el servicio.

## API

### GET /v1/models

```json
{"object":"list","data":[{"id":"muse","object":"model","owned_by":"meta-muse"},{"id":"muse-agent","object":"model","owned_by":"meta-muse"}]}
```

La lista se cambia con `MUSE_MODELS` (por defecto `muse,muse-agent`). El nombre de modelo no enruta nada: se devuelve tal
cual en el campo `model`, porque la app web de Muse es una sola cuenta y una sola sesión.

### POST /v1/chat/completions

```bash
curl -s http://127.0.0.1:4982/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"muse","messages":[{"role":"user","content":"Responde solo OK"}]}'
```

- `stream: true` devuelve SSE (`data: {...}` / `data: [DONE]`) con `Transfer-Encoding: chunked`: primero `role`, luego
  deltas de `content`, al final `finish_reason` y `[DONE]`.
- `usage` es una **estimación de caracteres/4**; Muse no informa del consumo.
- Con `MUSE_BRIDGE_KEY` definido, una petición sin `Authorization: Bearer <KEY>` recibe `401`.

### tools (function calling)

Al enviar `tools`, el puente entra en su **modo de tools por prompt**. Cuando el modelo escribe

```json
{"tool_calls":[{"name":"...","arguments":{...}}]}
```

o `{"content":"..."}` dentro de un bloque `json`, el parser lo convierte en `tool_calls` de OpenAI.

- `tool_choice: "required"` — si la primera respuesta no trae llamada, se pide una vez más
- `tool_choice: {"type":"function","function":{"name":"…"}}` — obliga a ese nombre
- `tool_choice: "none"` — quita el esquema de tools del prompt y responde como texto
- `response_format: {"type":"json_object"}` — sin llamada a tool, `content` vuelve como objeto JSON
- **Las tools las ejecuta tu cliente.** El puente solo devuelve la intención (`tool_calls`); devuelve el resultado como
  mensaje `role: "tool"` para continuar el turno.

```python
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:4982/v1", api_key="not-needed")

tools = [{"type": "function", "function": {
    "name": "get_weather",
    "description": "Get current weather for a city",
    "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]},
}}]

r = client.chat.completions.create(model="muse",
    messages=[{"role": "user", "content": "¿Qué tiempo hace en Seúl?"}], tools=tools)
print(r.choices[0].message.tool_calls[0].function.name)  # get_weather
```

### GET /health

```json
{"ok":true,"busy":false,"queue":0,"service":"muse-web-to-api"}
```

`busy` indica si el worker está ocupado y `queue` cuántas peticiones esperan: suficiente para monitorización.

## Flujo de una petición

1. Navega a `https://muse.ai/thread/new` para conseguir un chat lateral vacío (sin contexto previo; verificado con `NONE`)
2. Escribe el prompt en el compositor (`textarea[aria-label="Message"]`) y pulsa Enter
3. Sondea el texto del nuevo nodo `[data-message-id^="assistant-msg-"]`; se da por terminado cuando no cambia en 1,8 s y
   desaparece el indicador de generación
4. **Borra ese hilo** (solo la fila que la app marca con `aria-current="page"`; el chat principal y WhatsApp no se tocan)
   para que los prompts del puente no aparezcan en la lista del usuario
5. Devuelve la respuesta en formato OpenAI — JSON o SSE

Presupuesto: 1,5–2 s de navegación más 2–30 s de generación. Las peticiones concurrentes esperan en cola y se atienden en orden.

## Variables de entorno

| Variable | Valor por defecto | Significado |
| --- | --- | --- |
| `MUSE_PORT` | 4982 | puerto de escucha |
| `MUSE_HOST` | 127.0.0.1 | dirección de escucha |
| `MUSE_BRIDGE_KEY` | (sin definir) | si se define, exige `Authorization: Bearer KEY` |
| `MUSE_TIMEOUT` | 240 | espera total de la respuesta (s) |
| `MUSE_FIRST_TIMEOUT` | 180 | espera del primer nodo de respuesta (s) |
| `MUSE_QUIET` | 1.8 | da la respuesta por terminada tras ese silencio |
| `MUSE_KEEP_THREADS` | 0 | 1 conserva los hilos en lugar de borrarlos |
| `MUSE_MODELS` | muse,muse-agent | lista servida por `/v1/models` |

Las variables para reubicar el checkout están en *Ejecutarlo en otra máquina*, más abajo.

## Medido (2026-12-14)

- `GET /v1/models`: 200
- Texto: `"OK라고만 답해"` → `"OK"` (~8 s con la navegación incluida)
- tool_calls: `"서울 날씨 알려줘"` + `get_weather` → `tool_calls` `get_weather {"city":"서울"}` (~8 s); el turno siguiente
  con el resultado → `"서울은 현재 맑고, 기온은 2°C입니다."`
- Stream: role → 6 deltas de content → stop → `[DONE]` (10 s con una respuesta larga)
- Dos peticiones concurrentes: serializadas, ambas correctas (15,6 s)

## Advertencias y límites

- **Es una app de agente.** Muse tiene tools, una VM y cuentas conectadas, así que un prompt largo o imperativo puede
  llevarle a actuar por su cuenta. El puente antepone una regla de «sin tools, sin navegador, sin cuentas: responde solo
  con texto», pero para lo importante revisa las notificaciones de aprobación en Muse.
- **Es lento.** 1,5–2 s de navegación más 2–30 s de generación, más lento que el puente de Gemini, y la concurrencia es 1.
- **La sesión caducada devuelve 502.** Si falta el `textarea`, el puente responde `502 upstream_error`; ver *Reiniciar sesión*.
- **No es solo headless.** El login necesita una ventana real. Después puede seguir con `--headless=new`.
- **Muse crea hilos que no se pueden borrar.** Cada hilo nuevo genera además un hilo "Generate a chat session title" que la
  app no deja eliminar. (Salvo que se defina `MUSE_KEEP_THREADS`, el hilo de la pregunta se borra tras la respuesta.)
- **Los tokens son una estimación.** `usage` es caracteres/4.
- **Los términos y la cuota son responsabilidad de quien lo usa.** Revisa las condiciones y los límites de la cuenta de
  Muse y mantén un ritmo de llamadas prudente para que la automatización no suspenda la cuenta. El puente no envía nada al
  exterior (solo tráfico local entre procesos), pero el prompt sí acaba en la app web de Muse.

## Seguridad y privacidad

- El servidor escucha solo en `127.0.0.1` por defecto. Si lo expones, define `MUSE_BRIDGE_KEY` — **siempre**.
- La sesión (`profile/`, `.cookies.json`) está en `.gitignore` y nunca llega al repositorio; `.cookies.json` es `0600`.
- Los valores de las cookies no se imprimen y los prompts y respuestas no se escriben en disco.
- En una máquina remota, usa un túnel SSH: `ssh -L 4982:127.0.0.1:4982 …`.

## Ejecutarlo en otra máquina

Los scripts asumen la máquina de desarrollo (`/home/sovit/muse-web-to-api`). Si lo pones en otro sitio, sobrescribe:

| Variable | La usa | Por defecto |
| --- | --- | --- |
| `MUSE_DIR` | `launch.sh`, `run.sh` | el directorio de los scripts |
| `MUSE_CHROME` | `launch.sh` | `$HOME/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome` |
| `MUSE_PYTHON` | `run.sh` | `<repo>/venv/bin/python` |
| `MUSE_SHOTS` | `drv.py` | `<repo>/shots` |
| `MUSE_CDP` | `muse_client.py` | `http://127.0.0.1:9223` |

`tools/s1.py`…`s24.py` son el rastro de construcción, ejecutado paso a paso con `drv.py`. Su `sys.path` está fijado a la
ruta de desarrollo: cambia esa línea para reutilizarlos en otro sitio.

## Reiniciar sesión (cuando caduca)

1. `bash launch.sh` (Chromium en 9223)
2. Con `venv/bin/python - <<'PY'`, abre `https://muse.ai/`, escribe el correo de la cuenta Muse en
   `input[placeholder="Mobile number or email"]` y pulsa `button[type=submit]`
3. Introduce el código de 6 dígitos que llega a ese correo (se envía solo). Con Gmail:
   `gog --readonly gmail search --account MUSE_EMAIL "muse OR meta newer_than:1h" --max 5`
4. En el selector de cuentas, elige la que quieras manejar
5. Guarda `ctx.cookies()` en `<repo>/.cookies.json` (0600)

## Proyecto hermano

| Repositorio | Objetivo | Puerto |
| --- | --- | --- |
| [gemini-web-to-api](https://github.com/sovit79/gemini-web-to-api) | app web de Google Gemini | 4981 |
| **muse-web-to-api** (este repo) | app web de Meta Muse (muse.ai) | 4982 |

## Licencia

MIT — ver [LICENSE](LICENSE).
