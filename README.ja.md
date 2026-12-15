<p align="center"><img src="docs/images/banner.png" alt="muse-web-to-api — Meta Muse(muse.ai)の Web アプリを OpenAI 互換 API にするローカルブリッジ" width="100%"/></p>

<h1 align="center">muse-web-to-api — Meta Muse(muse.ai)を OpenAI 互換 API に</h1>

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

**muse.ai(Meta Muse)** の Web アプリを **OpenAI 互換 REST API** で包むローカルブリッジです。ポート **4982**、
バインド先 `127.0.0.1`。エンドポイントは `/v1/chat/completions`・`/v1/models`・`/health` の 3 つだけで、
サイトの暗号化プロトコルを再実装する代わりに、**ログイン済みの実際の Muse Web アプリ**を専用 Chromium に開いたまま
HTTP リクエストごとにその DOM 経由で質問を送り、応答を読み取ります。`openai` の Python/Node SDK、Hermes Agent、
OpenClaw、LangChain、LibreChat など **OpenAI API クライアントの `base_url` を差し替えるだけ**で Muse が LLM バックエンドになります。

姉妹プロジェクト [gemini-web-to-api](https://github.com/sovit79/gemini-web-to-api)(ポート 4981)と**同じ構成・同じ仕様**なので、
2 つを並べて動かし、モデル名で切り替える運用ができます。

- **OpenAI 互換** — `/v1/models`、`/v1/chat/completions`、`stream`、`tools`(JSON `tool_calls`)、`/health`
- **SSE ストリーミング** — `data: {...}` のデルタ → `data: [DONE]`(chunked)
- **プロンプトベースのツールブリッジ** — OpenAI の `tools` スキーマをプロンプトに落とし、モデルが返す `json` フェンス 1 個を OpenAI `tool_calls` に変換
- **直列ワーカー** — ページ操作は単一ワーカースレッドで 1 件ずつ。同時リクエストはキューで順番に処理
- **自動クリーンアップ** — 応答を取得した直後にブリッジが作ったスレッドを削除(チャット一覧に残らない)
- **セッション維持** — Chromium が落ちても次のリクエストで再起動。プロファイルが残るので再ログイン不要

## アーキテクチャ

<p align="center"><img src="docs/images/architecture.png" alt="構成: OpenAI API クライアント → Python Playwright ブリッジサーバー(4982・直列キュー) → 専用 Chromium(CDP 9223)の muse.ai Web アプリ。応答は JSON で返る" width="100%"/></p>

```
OpenAI API クライアント        ブリッジ(本リポジトリ)              専用 Chromium
────────────────────          ────────────────────              ──────────────
POST /v1/chat/completions ──► server.py :4982(直列キュー)
                                   │ CDP :9223 で操作
                                   └──────────────────────────► muse.ai Web アプリ(ログイン済み)
                               ◄──── DOM から応答テキストを取得 ◄─┘
JSON / SSE 応答  ◄────────────────┘
```

図の *Auto-Cleanup* は、応答後に**一時スレッドを削除する**ことを指します。ログインセッションを保つため
**Chromium プロセス自体は動かし続けます**(プロファイルが残っていれば次のリクエストに再ログインは不要です)。

## なぜブラウザを包むのか

Muse の Web クライアントは `wss://hatch.metaaivm.com/v1/noise`(**Noise_XX**)で会話し、
`/api/hatch/token` のような HTTP パスはクッキーがあっても `Forbidden` を返します。暗号化フレームを実装し直す代わりに、
**ログイン済みの実 Web アプリ**を専用 Chromium で動かし、DOM から応答を読みます。Muse 側のプロトコル変更は
「セレクタが動いたか」程度の問題に縮みます。

## 構成要素

| パス | 役割 |
| --- | --- |
| `server.py` | OpenAI 互換 HTTP サーバー(ポート 4982)。ページ操作は単一ワーカースレッドで直列実行 |
| `muse_client.py` | CDP(9223)で接続し、入力欄への送信・応答収集・スレッド削除 |
| `launch.sh` | 専用 Chromium(`--user-data-dir=profile`、`--remote-debugging-port=9223`)を起動 |
| `run.sh` | Chromium を確認して `venv/bin/python server.py` を実行(systemd `ExecStart`) |
| `drv.py` | 開発用ドライバ(ページを開く・スクリーンショット・1 回の問い合わせ) |
| `cleanup.py` | 残ったブリッジスレッドをまとめて削除 |
| `smoke.sh` | モデル一覧・テキスト・tool_calls の 3 点チェック |
| `profile/` | muse.ai のログインセッションを含む Chromium プロファイル |
| `.cookies.json` | ログイン直後に書き出したクッキー(0600)。値はログや報告に出さない |
| `venv/` | uv で作った 3.13 仮想環境(playwright 1.65.2) |
| `tools/` | ブリッジを作りながら `drv.py` で 1 段ずつ実行した記録(`s1.py`〜`s24.py`) |

## 必要なもの

- Linux(systemd `--user` が使えるデスクトップ/サーバー推奨)、Python 3.13
- Playwright が取得する Chromium(`playwright install chromium`)
- muse.ai に**人が一度ログインしたプロファイル** — ブリッジがログイン画面を通してくれるわけではありません

## インストール

```bash
git clone https://github.com/sovit79/muse-web-to-api.git
cd muse-web-to-api

# 仮想環境 + playwright
python3 -m venv venv
./venv/bin/pip install --upgrade pip playwright
./venv/bin/playwright install chromium

# 専用 Chromium(CDP 9223)を起動してからサーバーを起動
bash launch.sh
./venv/bin/python server.py
```

初回だけ、Chromium を開いた状態で `https://muse.ai/` にログインします(下記 *再ログイン*)。セッションは `profile/` に残るので、
以後はリクエストだけで動きます。

## サービスとして動かす(systemd --user)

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

- enable しておけば起動時に自動で立ち上がります(`Restart=always`)。
- Chromium が落ちても次のリクエストで `launch.sh` が再起動します(プロファイルがあるので再ログイン不要)。
- `KillMode=process` により、サービスの再起動で Chromium は終了しません。

## API

### GET /v1/models

```json
{"object":"list","data":[{"id":"muse","object":"model","owned_by":"meta-muse"},{"id":"muse-agent","object":"model","owned_by":"meta-muse"}]}
```

一覧は `MUSE_MODELS` で変更できます(既定 `muse,muse-agent`)。モデル名はルーティングには使われず、応答の `model` に
そのまま返ります — Muse Web アプリは 1 アカウント・1 セッションだからです。

### POST /v1/chat/completions

```bash
curl -s http://127.0.0.1:4982/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"muse","messages":[{"role":"user","content":"OK とだけ答えて"}]}'
```

- `stream: true` で SSE(`data: {...}` / `data: [DONE]`、`Transfer-Encoding: chunked`)。最初に `role`、次に `content` デルタ、最後に `finish_reason` と `[DONE]`。
- `usage` は**文字数/4 の推定値**です(Muse は使用量を返しません)。
- `MUSE_BRIDGE_KEY` を設定すると、`Authorization: Bearer <KEY>` のないリクエストは `401` になります。

### tools(関数呼び出し)

`tools` を渡すと**プロンプトベースのツールモード**になります。モデルが `json` フェンスの中に

```json
{"tool_calls":[{"name":"...","arguments":{...}}]}
```

または `{"content":"..."}` を 1 つ書くと、パーサーが OpenAI の `tool_calls` に変換します。

- `tool_choice: "required"` — 最初の応答にツール呼び出しがなければ 1 回だけ再要求
- `tool_choice: {"type":"function","function":{"name":"…"}}` — その関数名を強制
- `tool_choice: "none"` — ツールスキーマをプロンプトから外し、通常のテキスト応答
- `response_format: {"type":"json_object"}` — ツール呼び出しがない場合に `content` を JSON オブジェクトで受け取る
- **ツールを実行するのはクライアント側**です。ブリッジは意図(`tool_calls`)だけを返し、結果を `role: "tool"` で
  送り返すと次のターンが続きます。

```python
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:4982/v1", api_key="not-needed")

tools = [{"type": "function", "function": {
    "name": "get_weather",
    "description": "Get current weather for a city",
    "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]},
}}]

r = client.chat.completions.create(model="muse",
    messages=[{"role": "user", "content": "ソウルの天気は?"}], tools=tools)
print(r.choices[0].message.tool_calls[0].function.name)  # get_weather
```

### GET /health

```json
{"ok":true,"busy":false,"queue":0,"service":"muse-web-to-api"}
```

`busy` はワーカーが処理中か、`queue` は待機中のリクエスト数。外形監視に使えます。

## リクエスト処理の流れ

1. `https://muse.ai/thread/new` へ移動し、空のサイドチャットを確保(過去の文脈なし。`NONE` 応答で確認済み)
2. 入力欄(`textarea[aria-label="Message"]`)にプロンプトを入れて Enter
3. 新しい `[data-message-id^="assistant-msg-"]` ノードのテキストをポーリングし、1.8 秒以上変化がなく生成表示が消えたら完了と判定
4. 応答を取得したら**そのスレッドを削除**(アプリが `aria-current="page"` を付けた行だけ。メインチャットや WhatsApp は触らない)
   → ユーザーのチャット一覧にブリッジのプロンプトが残らない
5. 応答を OpenAI 形式(JSON または SSE)で返す

所要時間の目安はページ移動 1.5〜2 秒 + 生成 2〜30 秒。同時リクエストはキューで順番に処理されます。

## 環境変数

| 変数 | 既定 | 説明 |
| --- | --- | --- |
| `MUSE_PORT` | 4982 | listen ポート |
| `MUSE_HOST` | 127.0.0.1 | バインド先 |
| `MUSE_BRIDGE_KEY` | (なし) | 設定すると `Authorization: Bearer KEY` を要求 |
| `MUSE_TIMEOUT` | 240 | 応答全体の待ち時間(秒) |
| `MUSE_FIRST_TIMEOUT` | 180 | 最初の応答ノードまでの待ち時間(秒) |
| `MUSE_QUIET` | 1.8 | この秒数だけ応答が静かなら完了と判定 |
| `MUSE_KEEP_THREADS` | 0 | 1 ならスレッドを削除せず残す |
| `MUSE_MODELS` | muse,muse-agent | `/v1/models` の一覧 |

配置場所を変えるときの変数は下記 *別のマシンで動かす* にまとめました。

## 実測(2026-12-14)

- `GET /v1/models`: 200
- テキスト: `"OK라고만 답해"` → `"OK"`(ページ移動込みで約 8 秒)
- tool_calls: `"서울 날씨 알려줘"` + `get_weather` → `tool_calls` `get_weather {"city":"서울"}`(約 8 秒)。
  ツール結果を入れた後続ターン → `"서울은 현재 맑고, 기온은 2°C입니다."`
- ストリーム: role → content デルタ 6 個 → stop → `[DONE]`(長い応答で 10 秒)
- 同時 2 リクエスト: 直列処理で両方正常応答(15.6 秒)

## 注意点・制限

- **エージェントアプリです。** Muse はツール・VM・接続アカウントを持つエージェントなので、長いプロンプトや指示形の
  プロンプトでは自分で行動しようとすることがあります。ブリッジは冒頭に「ツール・ブラウザ・アカウントを使わず
  テキストだけで答えよ」というルールを入れますが、重要な作業では Muse 側の承認通知を確認してください。
- **遅いです。** ページ移動 1.5〜2 秒 + 生成 2〜30 秒。Gemini ブリッジより遅く、同時実行は 1 件です。
- **セッション切れは 502。** `textarea` がないときは `502 upstream_error` を返します。再ログインは下記の手順。
- **ヘッドレス専用ではありません。** ログインには実際の画面が必要です。ログイン後は `--headless=new` で動かせます。
- **Muse が自動でスレッドを作ります。** 新しいスレッドごとに "Generate a chat session title" スレッドができ、
  アプリからは削除できません。(`MUSE_KEEP_THREADS` を設定しない限り、質問スレッド自体は応答直後に削除されます。)
- **トークン数は推定値です。** `usage` は文字数/4。
- **規約とクォータは利用者の責任です。** Muse アカウントの利用条件と使用量上限を確認し、自動化でアカウント停止に
  ならないよう呼び出し頻度を調整してください。ブリッジは外部にデータを送りません(ローカルプロセス間の通信のみ)が、
  最終的にプロンプトは Muse Web アプリに渡ります。

## セキュリティとプライバシー

- サーバーは既定で `127.0.0.1` にのみバインドします。外部に公開する場合は `MUSE_BRIDGE_KEY` を**必ず**設定してください。
- ログインセッション(`profile/`、`.cookies.json`)は `.gitignore` に含まれ、リポジトリには入りません。`.cookies.json` は `0600`。
- クッキーの値はログに出力せず、プロンプトと応答はディスクに保存しません。
- リモートで使う場合は SSH トンネル(`ssh -L 4982:127.0.0.1:4982 …`)を推奨します。

## 別のマシンで動かす

スクリプトの既定値は開発マシン(`/home/sovit/muse-web-to-api`)向けです。別の場所に置く場合は次を上書きします。

| 変数 | 使う場所 | 既定 |
| --- | --- | --- |
| `MUSE_DIR` | `launch.sh`, `run.sh` | スクリプトのあるディレクトリ |
| `MUSE_CHROME` | `launch.sh` | `$HOME/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome` |
| `MUSE_PYTHON` | `run.sh` | `<repo>/venv/bin/python` |
| `MUSE_SHOTS` | `drv.py` | `<repo>/shots` |
| `MUSE_CDP` | `muse_client.py` | `http://127.0.0.1:9223` |

`tools/s1.py`〜`s24.py` はブリッジを作る過程で `drv.py` から 1 段ずつ実行した記録です。`sys.path` が開発マシンの
パスに固定されているので、他の場所で使うならその 1 行だけ直してください。

## 再ログイン(セッション切れ)

1. `bash launch.sh`(Chromium 9223)
2. `venv/bin/python - <<'PY'` で `https://muse.ai/` を開き、`input[placeholder="Mobile number or email"]` に
   Muse アカウントのメールを入力 → `button[type=submit]`
3. そのメールに届く 6 桁コードを入力(入力後は自動送信)。Gmail なら
   `gog --readonly gmail search --account MUSE_EMAIL "muse OR meta newer_than:1h" --max 5`
4. アカウント選択画面でプロンプトを回すアカウントを選ぶ
5. `ctx.cookies()` を `<repo>/.cookies.json`(0600)へ保存

## 姉妹プロジェクト

| リポジトリ | 対象 | ポート |
| --- | --- | --- |
| [gemini-web-to-api](https://github.com/sovit79/gemini-web-to-api) | Google Gemini Web アプリ | 4981 |
| **muse-web-to-api**(本リポジトリ) | Meta Muse(muse.ai)Web アプリ | 4982 |

## ライセンス

MIT — [LICENSE](LICENSE) を参照。
