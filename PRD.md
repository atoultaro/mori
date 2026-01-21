# Mori Conversational Companion – PRD

## 1) Summary and Objectives
- Build a curious, family-safe companion character (“Mori”) that converses via voice and text with low perceived latency.
- Month 1 deliverable: text-first experience with configurable personality and safety; fast path to add streaming ASR/TTS.
- Must be cloud-deployable (Docker → Cloud Run or K8s) with first-class observability (Loki + Prometheus + Grafana).

## 2) Users and Use Cases
- Primary users: kids and families interacting with a playful, curious guide.
- Use cases: ask/answer about nature/wildlife; light exploration questions; safe redirections when topics are sensitive.
- Non-goals: adult content, medical/legal advice, violent topics, broad general-purpose assistant.

## 3) Guiding Principles
- Safety first, in-character: refusals are gentle and redirective, never corporate-policy tone.
- Config-driven behavior: personality, safety, latency, and redirections live in config, not code.
- Latency-aware UX: stream early and often; partials from ASR, streaming LLM/TTS; “thinking” cues if silence exceeds budget.
- Testable and observable: unit tests for policy/emotion/orchestration; metrics and logs for each stage.

## 4) Functional Requirements
- Text interaction (MVP):
  - Streaming LLM responses with config-derived system prompt (tone, knowledge posture, safety handling).
  - Retrieval hook (stub initially) for memory/context; pluggable vector store later.
  - Safety policy engine: category detection, refusal + redirect templates, banned phrases removal.
  - Emotion heuristics: single acknowledgement per turn (frustration, boredom, excitement, curiosity).
  - Latency hints: “thinking” phrase if first token exceeds threshold.
- Voice path (planned):
  - Ingest streaming ASR partials (fast vendor API; e.g., Deepgram/AssemblyAI/Rev AI/Transcribe/GCP STT).
  - Stream generation to TTS (e.g., ElevenLabs/Polly/Edge) with chunked playback.
  - Hybrid option: fast ASR partials + higher-quality finalization (Whisper) if needed.
- Config management:
  - Single canonical YAML (`configs/mori.yaml`) defining character, tone, safety categories/actions/templates, latency thresholds.
  - Hot-swappable configs for A/B or localization (no code change).
- Demos:
  - Text chat demo (streaming).
  - Safety demo (blocked vs allowed).
  - Latency feel demo (thinking phrase).
  - Config swap demo (shows changed redirects).
  - Voice path demos: (a) OpenAI Voice end-to-end pipeline for turn detection/barge-in; (b) modular ASR+LLM+TTS pipeline for comparison.

## 5) Non-Functional Requirements
- Latency targets (initial, desktop broadband):
  - ASR partials: <200 ms to first partial (with vendor streaming).
  - LLM first token: <800 ms (MVP stub), stretch <400 ms with real provider/spec decoding.
  - TTS first audio: <500 ms after text chunk available.
  - End-to-end perceived response start (voice): <1.2 s; text: <800 ms.
- Availability: target 99.5% for MVP; graceful degradation (fallback prompts, cached responses, retries).
- Privacy/safety: no persistent storage of raw child audio/text without consent; redact logs; secrets in env/Secret Manager/K8s Secrets.
- Scalability: Cloud Run/K8s horizontal scaling; stateless app + external stores (vector DB/cache) when added.
- Compliance/Privacy: COPPA mindset; no persistent storage of raw child audio/text without consent; redact PII in logs; retention windows defined per data type; explicit consent/opt-in for recordings; configurable data residency.

## 6) Observability and Operations
- Logging: structured JSON with request_id/session_id/user_agent/latency per stage; ship to Loki. Include variant tag (`variant=modular` or `variant=realtime_tool`) for A/B.
- Metrics (Prometheus):
  - asr_first_partial_ms, tts_first_audio_ms, llm_first_token_ms, end_to_end_first_byte_ms.
  - cache_hit_rate (when retrieval added), refusal_rate by category, asr/tts error rates, token usage, cost per request (if available), barge_in_success_rate.
  - variant label on all metrics.
