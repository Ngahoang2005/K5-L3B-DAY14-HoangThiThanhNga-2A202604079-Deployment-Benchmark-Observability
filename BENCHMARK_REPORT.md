# Benchmark & Observability Report — Day 14

**Họ tên:** Hoàng Thị Thanh Nga — 2A202604079  
**Ngày chạy:** 2026-11-26  
**Môi trường:** Windows, PowerShell, Python 3.11, virtualenv `.venv`; local benchmark agents bound to ports 18081/18082 (ports 8001/8002 were already intercepted by another local listener).

---

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng này |
|---|---|---|
| p95 latency `/ask` | ≤ 500 ms | Giới hạn thời gian chờ của phần lớn request; p95/p99 cho thấy tail latency mà trung bình che khuất. |
| Error rate `/ask` | ≤ 2% | Cho phép lỗi mock ngẫu nhiên nhỏ, đồng thời phát hiện khi hệ thống không ổn định. |
| Accuracy trên golden dataset | ≥ 80% | Quality gate tối thiểu của lab; bản sửa cuối đạt 100%. |

## 2. Benchmark hiệu năng (develop, `load_test.py`)

### 2.1 Concurrency vs latency (agent v2)

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---:|---:|---:|---:|---:|---:|---|
| 1 | 4.12 | 204.0 | 240.1 | 1701.2 | 1.33% | PASS |
| 10 | 33.18 | 200.2 | 261.2 | 1707.7 | 1.33% | PASS |
| 50 | 40.55 | 375.6 | 3991.7 | 5316.9 | 0.67% | FAIL (p95) |
| 100 | 38.75 | 1286.7 | 5882.2 | 6356.8 | 0.00% | FAIL (p95) |

Các số lấy từ `develop/reports/load_v2_c*.json`. RPS tăng mạnh từ concurrency 1 lên 10, tăng chậm hơn ở 50 rồi giảm ở 100; không tăng tuyến tính. Ở 50/100, latency tăng cao và p95 vượt 500 ms, cho thấy máy local/mock đã bão hoà ở tải cao. Error rate của các lần này vẫn trong SLO.

### 2.2 Tail latency

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---:|---:|---:|---:|
| 0 | 206.3 | 257.3 | 277.9 |
| 0.03 (mặc định) | 233.1 | 265.0 | 1729.5 |
| 0.1 | 343.0 | 1695.8 | 1731.0 |

Khi slow rate là 3%, p99 nhảy lên khoảng 1.73 giây trong khi p95 còn thấp hơn nhiều. Khi 10% request chậm, p95 cũng bắt đầu rơi vào nhóm request chậm. Vì vậy average không thể hiện rõ trải nghiệm của nhóm người dùng phải chờ lâu; nên đặt SLO theo percentile.

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

| Chỉ số | Agent v1 | Agent v2 | Agent v2 sau khi sửa KB |
|---|---:|---:|---:|
| Accuracy | 4.3% (1/23) | 91.3% (21/23) | 100% (23/23) |
| Avg tokens / câu | 57.0 | 109.1 | 116.1 |
| Tổng cost (USD) | $0.000403 | $0.000762 | $0.000811 |
| Cost / câu đúng (USD) | $0.00040335 | $0.00003627 | $0.00003528 |
| Quality gate | FAIL | PASS | PASS |

Eval v1 không đạt ngưỡng accuracy 80%, nhưng được giữ làm baseline để so sánh. Agent v2 ban đầu không đạt 2 câu; sau khi thêm tài liệu vào `utils/mock_llm.py`, bản v2 cuối đạt quality gate 100% với baseline `eval_v2.json` và không có regression.

| ID | Keyword bị thiếu | Đã bổ sung vào knowledge base |
|---|---|---|
| `security-02` | `token`, `hết hạn`, `chữ ký` | Giải thích JWT là token có chữ ký và hạn dùng, so sánh với API key tĩnh. |
| `scaling-03` | `cpu`, `memory`, `custom metrics` | Mô tả các chỉ số Kubernetes HPA có thể dùng để scale. |

