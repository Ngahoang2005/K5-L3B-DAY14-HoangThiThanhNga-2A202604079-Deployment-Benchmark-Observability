# MISSION ANSWERS — Day 14

## Part 1 — Localhost vs Production

### Exercise 1.1 — Anti-patterns trong `01-localhost-vs-production/develop/app.py`

1. **Hardcode thông tin nhạy cảm** — dòng 17–18 đặt API key và thông tin đăng nhập database trực tiếp trong mã nguồn. Nếu đẩy repo lên nơi công khai, các giá trị này có thể bị lộ; secrets cũng khó thay đổi an toàn giữa các môi trường.
2. **Không quản lý cấu hình qua environment** — dòng 21–22 đặt `DEBUG` và `MAX_TOKENS` cố định. Muốn đổi cấu hình cho môi trường khác phải sửa code, dễ gây sai khác giữa local và production.
3. **Ghi dữ liệu nhạy cảm vào log** — dòng 31 in API key ra terminal/log. Log có thể được lưu hoặc gửi tới dịch vụ khác, làm tăng nguy cơ lộ secret.
4. **Thiếu health check endpoint** — dòng 39–40 ghi rõ không có endpoint kiểm tra sức khỏe. Nền tảng triển khai khó xác định ứng dụng còn hoạt động để giám sát hoặc khởi động lại khi cần.
5. **Bind vào `localhost` và cố định port** — dòng 44–45 chỉ nghe trên loopback và cổng 8000. Container hoặc nền tảng cloud thường cần app lắng nghe trên interface phù hợp và port được cấp qua biến `PORT`.
6. **Bật tự reload khi chạy ứng dụng** — dòng 46 đặt `reload=True`, phù hợp cho phát triển nhưng không phù hợp khi chạy production vì cơ chế reload dành cho lúc sửa code.
7. **Chưa xử lý graceful shutdown rõ ràng** — app không có logic shutdown riêng; khi nhận tín hiệu dừng, các request đang xử lý có thể bị ngắt thay vì được cho thời gian hoàn tất.

### Exercise 1.2 — Chạy bản develop

Đã chạy bản develop thành công trong PowerShell. Vì PowerShell ánh xạ `curl` sang `Invoke-WebRequest`, dùng `curl.exe` để gọi curl thật; bản develop nhận câu hỏi qua query parameter.

```powershell
curl.exe -X POST "http://localhost:8000/ask?question=Hello"
```

Output nhận được:

```json
{"answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic."}
```

Kết quả do endpoint `/ask` trong `develop/app.py` trả về sau khi gọi hàm `ask(question)` từ `develop/utils/mock_llm.py`. Đây là câu trả lời mock, không gọi OpenAI/Anthropic thật.

### Exercise 1.3 — So sánh develop và production

Đã chạy bản production và kiểm tra hai endpoint:

```text
GET http://localhost:8000/health
status: ok
uptime_seconds: 338.3
version: 1.0.0
environment: development
```

```text
POST http://localhost:8000/ask
question: Hello
model: gpt-4o-mini
answer: Agent Äang hoáº¡t Äá»™ng tá»‘t! (mock response) Há»i thÃªm cÃ¢u há»�i Ä‘i nhÃ©.
```

`/health` phản hồi `status: ok`, nên ứng dụng đang hoạt động. `/ask` cũng trả lời thành công bằng mock LLM. Phần dấu tiếng Việt trong câu trả lời hiển thị sai encoding ở terminal; điều đó không làm request thất bại.

| Feature | Develop | Production | Vì sao quan trọng? |
|---|---|---|---|
| Secrets/config | Giá trị hardcode trong `app.py` | Dùng cấu hình từ environment và cấu hình tập trung | Có thể đổi cấu hình theo môi trường mà không sửa code; tránh đưa secret vào repo. |
| Health check | Không có endpoint | Có endpoint health check | Hệ thống triển khai/giám sát có thể kiểm tra app còn sẵn sàng hay không. |
| Logging | `print()`; còn in API key | Structured logging, không nên ghi secret | Log có cấu trúc dễ lọc và phân tích; tránh làm lộ thông tin nhạy cảm. |
| Shutdown | Không có xử lý graceful shutdown riêng | Có xử lý shutdown để dừng có trật tự | Cho request đang chạy cơ hội hoàn tất trước khi tiến trình dừng. |
| Host/port | `localhost`, port cố định 8000 | Cấu hình theo environment, phù hợp nền tảng deploy | App có thể nhận kết nối và port do môi trường triển khai cung cấp. |

