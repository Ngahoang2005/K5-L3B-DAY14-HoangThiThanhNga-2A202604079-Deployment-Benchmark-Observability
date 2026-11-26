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
- [x] Trace chậm trong Jaeger: [screenshots/jaeger-slow-trace.png](screenshots/jaeger-slow-trace.png)
- [x] Trace lỗi trong Jaeger: [screenshots/jaeger-error-trace.png](screenshots/jaeger-error-trace.png)
- [x] Prometheus Alerts có 2 alert firing (`AgentHighErrorRate`, `LLMCostBurnRateHigh`): [screenshots/prometheus-alert-firing.png](screenshots/prometheus-alert-firing.png)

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

- **Trace chậm** (`4948f7150c4d1fdd654a66e02872d5e7`, thí nghiệm B): `POST /ask` 1.8 s → `agent.run` 1.7 s, trong đó `agent.retrieve_context` 17.1 ms và span `chat mock-llm-small` 1.7 s. Thời gian nằm gần hết ở lời gọi LLM, không phải ở retrieval hay code agent.
- **Trace lỗi** (`a3e292f5d1f5d6d282cede1ad2bf02b2`, thí nghiệm A): `POST /ask` trả 503 sau 129 ms; span `chat mock-llm-small` (98.7 ms) mang dấu lỗi, khớp dòng log `llm_error` "Upstream LLM error: 503 Service Unavailable (mock)". `trace_id` được lấy từ log JSON rồi dán vào Jaeger.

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
