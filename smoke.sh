#!/bin/bash
# Smoke test for the Muse bridge on 127.0.0.1:4982.
set -u
B=http://127.0.0.1:4982
echo "== models"
curl -s -m 10 "$B/v1/models"; echo
echo "== text"
time curl -s -m 120 "$B/v1/chat/completions" -H 'Content-Type: application/json' \
  -d '{"model":"muse","messages":[{"role":"user","content":"OK라고만 답해. 다른 말은 하지 마."}]}'; echo
echo "== tool_calls"
time curl -s -m 120 "$B/v1/chat/completions" -H 'Content-Type: application/json' \
  -d '{"model":"muse","messages":[{"role":"user","content":"서울 날씨 알려줘"}],"tools":[{"type":"function","function":{"name":"get_weather","description":"Get current weather for a city","parameters":{"type":"object","properties":{"city":{"type":"string"}},"required":["city"]}}}]}'; echo