> Đối chiếu bảng với `01-localhost-vs-production/production/app.py` và `config.py` khi hoàn thành Exercise 1.3.

## Part 2 — Docker Containerization

### Exercise 2.1 — Đọc Dockerfile cơ bản

Đọc `02-docker/develop/Dockerfile`:

1. **Base image:** `python:3.11` (dòng `FROM`). Đây là môi trường Linux có Python 3.11 mà image ứng dụng được xây trên đó. Ví dụ, khi đưa agent lên server khác, server không cần cài Python 3.11 trực tiếp; container vẫn mang theo môi trường Python phù hợp.
2. **Working directory:** `/app` (dòng `WORKDIR /app`). Đây là thư mục bên trong container nơi Docker đặt và chạy ứng dụng; nó không phải đường dẫn thư mục trên Windows của mình.
3. **Vì sao copy `requirements.txt` trước:** Docker cài thư viện từ file này trước khi copy code (`COPY requirements.txt`, rồi `RUN pip install`). Danh sách thư viện thường ít đổi hơn code. Khi chỉ sửa `app.py`, Docker có thể dùng lại lớp đã cài thư viện từ cache, giúp build nhanh hơn. Copy code trước vẫn có thể chạy, nhưng sửa code có thể làm cache cài thư viện mất hiệu lực và khiến build lâu hơn.
4. **`CMD` và `ENTRYPOINT`:** Dockerfile này dùng `CMD ["python", "app.py"]` làm lệnh mặc định để khởi động agent khi chạy container. Có thể thay lệnh mặc định đó bằng lệnh ở cuối `docker run`. `ENTRYPOINT` thường dùng để xác định chương trình chính luôn được chạy; các tham số truyền thêm thường trở thành đối số cho chương trình đó. Ví dụ thực tế: image agent có thể dùng `ENTRYPOINT ["python", "app.py"]`, còn khi chạy có thể truyền thêm tham số cấu hình. Dockerfile của bài hiện chỉ khai báo `CMD`, không khai báo `ENTRYPOINT`.

### Exercise 2.2 — Build và chạy container

Build image từ thư mục gốc repo thành công; container khởi động và API trả HTTP 200.

```text
Image: my-agent:develop
Build: thành công (13/13 bước)
Lệnh chạy: docker run --rm -p 8000:8000 my-agent:develop
Test: POST /ask?question=What%20is%20Docker%3F → HTTP 200 OK
Output: {"answer":"Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!"}
Kích thước image: **1.67GB** (`docker images my-agent:develop`).
```

### Exercise 2.3 — Multi-stage build

- **Stage 1 (`builder`):** dùng `python:3.11-slim`, cài công cụ build như `gcc` và `libpq-dev`, sau đó cài dependencies vào `/root/.local`. Stage này chuẩn bị các thư viện cần thiết nhưng không được dùng làm image chạy cuối cùng.
- **Stage 2 (`runtime`):** bắt đầu từ image `python:3.11-slim` mới, chép dependencies đã cài và các file cần chạy app; tạo user thường `appuser` để chạy ứng dụng. Image cuối không chứa các công cụ chỉ phục vụ build như `gcc`.
- **Vì sao nhỏ hơn:** image runtime chỉ giữ Python, dependencies và source cần thiết để chạy app; các công cụ build ở stage 1 không được đưa sang stage cuối.

Build thành công và đã so sánh bằng `docker images my-agent`:

| Image | Kích thước |
|---|---:|
| `my-agent:develop` | 1.67 GB |
| `my-agent:advanced` | 240 MB (≈ 0.24 GB) |

Mức giảm xấp xỉ: `(1.67 - 0.24) / 1.67 × 100% ≈ 85.6%`.

### Exercise 2.4 — Docker Compose stack

**Services được khai báo:** `nginx`, `agent`, `redis`, `qdrant`. Nginx publish cổng 80 ra máy host và proxy request tới `agent:8000` trên network nội bộ. Compose nối các service vào network `internal`; agent nhận các địa chỉ `redis:6379` và `qdrant:6333`. Redis và Qdrant có health check, và agent đợi chúng healthy trước khi khởi động. Trong app mẫu hiện tại, `main.py` trả lời bằng mock LLM và chưa gọi Redis/Qdrant.

