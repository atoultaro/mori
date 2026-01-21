# Mori Conversational Companion

Config-driven text/voice companion with two voice variants:
- `modular`: WAV upload → OpenAI Audio API (Whisper STT + LLM + TTS) → WAV reply.
- `realtime_tool`: WAV upload → OpenAI Realtime WS (PCM16) → WAV-wrapped reply.

## Setup
```bash
python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e '.[dev]'
```

Env (.env or export):
```
OPENAI_API_KEY=sk-...
# Optional:
# OPENAI_MODEL=gpt-4o-mini
# OPENAI_TTS_MODEL=gpt-4o-mini-tts
# OPENAI_TTS_VOICE=alloy
# OPENAI_REALTIME_MODEL=gpt-4o-realtime-preview-2024-12-17
# OPENAI_REALTIME_INPUT_SAMPLE_RATE=24000
# OPENAI_REALTIME_INPUT_FORMAT=wav
```

## Run
```bash
uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```
Swagger UI: http://0.0.0.0:8000/docs (root redirects there).

## REST endpoints
- `POST /chat` JSON `{ "message": "hello" }`
  - Headers: `X-Session-Id` (keep memory), `X-Variant` (`modular` default, `realtime_tool`), `X-Sample-Content` (true to log content).
- `POST /voice` multipart `file=@your.wav`
  - Headers: `X-Variant: modular|realtime_tool`, `X-Session-Id`.
  - `modular`: returns WAV directly.
  - `realtime_tool`: returns WAV-wrapped PCM from Realtime.
- `GET /health`, `GET /metrics`
- WebSockets: `/ws` (text tokens), `/ws/voice` (base64 audio + ASR/LLM/TTS events).

## Curl examples
Text:
```bash
curl -X POST http://0.0.0.0:8000/chat \
  -H "Content-Type: application/json" \
  -H "X-Session-Id: s1" \
  -H "X-Variant: modular" \
  -d '{"message":"Hello"}'
```

Voice (modular):
```bash
curl -X POST http://0.0.0.0:8000/voice \
  -H "X-Session-Id: s1" \
  -H "X-Variant: modular" \
  -F "file=@/path/to/audio.wav" \
  --output reply.wav
```

Voice (Realtime):
```bash
curl -X POST http://0.0.0.0:8000/voice \
  -H "X-Session-Id: s1" \
  -H "X-Variant: realtime_tool" \
  -F "file=@/path/to/audio.wav" \
  --output reply.wav
```

## Debugging with Swagger
- Open http://0.0.0.0:8000/docs.
- Use `/chat` with headers (click “Authorize” to add headers per call).
- For `/voice`, upload a WAV, set `X-Variant`, `X-Session-Id`. Swagger won’t play audio; download/save the response to listen.

## Notes
- Session memory: use consistent `X-Session-Id` to preserve context.
- Observability: `/metrics` for Prometheus; JSON logs include variant/session/request.
- Realtime returns PCM16; the server wraps it into WAV before responding.