V2 tốn token và tổng chi phí cao hơn v1 do retrieval đưa thêm context, nhưng cost trên mỗi câu trả lời đúng giảm từ khoảng $0.000403 xuống $0.000035. So sánh này phản ánh chất lượng tốt hơn trên chính golden dataset của lab, không đảm bảo mọi câu hỏi thực tế đều đúng.

### CI quality gate

GitHub Actions có thể chạy agent/eval rồi gọi `python eval/run_eval.py --min-accuracy 1.0 --baseline reports/eval_v2.json --out reports/eval_ci.json`. Script trả exit code `1` nếu accuracy thấp hơn ngưỡng hoặc có regression; step đó làm job thất bại và chặn merge theo branch protection. Job phải khởi động agent trước khi chạy lệnh eval.

## 4. Observability stack (production)

Stack chạy bằng `docker compose up --build -d` trong `06-lab-complete/benchmark-observability/production/` (2 agent + Nginx + Prometheus + Grafana + Jaeger + Locust). Trên máy này cổng 3000 đã bị một dự án khác chiếm, nên Grafana được map sang `localhost:3001` bằng một file override tạm (không sửa `docker-compose.yml`). Unit test alert `promtool test rules alert_rules_test.yml` → `SUCCESS`.

Sửa lỗi khởi động: agent ban đầu restart liên tục với `ModuleNotFoundError: No module named 'uvicorn'`. Nguyên nhân là user `agent` có home `/app` (`useradd -d /app`), nên Python tìm package `--user` ở `/app/.local`, trong khi package được copy vào `/home/agent/.local`. Đã thêm `ENV PYTHONUSERBASE=/home/agent/.local` vào `production/Dockerfile`; sau đó cả 2 agent `healthy`, `X-Served-By` luân phiên giữa 2 instance, `/metrics` qua Nginx trả 404.

### 4.1 Screenshot

- [x] Grafana dashboard khi có tải (Locust 30 user): [screenshots/grafana-dashboard.png](screenshots/grafana-dashboard.png)
- [x] Trace chậm trong Jaeger (mở sẵn span `chat mock-llm-small`): [screenshots/jaeger-slow-trace.png](screenshots/jaeger-slow-trace.png)
- [x] Trace lỗi trong Jaeger (thấy event `exception`): [screenshots/jaeger-error-trace.png](screenshots/jaeger-error-trace.png)
- [x] Prometheus Alerts có 2 alert firing (`AgentHighErrorRate`, `LLMCostBurnRateHigh`): [screenshots/prometheus-alert-firing.png](screenshots/prometheus-alert-firing.png)

**Đọc dashboard** (ảnh `grafana-dashboard.png`, 30 user, agent v2, 2 instance): Traffic 7.1 req/s, Error rate 1.31% (lỗi 503 ngẫu nhiên của mock LLM, dưới ngưỡng alert 5%), Latency p95 297.82 ms (dưới SLO 1 s của alert), Instances up = 2. Panel "Requests/s theo instance" có 2 đường gần trùng nhau, tức Nginx chia đều tải cho 2 instance; bảng "Phiên bản đang chạy" ghi `mock-llm-small`, `v2`, 2 instance.

### 4.2 Thí nghiệm phá hệ thống

Locust chạy nền 30 user suốt các thí nghiệm. Thời gian đo từ lúc chạy lệnh đổi cấu hình đến lúc Prometheus API (`/api/v1/alerts`) báo `firing`, poll mỗi 5 giây.

| # | Thay đổi | Alert firing | Thời gian tới alert | Panel |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` | `AgentHighErrorRate` | 91 s (pending sau 32 s, `for: 1m`) | Error rate đỏ; LLM calls `error` tăng; trace 503 trong Jaeger |
| B | `MOCK_SLOW_RATE=0.3` | `AgentHighLatencyP95` | 145 s (pending sau 26 s, `for: 2m`) | p95/p99 vượt 1 s, avg tăng ít hơn |
| C | `LLM_MODEL=mock-llm-large` | `LLMCostBurnRateHigh` | 150 s (pending sau 32 s, `for: 2m`) | Cost burn rate (1m) tăng từ $1.50/giờ lên $33.82/giờ |
| D | `docker pause production-agent-1` | `AgentInstanceDown` | 44 s (`for: 30s`) | Instances up giảm từ 2 xuống 1 |
| E | `AGENT_VERSION=v1` | Không có alert mới | — | `agent_info` đổi sang `v1`; tokens/s giảm từ 1358 input + 723 output xuống 670 input + 365 output |