```text
Client (localhost:80)
        |
        v
      Nginx -----> Agent:8000 -----> mock LLM
                       |   |
                       v   v
                    Redis Qdrant
```

**Kết quả test qua Nginx:**

```text
GET http://localhost/health → status: ok, version: 2.0.0
POST http://localhost/ask với question="Explain microservices"
→ Agent trả mock response thành công.
```

Phần dấu tiếng Việt trong answer hiển thị sai encoding ở PowerShell, nhưng request đã thành công.

## Part 3 — Cloud Deployment (CP6)

### Exercise 3.1/3.2 — Render deployment

Đã chọn Render. Blueprint dùng `06-lab-complete/render.yaml`: service web chạy Docker từ `06-lab-complete/`, tạo `AGENT_API_KEY` ngẫu nhiên, tạo Redis và nối `REDIS_URL` vào agent. URL public là `https://day14-production-agent-zv3o.onrender.com`. Người học xác nhận `/health` trả 200 với `status: ok`, `/ready` trả 200 với `ready: true`; trang gốc `/` trả `{"detail":"Not Found"}` vì API không khai báo route trang chủ. Kiểm tra lại ngày 2026-11-26 từ máy local: `GET /health` → 200 `{"status":"ok"}`, `GET /ready` → 200 `{"ready":true}`, `POST /ask` không có key hoặc key sai → 401 `{"detail":"Invalid or missing API key"}`. Lần thử trước đó nhận 422/400 là do PowerShell gửi JSON sai định dạng, không phải lỗi app. `POST /ask` với key do Render sinh ra → 200 kèm câu trả lời mock; cả 4 lệnh tự kiểm tra đều đúng. Chi tiết ở [DEPLOYMENT.md](DEPLOYMENT.md). Không lưu API key trong repo.

### So sánh `railway.toml` và `render.yaml`

`railway.toml` là cấu hình TOML dành cho Railway: chọn Dockerfile builder, đặt chính sách restart và health check `/health`; Railway cấp `PORT` lúc chạy. `render.yaml` là Blueprint YAML của Render: khai báo rõ web service, vùng Singapore, Docker root, Redis service, liên kết `REDIS_URL`, health check và các biến môi trường. Cả hai mô tả cách nền tảng build/chạy app và kiểm tra sức khỏe; cấu trúc và tên trường khác nhau theo nền tảng. Bài này dùng Render.

### Exercise 3.3 — Cloud Run CI/CD

`03-cloud-deployment/production-cloud-run/cloudbuild.yaml` mô tả pipeline: chạy test → build Docker image → push image lên registry → deploy image lên Cloud Run. Các bước phụ thuộc nhau qua `waitFor`; biến môi trường và secret được cấu hình ở bước deploy. `service.yaml` khai báo cấu hình Cloud Run dưới dạng IaC: image, vùng, số instance, concurrency, CPU/RAM, timeout, secret và probes. Đây là phần đọc hiểu; CP6 chọn Render nên không deploy lên GCP.

## Part 4 — API Security (CP3)

Đã chạy API Gateway develop và production trên cổng **8001** vì cổng 8000 đang được một tiến trình khác sử dụng. Lệnh kiểm tra ban đầu vào cổng 8000 trả 422/404 do chạm nhầm app cũ; các kết quả CP3 bên dưới là từ đúng app trong `04-api-gateway/`.

### Exercise 4.1 — API key

- API key được đọc từ biến môi trường `AGENT_API_KEY` và kiểm tra bởi dependency `verify_api_key` ở `04-api-gateway/develop/app.py`.
- Thiếu key trả **401 Unauthorized**; key đúng trong header `X-API-Key` trả **200 OK**. Key sai trả **403 Forbidden**.
- Rotate key bằng cách đổi `AGENT_API_KEY` trong môi trường chạy rồi khởi động lại app; không ghi key thật vào repo.

```text
curl.exe -i -X POST /ask (không có X-API-Key) → HTTP 401 Unauthorized
Body: {"detail":"Missing API key. Include header: X-API-Key: <your-key>"}

curl.exe -i -X POST /ask (X-API-Key hợp lệ, body question=Hello) → HTTP 200 OK
Body: question=Hello; answer là mock response.
```

### Exercise 4.2 — JWT

Lấy token bằng `POST /auth/token` với tài khoản lab `student` / `demo123`. Token ký HS256, chứa username/role và hết hạn sau 60 phút; gửi token ở header `Authorization: Bearer <token>`. Token không được ghi vào câu trả lời hoặc ảnh chụp.