- Tracing: OpenTelemetry spans for ASR, retrieval, LLM, TTS, safety, tool calls; export to Tempo/OTel collector.
- Dashboards (Grafana): latency by stage, refusal reasons, vendor errors, cost per 1k interactions, concurrency, saturation; split by variant.
- Alerts: high refusal spike, ASR/TTS error rate > threshold, p95 latency regression, cost anomalies.

## 7) Architecture (MVP)
- Client (CLI/demo UI) → Orchestrator.
- Orchestrator stages: safety → emotion ack → retrieval → LLM stream → (planned) TTS stream.
- Config drives system prompt and safety/refusal copy; no hardcoded responses.
- Pluggable providers: LLM, retrieval, ASR, TTS swapped via interfaces/env config.

## 8) Deployment
- Packaging: `pyproject.toml` for deps; `pip install -e .[dev]`.
- Container: slim Python base, non-root user, copy code + configs, run app server (FastAPI/uvicorn or CLI demos).
- Cloud Run: set concurrency, min instances for warm starts, attach Secret Manager for keys; optional Redis/mem cache.
- K8s: Deployment + HPA, Service/Ingress, ConfigMap for non-secrets, Secrets for keys, PodDisruptionBudget.

## 9) Validation and Testing
- Unit tests: policy triggers, personality sanitization, emotion detection, latency config presence, orchestrator safe vs unsafe.
- Integration (when providers wired): stubbed ASR partials → orchestrator → TTS sink; LLM streaming happy/timeout cases.
- Manual demos: text chat, safety redirect, latency feel, config swap.
- Load/perf: basic soak at target concurrency/QPS; barge-in/turn-detection tests; noisy audio/accents for ASR; TTS playback under interruption.

## 10) Risks and Mitigations
- ASR latency/quality variance: choose fast streaming vendor; fallback to smaller local model; hybrid finalization.
- Safety gaps: expand policy beyond keywords with provider moderation; log and review refusal reasons; rate-limit redirections.
- Cost blowups: track per-request cost; caching; model tier fallbacks.
- Brand/safety tone drift: enforce banned phrases; config review before deploy; localization review for new markets.

## 11) Open Questions
- Which ASR/TTS vendors for v1 (cost/region constraints)?
- Do we need offline/on-device mode for some platforms?
- Which vector store for memory (pgvector/FAISS/Pinecone) and when to introduce it?
- Do we need live emotions from audio prosody, or are heuristics enough for MVP?
- Target languages beyond English in v1?
- How long to retain conversation logs; what sampling rate for raw text; do we need user-level opt-outs?

## 12) Compliance and Privacy
- COPPA posture: design for children; avoid storing raw audio unless explicitly consented; default to transient processing.
- Data minimization: redact PII from logs; configurable retention per data type; no long-term child identifiers.
- Consent and transparency: clear opt-in for recording; parental control for data deletion/retention; publish privacy summary.
- Storage and residency: configure per-region storage; avoid mixing markets; encrypt in transit/at rest; secrets via cloud manager.
- Event log policy: default to structured events with redacted/summarized content; allow sampling of raw text; retention configured per environment.

## 12) Compliance and Privacy
- COPPA posture: design for children; avoid storing raw audio unless explicitly consented; default to transient processing.
- Data minimization: redact PII from logs; configurable retention per data type; no long-term child identifiers.
- Consent and transparency: clear opt-in for recording; parental control for data deletion/retention; publish privacy summary.
- Storage and residency: configure per-region storage; avoid mixing markets; encrypt in transit/at rest; secrets via cloud manager.

## 13) Success Metrics and Quality Targets
- Product KPIs: session count/day, repeat sessions/week, avg session length, user satisfaction proxy (thumbs/emoji), refusal rate (should be low but meaningful).
- Quality: WER p50/p95; barge-in success rate; LLM/TTS/ASR p95 latencies; safety false negative rate (target near 0), false positive rate (kept tolerable for UX).
- Cost: $/1k interactions; token/audio seconds per interaction; cache hit rate once retrieval added.
- A/B view: report all above by variant to inform routing decisions.