Ghi chú: `LLMCostBurnRateHigh` cũng đã firing ngay sau benchmark scaling 100 user (tải cao hơn làm tốc độ chi tiêu vượt $2/giờ); trước thí nghiệm C, burn rate ở 30 user là $1.50/giờ, dưới ngưỡng. Thời gian tới alert ≈ thời gian để cửa sổ `rate()` phản ánh thay đổi + thời gian `for` của rule.

Thí nghiệm E thay đổi chất lượng câu trả lời chứ không làm latency, traffic hay error metric xấu đi, nên không alert hạ tầng nào bắt được. Trong production cần chạy eval trên golden dataset như quality gate trước mỗi deploy và theo dõi feedback/đánh giá chất lượng sau deploy.

### 4.3 Debug bằng trace

Hai trace dưới đây lấy từ lần chạy lại stack (project `k5-day14-observability`, Locust 30 user, cấu hình mặc định). `trace_id` được tìm trong log JSON của agent (`docker compose -p k5-day14-observability logs agent`) rồi mở trong Jaeger.

**Trace chậm nhất**

- `trace_id`: `84ab0905ae6d4836084fac84de39ed08`
- Tổng thời gian: 1725.4 ms (Jaeger hiển thị 1.7 s)
- Span chiếm nhiều thời gian nhất: `chat mock-llm-small` — 1654.7 ms, ≈ 95.9% tổng thời gian. `agent.retrieve_context` chỉ 26.7 ms. Request chậm vì lời gọi LLM, không phải do code agent.
- Dòng log tương ứng:

```json
{"ts": "2026-11-26T15:14:17.889374+00:00", "level": "INFO", "service": "observable-agent", "instance": "5dac363f8283", "event": "llm_call", "trace_id": "84ab0905ae6d4836084fac84de39ed08", "span_id": "0d32f0acefa6c7b3", "request_id": "308f7721b5ca", "model": "mock-llm-small", "agent_version": "v2", "input_tokens": 74, "output_tokens": 37, "cost_usd": 3.3e-05, "llm_ms": 1654.7}
{"ts": "2026-11-26T15:14:17.890016+00:00", "level": "INFO", "service": "observable-agent", "instance": "5dac363f8283", "event": "http_request", "trace_id": "84ab0905ae6d4836084fac84de39ed08", "span_id": "0d32f0acefa6c7b3", "request_id": "308f7721b5ca", "method": "POST", "route": "/ask", "status": 200, "ms": 1725.4}
```

**Trace lỗi**

- `trace_id`: `e2dc951306f57041181ec05b82551cc1` — `POST /ask` trả 503 sau 117.1 ms (Jaeger: 118 ms).
- Span `chat mock-llm-small` (95.3 ms) có `error.type = upstream_unavailable` và event `exception` với `exception.message = Upstream LLM error: 503 Service Unavailable (mock)`.
- Dòng log tương ứng:

```json
{"ts": "2026-11-26T15:14:20.957273+00:00", "level": "INFO", "service": "observable-agent", "instance": "2b0bdb719387", "event": "llm_error", "trace_id": "e2dc951306f57041181ec05b82551cc1", "span_id": "da4017ab8abfa895", "request_id": "24c8bbdc1f66", "error": "Upstream LLM error: 503 Service Unavailable (mock)"}
{"ts": "2026-11-26T15:14:20.957882+00:00", "level": "INFO", "service": "observable-agent", "instance": "2b0bdb719387", "event": "http_request", "trace_id": "e2dc951306f57041181ec05b82551cc1", "span_id": "da4017ab8abfa895", "request_id": "24c8bbdc1f66", "method": "POST", "route": "/ask", "status": 503, "ms": 117.1}
```

### 4.4 Trả lời Exercise 7.4

Số đo từ Prometheus trong lúc chạy 30 user (cửa sổ 5 phút):