```text
POST /ask không có JWT → HTTP 401 Unauthorized
Body: {"detail":"Authentication required. Include: Authorization: Bearer <token>"}

POST /ask có JWT hợp lệ → HTTP 200 OK
Body gồm question, mock answer và usage.
```

### Exercise 4.3 — Rate limiting

- Algorithm: **sliding window counter** dùng timestamp trong một `deque`; timestamp cũ hơn 60 giây bị loại khỏi cửa sổ.
- User `student`: 10 request/60 giây. Admin (`teacher` trong mã nguồn): 100 request/60 giây, tức được hạn mức cao hơn chứ không bỏ giới hạn hoàn toàn.
- Đã gọi quá hạn mức bằng token student và nhận:

```http
HTTP/1.1 429 Too Many Requests
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
retry-after: 37
```

```json
{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":37}}
```

### Exercise 4.4 — Cost guard

Cost guard kiểm tra ngân sách trước khi gọi LLM và ghi nhận usage sau khi có response. Code mẫu đặt hạn mức **$1/ngày/user** và **$10/ngày toàn hệ thống**; cảnh báo ở mức 80%. Khi user vượt ngân sách, trả 402; khi ngân sách toàn hệ thống cạn, trả 503. Bản mẫu lưu số liệu trong bộ nhớ, không phải Redis, nên trạng thái mất khi tiến trình khởi động lại. Rate limit bảo vệ tốc độ request; cost guard bảo vệ chi phí — cần cả hai vì ít request vẫn có thể rất tốn kém, còn nhiều request mock/rẻ vẫn có thể gây quá tải.

## Part 5 — Scaling & Reliability (CP4)

### Exercise 5.1 — Health checks

- **Liveness `GET /health`:** indicates whether the process is alive; a platform can restart it if this endpoint stops responding or returns a failure.
- **Readiness `GET /ready`:** indicates whether the instance should receive traffic; a load balancer should avoid instances that are not ready or cannot reach Redis.
- Ran develop on port 8002: `/health` returned **200** (`status: ok`), `/ready` returned **200** (`ready: true`), and `/ask?question=hello` returned **200**. Health noted `psutil not installed`, but remained healthy.
- Through production stack, `/health` returned `status: ok`, `storage: redis`, `redis_connected: true`; `/ready` returned `ready: true`.

### Exercise 5.2 — Graceful shutdown

In develop, middleware counts in-flight requests. During lifespan shutdown, the app marks itself not ready, waits up to 30 seconds for active requests, then exits. Uvicorn handles the stop signal and invokes lifecycle shutdown. I stopped the production agent containers normally; `docker compose logs agent` showed `Shutting down`, `Instance ... shutting down`, and `Application shutdown complete`. This verified clean shutdown, but no active request was in flight at that exact moment. Use WSL2 to reproduce the lab's exact `kill -TERM` command on Windows.

### Exercise 5.3 — Stateless design

Production does not keep conversation history in each agent's RAM. Instances read and write sessions in shared Redis under `session:<session_id>` with a 3600-second TTL. A later request can reach another instance and still load the history. With an in-memory dictionary, another instance cannot see that session, and a restart loses it.

### Exercises 5.4–5.5 — Scaling, load balancing, and verification

Started `docker compose -p k5-day14-scaling up -d --build --scale agent=3`. The stack contains **3 agent instances, Redis, and Nginx**. Nginx publishes port **8080** and distributes requests to the agents; Redis stores shared sessions.

The first `test_stateless.py` run hit a Windows terminal `UnicodeEncodeError` while printing Vietnamese. Reran with `PYTHONIOENCODING=utf-8` and it completed:

```text
Total requests: 5
Instances used: instance-04b1fa, instance-80fb16, instance-c670bc
All requests served despite different instances!
Total messages in shared session history: 10
Session history preserved across all instances via Redis!
```

`GET /health` and `GET /ready` through `http://localhost:8080` both returned **200**; health confirmed `redis_connected: true`. Then ran `docker compose -p k5-day14-scaling down`; the three agents, Redis, Nginx, and network were removed.

### CP4 takeaway

Health asks “is the process alive?”; readiness asks “should traffic be sent here?”. Nginx distributes traffic, while conversation state belongs in shared Redis so every instance can serve the same session.

## Part 6 — Production-ready agent (`06-lab-complete/`)