## 14) Failure Handling and Fallbacks
- Vendor timeouts: ASR/LLM/TTS timeouts trigger retries then fallback prompt; degrade to text-only if TTS fails; degrade to canned responses if LLM fails.
- Barge-in/interruption: stop TTS playback on user speech; confirm turn; resume new response.
- Outages: provider routing with primary/secondary; circuit breakers; health checks.
- User messaging: friendly “I had a hiccup, let’s try again” in-character.

## 15) API and Interfaces
- External interface: WebSocket or gRPC for streaming audio/text; HTTP fallback for text-only.
- Message schema: includes request_id/session_id/user_id (pseudonymous), locale, device info, end-of-turn flag, interrupt flag, partial transcripts.
- Turn detection: client can signal end-of-turn; server supports barge-in/interrupt messages to stop TTS.

## 16) Safety Evaluation Plan
- Pre-deploy harness: prompt-injection, jailbreak, profanity, self-harm, violence tests; acceptance thresholds defined.
- Multi-stage moderation: ASR text → LLM output → pre-TTS; log refusal reasons; periodic red-team tests.
- Localization: review safety templates per locale before launch.

## 17) Retrieval/Memory Roadmap
- Phase 1: no persistent memory; ephemeral context only.
- Phase 2: vector store (pgvector/FAISS/Pinecone) with summary-based recall; data minimization and TTLs.
- Eviction: time-based + size-based; redact PII before indexing; per-user scoped indices if needed.

## 18) Vendor Strategy (Voice/LLM/TTS)
- Dual-path: OpenAI Voice for rapid demo (turn detection/barge-in) and modular ASR+LLM+TTS for flexibility.
- Selection criteria: latency, WER, cost ceilings, region availability, data usage terms.
- Switchability: feature flags/config to swap providers without code change; fallback routing.
- A/B routing: configurable percentage or header-based selection between modular and Realtime tool-call variants; consistent telemetry.
- Current voice integration: modular path (OpenAI Audio API, WAV upload → WAV reply) and Realtime path (WS + PCM with WAV-wrapping on response); `X-Variant: modular` or `X-Variant: realtime_tool`.

## 19) Security and Access
- Authn/z: API keys or OAuth/JWT for clients; rate limits and quotas per client.
- Secrets: stored in Secret Manager/K8s Secrets; rotation policy.
- Least privilege: scoped cloud roles; no broad wildcard IAM.
- Transport security: TLS everywhere; signed URLs for media if used.

## 20) Ops and Runbooks
- SLOs/error budgets: e.g., 99.5% availability, p95 latency targets; define burn alerts.
- Incident playbooks: high latency, refusal spike, safety incident, vendor outage, cost spike.
- On-call basics: paging rules, escalation, post-incident review.

## 21) Testing and Performance
- Load tests: target concurrency/QPS representative of launch; soak tests for stability.
- Audio edge cases: noise, accents, child speech; barge-in under heavy noise.
- TTS playback: interruption handling, buffering, dropout behavior.

## 22) Accessibility and Locales
- Text fallback/captions for voice interactions.
- Voice selection: kid-safe, non-threatening; multiple locales as roadmap item.
- Language coverage: English v1; roadmap for additional languages and localized safety copy.

## 23) Logging/Telemetry Schema (initial)
- Event log fields: request_id, session_id (pseudonymous), turn, variant, speaker, ts_start/ts_end, stage_latencies, safety_category, refused, asr_confidence, llm_model, tts_voice, retrieval_used, kb_doc_ids (hashed), error_code.
- Redaction: remove PII and sensitive strings before logging; allow sampling of full text via config; retention windows per env.
- Correlation: include trace_id/span_id in logs; metrics labeled with variant and key dimensions.

## 24) Voice Variants Summary
- Modular: WAV upload (Whisper STT + LLM + TTS), returns WAV; header `X-Variant: modular`.
- Realtime: WAV upload converted to PCM16 → OpenAI Realtime WS → PCM wrapped into WAV on response; header `X-Variant: realtime_tool`; requires `OPENAI_API_KEY`, sample rate env (`OPENAI_REALTIME_INPUT_SAMPLE_RATE`, default 24000).
