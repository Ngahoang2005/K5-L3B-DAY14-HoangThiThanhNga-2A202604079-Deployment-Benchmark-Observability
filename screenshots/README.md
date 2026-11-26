# Screenshots

## Part 7 — Benchmark & Observability (captured 2026-11-26)

- `grafana-dashboard.png` — Grafana "Day 14 — AI Agent Overview" under Locust load (30 users).
- `jaeger-slow-trace.png` — slow trace (1.8 s, LLM span 1.7 s) during `MOCK_SLOW_RATE=0.3`.
- `jaeger-error-trace.png` — failed trace (503 from mock LLM) during `MOCK_ERROR_RATE=0.2`.
- `prometheus-alert-firing.png` — `AgentHighErrorRate` and `LLMCostBurnRateHigh` firing together.

## Part 3 / 6 — Render deployment

- `running.png` — `/health` on the public Render URL returns `{"status":"ok"}`.
- `dashboard.png`, `test.png` — Render dashboard (Live) and the four smoke-test results. Do not include a visible API key, access token, or other secret.