Chạy `python check_production_ready.py` (bản đầy đủ, có Docker 28.0.1) trên Windows, dùng virtualenv `.venv` đã cài `06-lab-complete/requirements.txt`. Lần chạy bằng Python hệ thống trước đó báo 4/12 chỉ vì môi trường thiếu package `redis` (`ModuleNotFoundError`), không phải lỗi code.

```text
  📋 Checklist Deliverable
     ✅ Dockerfile (multi-stage, < 500 MB)
     ✅ docker-compose.yml (agent + redis)
     ✅ .dockerignore
     ✅ Health check endpoint (GET /health)
     ✅ Readiness endpoint (GET /ready)
     ✅ API Key authentication
     ✅ Rate limiting
     ✅ Cost guard
     ✅ Config từ environment variables
     ✅ Structured logging
     ⚠️  Graceful shutdown
     ✅ Public URL ready (Railway / Render config)
----------------------------------------------------------------
  Result: 11/12 tiêu chí đạt · 41/41 checks passed
  ⚠️  Chưa kiểm tra được: Graceful shutdown
```

Image Docker 56 MB. Mục 11 là ⚠️ (chưa kiểm tra được), không phải ❌: script ghi "Windows không gửi được SIGTERM" nên bỏ qua bài SIGTERM lúc chạy local. Hai check còn lại của mục 11 đều đạt: code xử lý SIGTERM/lifespan, và `docker stop` tắt êm (exit code 0, 1.5 s). Chạy script trên Linux/macOS sẽ kiểm tra được phần SIGTERM local.

## Part 7 — Benchmark & Observability (CP7–CP8)

CP7 đã tạo đủ 7 load-test JSON và 3 eval JSON trong `06-lab-complete/benchmark-observability/develop/reports/`. Agent v2 đạt 91.3% (21/23) trước khi sửa knowledge base; sau khi bổ sung câu trả lời cho `security-02` (JWT) và `scaling-03` (Kubernetes HPA), đạt 100% (23/23), không regression, quality gate PASS. Báo cáo và số liệu chi tiết nằm trong [BENCHMARK_REPORT.md](BENCHMARK_REPORT.md).

CP8 đã hoàn tất sau khi Docker Desktop khởi động được. Sửa `production/Dockerfile` (thêm `PYTHONUSERBASE`) vì agent không tìm thấy `uvicorn`. Benchmark scaling 100 user × 2 phút: 1 instance p95 820 ms, 3 instance p95 370 ms, RPS ~58 ở cả hai (tải bị giới hạn bởi think time), p99 ~1700 ms do LLM chậm. Các thí nghiệm phá hệ thống: A error rate → alert sau 91 s, B slow → 145 s, C model large → 150 s, D pause agent → 44 s, E v1 → không alert. Có 2 alert firing cùng lúc, trace chậm và trace lỗi trong Jaeger. JSON ở `reports/`, CSV ở `benchmark-results/`, ảnh ở `screenshots/`; chi tiết trong [BENCHMARK_REPORT.md](BENCHMARK_REPORT.md).

### AI log