- **Khoảng cách avg ↔ p95:** avg `/ask` 238.5 ms, p95 295.8 ms, nhưng p99 khoảng 1.7 s. Khoảng 97% request mất ~200 ms, còn ~3% bị LLM chậm (`MOCK_SLOW_RATE=0.03`) mất ~1.7 s. Nhóm chậm nhỏ nên avg chỉ tăng vài chục ms, và p95 vẫn thấp vì nhóm chậm chưa tới 5%; p99 mới lộ ra tail. Vì vậy SLO và alert đặt theo percentile, không theo average.
- **Input token > output token:** tokens/s đo được: input 889.3, output 473.3 (≈ 1.9 lần). Agent v2 làm RAG: prompt gửi LLM gồm câu hỏi cộng tài liệu retrieve được, nên dài hơn câu trả lời. Thí nghiệm E xác nhận: chuyển sang v1 (không có context) thì input tokens/s giảm khoảng một nửa.
- **Vì sao `/metrics` bị chặn ở Nginx:** `curl localhost:8080/metrics` trả 404 vì `nginx.conf` có `location = /metrics` chặn đường này. Metrics để Prometheus scrape trực tiếp từng instance trong mạng Docker nội bộ (`agent:8000`). Nếu public ra ngoài sẽ lộ thông tin nội bộ (route, tải, chi phí, model, version). Ngoài ra, qua load balancer mỗi lần scrape sẽ rơi vào một instance ngẫu nhiên, làm số liệu nhảy lung tung.
- **Label `route` dùng template:** middleware dùng `route.path` (`/ask`) thay vì URL thật để số label cố định. URL thật có path/query khác nhau sẽ sinh vô số time series (high cardinality), làm Prometheus tốn bộ nhớ và query chậm.

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

Số liệu của dòng `/ask` trong `benchmark-results/scale_*_stats.csv`:

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---:|---:|---:|---:|---:|---:|
| 1 | 58.12 | 200 | 820 | 1700 | 65 / 6914 (0.94%) |
| 3 | 58.81 | 200 | 370 | 1700 | 55 / 6995 (0.79%) |

RPS gần như không đổi vì tải do Locust quyết định: 100 user, mỗi user nghỉ 0.5–2 s giữa các request, nên tổng request/giây bị giới hạn bởi think time chứ không bởi số instance. Khác biệt nằm ở p95: với 1 instance (giới hạn 0.5 CPU) request phải xếp hàng nên p95 lên 820 ms; với 3 instance hàng đợi biến mất, p95 còn 370 ms. p99 vẫn ≈ 1700 ms ở cả hai cấu hình vì nó do 3% lời gọi LLM chậm (`MOCK_SLOW_RATE=0.03`) — nút thắt ở LLM, scale agent không sửa được. Lỗi (~1%) là 503 từ mock LLM.

## 6. Kết luận

- Ba điều rút ra từ các phép đo:
  1. p95/p99 cho thấy tail latency mà latency trung bình dễ che khuất; p99 do LLM chậm quyết định và không giảm khi scale agent.
  2. Scale ngang giảm thời gian xếp hàng (p95 820 → 370 ms) nhưng không tăng RPS khi tải bị giới hạn bởi người dùng; ở develop, 50–100 concurrent làm p95 vượt SLO rõ rệt.
  3. Metric hạ tầng bắt được lỗi, chậm, chi phí và instance chết trong 44–150 s, nhưng đổi sang agent v1 (chất lượng kém) không tạo alert nào — chỉ eval cố định mới phát hiện, và eval đã giúp sửa v2 lên 23/23 không regression.
- Khi đưa agent thật lên production, nên bổ sung alert cho Redis readiness, tỷ lệ 401/429, lỗi 5xx/504 ở tầng Nginx (metric agent không thấy request timeout ở LB), chi phí theo model, và saturation theo từng instance.

### Tệp kết quả

- Load test và eval JSON: [reports/](reports/) (bản gốc ở `06-lab-complete/benchmark-observability/develop/reports/`).
- Locust CSV: [benchmark-results/](benchmark-results/) (`scale_1_stats.csv`, `scale_3_stats.csv`).
- Screenshot: [screenshots/](screenshots/).
