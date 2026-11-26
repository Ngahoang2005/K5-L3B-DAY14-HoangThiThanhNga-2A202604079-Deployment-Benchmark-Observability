# Screenshots

## Part 7 — Benchmark & Observability (captured 2026-11-26)

- `grafana-dashboard.png` — Grafana "Day 14 — AI Agent Overview" under Locust load (30 users).
- `jaeger-slow-trace.png` — slowest trace `84ab0905…` (1725 ms total, LLM span 1654.7 ms).
- `jaeger-error-trace.png` — failed trace `e2dc9513…` (503) with the `exception` event expanded.
- `prometheus-alert-firing.png` — `AgentHighErrorRate` and `LLMCostBurnRateHigh` firing together.

## Part 3 / 6 — Render deployment

- `running.png` — `/health` on the public Render URL returns `{"status":"ok"}`.
- `dashboard.png`, `test.png` — Render dashboard (Live) and the four smoke-test results. Do not include a visible API key, access token, or other secret.