- **Hỏi:** Nhờ đọc và điền 5 vấn đề của Checkpoint 1 từ `develop/app.py`.
- **Nhận:** Các anti-pattern và giải thích dựa trên nội dung, số dòng trong file; tạo khung câu trả lời Part 1.
- **Tôi tự sửa và tự kiểm tra:** Đã tự chạy lệnh `curl.exe` trên PowerShell và nhận output JSON như ghi ở Exercise 1.2; cần tiếp tục đối chiếu bảng với code production.
- **Hỏi:** Giải thích và điền Exercise 2.1 dựa trên Dockerfile develop.
- **Nhận:** Giải thích base image, working directory, Docker layer cache và khác biệt giữa `CMD` với `ENTRYPOINT`, gắn với việc chuyển agent giữa máy phát triển và server.
- **Tôi tự sửa và tự kiểm tra:** Đã đối chiếu câu trả lời với các chỉ thị `FROM`, `WORKDIR`, `COPY`, `RUN` và `CMD` trong `02-docker/develop/Dockerfile`; cần tự diễn đạt lại để chắc mình hiểu.
- **Hỏi:** Báo kết quả build và test image Docker develop.
- **Nhận:** Xác nhận build thành công, container chạy và endpoint trả HTTP 200; chưa có kích thước image trong log đính kèm.
- **Tôi tự sửa và tự kiểm tra:** Đã chạy build và gửi POST test thành công. Cần tự chạy `docker images my-agent:develop` để ghi kích thước thực tế.
- **Hỏi:** Hỗ trợ ghi kết quả build multi-stage image production.
- **Nhận:** Tóm tắt vai trò builder/runtime và tính mức giảm kích thước từ output Docker do tôi cung cấp.
- **Tôi tự sửa và tự kiểm tra:** Đã tự build image và chạy `docker images my-agent`; kết quả là develop 1.67 GB, advanced 240 MB.
- **Hỏi:** Giải thích kết quả test Docker Compose stack qua Nginx.
- **Nhận:** Diễn giải status health check và phản hồi mock từ `/ask`; cập nhật sơ đồ service.
- **Tôi tự sửa và tự kiểm tra:** Đã tự gọi `GET /health` và `POST /ask` qua `localhost`; cả hai trả kết quả thành công.
- **Hỏi:** Nhờ chạy trọn CP3 — API Security.
- **Nhận:** Xác định đúng app sau khi cổng 8000 bị app cũ chiếm, chạy API Gateway trên cổng 8001, lấy JWT và gửi các request kiểm tra xác thực/rate limit; giải thích source cost guard.
- **Tôi tự sửa và tự kiểm tra:** Đã chạy request thiếu key/JWT (401), có key/JWT (200), gửi quá hạn mức (429), rồi đối chiếu thuật toán và ngân sách với các file trong `04-api-gateway/`.
- **Hỏi:** Nhờ làm tiếp CP4 — Scaling & Reliability.
- **Nhận:** Đọc phần health/readiness, graceful shutdown, Redis-backed sessions, Compose và script multi-instance.
- **Tôi tự sửa và tự kiểm tra:** Đã gọi health/ready, chạy stack 3 agent + Redis + Nginx, chạy test stateless với UTF-8, xác nhận 5 request đi qua 3 instance và history có 10 message. Đã xem log shutdown sạch rồi dọn stack bằng Compose.
- **Hỏi:** Nhờ làm CP6 — Cloud Deployment với Render.
- **Nhận:** Đối chiếu hướng dẫn CP6, cấu hình Render Blueprint, yêu cầu Redis, bài tự kiểm tra HTTP và mẫu `DEPLOYMENT.md`; so sánh Render/Railway và tóm tắt pipeline Cloud Run.
- **Tôi tự sửa và tự kiểm tra:** Đã ghi phần giải thích vào đây và chuẩn bị file triển khai. Tại thời điểm ghi câu trả lời ban đầu chưa có URL hoặc mã HTTP; URL được bổ sung sau khi người học triển khai.
- **Bổ sung CP6:** Người học cung cấp URL Render `https://day14-production-agent-zv3o.onrender.com`. Sau đó đã kiểm tra lại: `/health` 200, `/ready` 200, `/ask` không key → 401, `/ask` có key → 200. Lần đầu tự chạy ra `0` vì `Read-Host -AsSecureString` trên PowerShell 5.1 không nhận Ctrl+V, key bị thay bằng ký tự điều khiển nên request không được gửi.
- **Hỏi:** Nhờ làm CP7 và CP8.
- **Nhận:** Chạy load benchmark và eval; tìm hai câu v2 sai, thêm kiến thức tương ứng vào mock knowledge base; thử khởi động Docker Desktop cho observability stack.
- **Tôi tự sửa và tự kiểm tra:** Đã chạy 4 mức concurrency và 3 mức slow-rate, eval v1/v2/fixed; quality gate cuối đạt 23/23. Lúc đầu Docker engine không khởi động được nên CP8 chưa có runtime evidence.
- **Hỏi:** Nhờ kiểm tra lỗi còn lại và hoàn thiện bài nộp.
- **Nhận:** Khởi động Docker Desktop; tìm và sửa lỗi `ModuleNotFoundError: uvicorn` trong `production/Dockerfile`; chạy Locust scaling 1 vs 3 instance, 5 thí nghiệm phá hệ thống có đo thời gian tới alert, chụp Grafana/Jaeger/Prometheus; chạy lại `check_production_ready.py` trong `.venv`; kiểm tra lại URL Render.
- **Tôi tự sửa và tự kiểm tra:** Cần tự đối chiếu số trong `BENCHMARK_REPORT.md` với CSV/JSON, đã lấy key trong dashboard Render để gọi `/ask` có key (không ghi key vào repo).
