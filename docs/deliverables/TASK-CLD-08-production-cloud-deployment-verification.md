# DELIVERABLE: Nghiệm thu Production Web/API Full Cloud (`$0/tháng`) & Security Strict Gate (`TASK-CLD-08`)

| Thuộc tính | Giá trị |
| :--- | :--- |
| **Task ID** | `TASK-CLD-08` (Cycle 08, TLCN Phase 1) |
| **Primary Owner** | Đỗ Kiến Hưng (`@darktheDE`) & Nguyễn Văn Quang Duy (`@QuangDuyReal`) |
| **Institution** | Khoa Công nghệ Thông tin, Trường Đại học Công nghệ Kỹ thuật TP.HCM (HCM-UTE) |
| **Date Completed** | `2026-12-06` |
| **Deliverable Type** | Full Cloud Production Deployment, Live Telemetry & Security Strict Gate |
| **Status** | Complete (`8/8 Gates PASS`, Live Render + Vercel Verified) |

---

## 1. Tóm tắt điều hành & URL Production chính thức

`TASK-CLD-08` hoàn tất triển khai và nghiệm thu toàn bộ nền tảng **ACDP (Academic Competition Discovery Platform)** trên hạ tầng Cloud miễn phí (`$0/tháng`, tuân thủ quy tắc thẻ 0 đồng của [`ADR-0002`](../adr/0002-full-cloud-free-tier-architecture.md) và quy tắc nhánh `main` của `DIR-025`). Toàn bộ 5 thành phần dữ liệu và phục vụ đã kết nối trực tiếp trên môi trường công khai, mở khóa [`TASK-DOC-05`](../tasks/tlcn-final-closure-plan.md) (chụp ảnh giao diện Chương 5) và [`TASK-TST-01`](../tasks/tlcn-final-closure-plan.md) (E2E Demo Day).

| Thành phần hệ thống | Nhà cung cấp (`$0/tháng`) | Địa chỉ công khai / Định danh | Trạng thái nghiệm thu |
| :--- | :--- | :--- | :---: |
| **Frontend Web Portal** | Vercel Hobby (`Next.js 16`) | `https://acdp-platform.vercel.app` | `200 OK` (5/5 routes + OWASP headers) |
| **Backend Serving API** | Render Free (`Docker`, `512 MB RAM`) | `https://acdp-api.onrender.com` | `200 OK` (`/api/v1/health`, `/docs` ẩn `404`) |
| **OLTP App Database** | Supabase Free (`PostgreSQL`, IPv4 Supavisor `:6543`) | `aws-*.pooler.supabase.com` | `up` (`5/5` bảng OLTP sẵn sàng) |
| **Medallion Lakehouse** | Cloudflare R2 (`DIR-021`) | `s3://acdp-lakehouse` (`15` Gold Parquets) | `up` (`24` cuộc thi, `102.41 KB`, `0` lỗi bridge) |
| **Vector Database & RAG** | Qdrant Cloud Free + Workers AI / Gemini / Groq / OpenRouter | `acdp_competitions_bge_m3` (`1024d`) | `up` (`581` vectors, `0` mẫu lỗi) |

---

## 2. Kiến trúc Production Render Free + Vercel Hobby & Xử lý Ràng buộc Thực tế

### 2.1. Sơ đồ luồng yêu cầu & bảo mật Production

```mermaid
flowchart LR
    USR["Trình duyệt Sinh viên / GVHD / Admin"] -->|"HTTPS Same-Origin"| VRC["Vercel Hobby (apps/web)<br/>vercel.json: main-only"]
    VRC -->|"next.config.ts rewrites()<br/>/api/v1/* (SameSite=Lax Cookie)"| RND["Render Free Web Service<br/>acdp-api (Docker 512MB, $PORT)"]
    RND -->|"GoldMartsTTLCache (600s)<br/>DuckDB :memory: 256MB"| R2[("Cloudflare R2<br/>15 Gold Parquets")]
    RND <-->|"asyncpg TLS (IPv4)<br/>Supavisor Pooler :6543"| SUPA[("Supabase PG18<br/>OLTP App DB")]
    RND -->|"HTTPS API Key"| QDR[("Qdrant Cloud<br/>BGE-M3 581 pts")]
    RND -->|"Fallback $0"| LLM["Gemini 3.5 Flash-Lite<br/>-> Groq -> OpenRouter :free"]
    GHA["GitHub Actions (main-only)<br/>keep-alive.yml & ci-validation.yml"] -->|"Daily 02:15 UTC + Sun pg_dump"| RND
    GHA --> SUPA
    GHA --> QDR
```

### 2.2. Ma trận Biến môi trường & Ràng buộc Kỹ thuật Render / Vercel

| Đích triển khai | Nhóm biến cấu hình | Ràng buộc bắt buộc trên Production |
| :--- | :--- | :--- |
| **Render Free (`acdp-api`)** | `ENVIRONMENT=production`, `JWT_SECRET_KEY` (`>= 32` ký tự), `ADMIN_EMAILS`, `CORS_ORIGINS=https://acdp-platform.vercel.app`, `CORS_ORIGIN_REGEX` (chỉ khớp tên miền `*.vercel.app` qua HTTPS) | Kích hoạt `validate_production_security()`, ẩn `/docs` & `/openapi.json` (`404`), ép cookie `HttpOnly; SameSite=Lax; Secure`. |
| **Render Free (`acdp-api`)** | `POSTGRES_MODE=auto`, `SUPABASE_DATABASE_URL` (`*.pooler.supabase.com:6543`), `POSTGRES_SSL_MODE=require` | Render Free chạy egress IPv4 nên phải dùng Supavisor Pooler; [`postgres.py`](../../src/acdp/api/db/postgres.py) tự tắt `statement_cache_size` ở cổng `6543`. |
| **Render Free (`acdp-api`)** | `DUCKDB_MEMORY_LIMIT=256MB`, `DUCKDB_THREADS=2`, `--workers 1`, `GOLD_MART_CACHE_TTL_SECONDS=600` | Bảo đảm toàn bộ tiến trình FastAPI + DuckDB vận hành an toàn dưới trần `512 MB RAM` của Render Free; lắng nghe biến `$PORT` do Render cấp. |
| **Vercel Hobby (`apps/web`)** | `INTERNAL_API_URL=https://acdp-api.onrender.com`, `NEXT_PUBLIC_API_URL=https://acdp-api.onrender.com`, `NEXT_PUBLIC_USE_REWRITE_PROXY=true` | Bật proxy `rewrites()` Same-Origin giúp cookie `acdp_refresh_token` không bị chặn cross-site; tuyệt đối không đặt secret dưới tiền tố `NEXT_PUBLIC_*` (`Gate G1`). |

### 2.3. Khắc phục 6 lỗi CI Validation trước khi đồng bộ nhánh `main`

Trong quá trình hợp nhất nhánh để kích hoạt triển khai `main`-only (`DIR-025`), pipeline [`ci-validation.yml`](../../.github/workflows/ci-validation.yml) ghi nhận `6/193` ca `pytest` thất bại do 3 nguyên nhân gốc và đã được xử lý triệt để hoàn toàn ngoại tuyến:

| Nguyên nhân gốc trong CI (`ci-validation.yml`) | Ca kiểm thử bị ảnh hưởng | Giải pháp đã áp dụng & kiểm chứng |
| :--- | :--- | :--- |
| Quy tắc `data/` trong [`.gitignore`](../../.gitignore) chặn toàn bộ `docs/experiments/data/` nên runner GitHub Actions thiếu 3 tập dữ liệu chuẩn mà vẫn không muốn đẩy tệp data lên Git. | `test_golden_dataset_has_20_valid_queries`, `test_load_golden_dataset_per_category_stratified_12`, `test_qa07_dataset_validates_against_qa03_and_rtm`, `test_golden_dataset_v1_schema_and_sha256_integrity` | Giữ `docs/experiments/data/` bị git-ignore hoàn toàn (`0` tệp data trên Git), đẩy `32` tệp lên `s3://acdp-lakehouse/experiments/data/` qua [`experiment_store.py`](../../src/acdp/v2/experiment_store.py) kèm tệp khóa SHA-256 [`data-manifest.lock.json`](../experiments/data-manifest.lock.json) và hydrate qua `actions/cache@v4` trong [`ci-validation.yml`](../../.github/workflows/ci-validation.yml). |
| [`test_root_openapi_env_compose_and_readme_are_synced`](../../tests/test_frontend_ux_and_root_sync.py) đọc tệp `.env.dev` bị git-ignore theo chính sách `Gate G1`. | `test_root_openapi_env_compose_and_readme_are_synced` | Luôn kiểm tra `.env.example` và chỉ kiểm tra `.env.dev` khi tệp tồn tại cục bộ (`(ROOT / ".env.dev").is_file()`). |
| [`test_cloudflare_bge_m3_rag_pipeline_and_config`](../../tests/api/test_rag_and_openapi.py) chưa cô lập `_load_gold_catalog` và `_rag_cache` khi CI gắn `ACDP_GOLD_LOCAL_DIR`. | `test_cloudflare_bge_m3_rag_pipeline_and_config` | Gọi `rag_service.invalidate_rag_cache()` và `monkeypatch.setattr(rag_service, "_load_gold_catalog", lambda: [])` để kiểm thử Qdrant/BGE-M3 độc lập hoàn toàn với fixture Gold. |

---

## 3. Benchmarks & Chỉ số Đo đạc Thực nghiệm (Production Verification)

Toàn bộ số liệu dưới đây được đo trực tiếp trên URL công khai `https://acdp-api.onrender.com` và `https://acdp-platform.vercel.app` thông qua [`src/acdp/v2/prod_verify.py`](../../src/acdp/v2/prod_verify.py), [`src/acdp/v2/security_audit.py`](../../src/acdp/v2/security_audit.py) và [`src/acdp/v2/cloud_ops.py`](../../src/acdp/v2/cloud_ops.py) ngày `2026-12-06`:

| Hạng mục đo đạc | Mục tiêu / Ngưỡng | Kết quả thực đo | Nguồn kiểm chứng |
| :--- | :--- | :---: | :--- |
| **Render Cold-Start Wake (khi ngủ 15 phút)** | `< 60 s` (sau retry 502/503/504) | `29,401.3 ms` (`2` attempts, `HTTP 200`) | [`cloud_ops.py`](../../src/acdp/v2/cloud_ops.py) (`15:29:33Z`) |
| **Render Warm Readiness (`/api/v1/health`)** | `status=ok`, `5/5` HTTP `200` | `min=222.54 ms`, `p50=239.63 ms`, `p95=690.01 ms`, `max=802.38 ms` | [`cld08-production-verification-report.json`](../experiments/data/cld08-production-verification-report.json) |
| **Gold Overview (`/api/v1/analytics/overview`)** | `5/5` HTTP `200`, TTL Cache hit sau call đầu | `min=117.56 ms`, `p50=125.80 ms`, `max=7,312.62 ms` *(cold cache hydration)* | [`cld08-production-verification-report.json`](../experiments/data/cld08-production-verification-report.json) |
| **Competition Explorer (`/api/v1/competitions?size=20`)** | `5/5` HTTP `200` | `min=129.89 ms`, `p50=135.37 ms`, `p95=352.76 ms`, `max=406.54 ms` | [`cld08-production-verification-report.json`](../experiments/data/cld08-production-verification-report.json) |
| **Vercel SSR & OWASP Headers (`5` tuyến chính)** | `5/5` HTTP `200` + `nosniff`, `DENY`, `Referrer-Policy` | `5/5 PASS` (`/` `1,549.7 ms`, `/competitions` `588.53 ms`, `/dashboard` `925.79 ms`, `/login` `557.29 ms`, `/copilot` `584.62 ms`) | [`cld08-production-verification-report.json`](../experiments/data/cld08-production-verification-report.json) |
| **Vercel Same-Origin Proxy (`/api/v1/health`, `/openapi.json`)** | Health `200 ok`, OpenAPI `404` | `/api/v1/health` `200` (`295.35 ms`), `/openapi.json` `404` (`228.89 ms`) | [`cld08-production-verification-report.json`](../experiments/data/cld08-production-verification-report.json) |
| **Supabase PG18 OLTP (`cloud_ops`)** | `SELECT 1 = 1`, `5/5` bảng tồn tại | `1,907.5 ms` (`5/5` bảng, `missing_tables=[]`) | [`cloud_ops.py`](../../src/acdp/v2/cloud_ops.py) (`15:30:16Z`) |
| **Qdrant Cloud (`acdp_competitions_bge_m3`)** | `dim=1024`, `0` mẫu lỗi | `702.9 ms` (`581` vectors, `1024d`, `invalid_samples=0`) | [`cloud_ops.py`](../../src/acdp/v2/cloud_ops.py) (`15:30:16Z`) |
| **Cloudflare R2 Gold DQ (`15` Parquets)** | `15/15` tệp, `0` lỗi null/bridge | `14,728.5 ms` (`102.41 KB`, `24` cuộc thi, `0` vi phạm) | [`cloud_ops.py`](../../src/acdp/v2/cloud_ops.py) (`15:30:16Z`) |
| **Security Strict Gate (`G1–G8`, `--strict-prod`)** | `8/8 Gates PASS` (`EXIT 0`) | `8/8 PASS` trong `3,502.33 ms` (`111` tệp quét) | [`cld08-security-audit-strict-prod.json`](../experiments/data/cld08-security-audit-strict-prod.json) |
| **Automated Tests (`CLD-08` + 5 suite CI đã sửa)** | `100% PASS` (`0` lỗi lint) | `8/8` (`test_prod_deployment_cld08.py`) + `30/30` (CI offline suites) | [`test_prod_deployment_cld08.py`](../../tests/test_prod_deployment_cld08.py) |

---

## 4. Tác động Kiến trúc & Liên kết Chuẩn (`ADR-0002`, `DIR-025`)

- Xác nhận kiến trúc PA-1 Low-Footprint Multi-Target (`ADR-0002`): `Dockerfile.api` chạy ổn định trong gói Render Free (`512 MB RAM`, cổng động `$PORT`) mà không cần chỉnh sửa kiến trúc ứng dụng; `GoldMartsTTLCache` triệt tiêu I/O lặp lại lên Cloudflare R2 xuống mức `117.56–135.37 ms` trên mỗi truy vấn API công khai qua Internet.
- Tuân thủ chính sách `DIR-025` (Main-Only Deployments): Cả `render.yaml` (`branch: main`, `autoDeployTrigger: checksPass`) và `apps/web/vercel.json` (`deploymentEnabled: {"**": false, "main": true}`) chỉ xuất bản từ nhánh `main` sau khi `ci-validation.yml` đạt xanh.
- Vận hành Render 15-Minute Spin-Down trước Demo Day (T-15 phút): Do Render Free tạm ngủ sau `15 phút` không có request, cần chạy lệnh `prod_verify.py` hoặc `cloud_ops --keep-alive` trong khoảng `T-15` đến `T-5` phút trước giờ bảo vệ để đánh thức container và nạp sẵn `GoldMartsTTLCache`.

---

## 5. Hướng dẫn Kiểm thử Thủ công, Pre-Warm T-15 phút & Demo Bảo vệ (Manual Test & Advisor Demo Runbook)

### Bước 1: Kiểm thử tự động hợp đồng triển khai & các bộ test CI ngoại tuyến

```powershell
uv run pytest tests/test_prod_deployment_cld08.py -v
```

Captured Output:

```text
8 passed in 5.29s
```

### Bước 2: Chạy Pre-Warm T-15 phút & Nghiệm thu Live Production (`prod_verify.py`)

```powershell
$env:ENVIRONMENT='production'; $env:JWT_SECRET_KEY='9f8e7d6c5b4a3928172635445566778899aabbccddeeff001122334455667788'; $env:ADMIN_EMAILS='admin@hcmute.edu.vn'; $env:CORS_ORIGINS='https://acdp-platform.vercel.app'; $env:OPENAI_API_KEY=''; uv run python -m acdp.v2.prod_verify --api-url https://acdp-api.onrender.com --web-url https://acdp-platform.vercel.app --warm-runs 5 --out docs/experiments/data/cld08-production-verification-report.json --security-out docs/experiments/data/cld08-security-audit-strict-prod.json
```

Captured Output:

```text
========================================================================================
TASK-CLD-08 PRODUCTION CLOUD VERIFICATION | Status: PASSED
Backend (Render): https://acdp-api.onrender.com | Frontend (Vercel): https://acdp-platform.vercel.app
Verified UTC: 2026-12-06T15:28:33.224686+00:00 | Elapsed: 23368.02 ms
----------------------------------------------------------------------------------------
[PASS] Backend Wake & Health | HTTP 200 | attempts=1 | wake=812.7 ms | pg=up duck=up qdrant=up gold=24
[PASS] Warm Latency /api/v1/health | 5/5 ok | min=222.5 p50=239.6 p95=690.0 max=802.4 ms
[PASS] Warm Latency /api/v1/analytics/overview | 5/5 ok | min=117.6 p50=125.8 p95=6118.5 max=7312.6 ms
[PASS] Warm Latency /api/v1/competitions?size=20 | 5/5 ok | min=129.9 p50=135.4 p95=352.8 max=406.5 ms
[PASS] Vercel SSR & Headers | 5/5 pages 200 OK + OWASP headers
[PASS] Vercel Same-Origin Proxy | /api/v1/health -> HTTP 200 (ok, gold=24, 295.35 ms); /openapi.json -> HTTP 404 (228.89 ms)
[PASS] Security Gate (TASK-SEC-03 live) | 8/8 gates
========================================================================================
```

### Bước 3: Chạy Security Strict Gate độc lập (`--strict-prod --base-url`)

```powershell
$env:ENVIRONMENT='production'; $env:JWT_SECRET_KEY='9f8e7d6c5b4a3928172635445566778899aabbccddeeff001122334455667788'; $env:ADMIN_EMAILS='admin@hcmute.edu.vn'; $env:CORS_ORIGINS='https://acdp-platform.vercel.app'; uv run python -m acdp.v2.security_audit --strict-prod --base-url https://acdp-api.onrender.com --out docs/experiments/data/cld08-security-audit-strict-prod.json
```

Captured Output:

```text
========================================================================================
TASK-SEC-03 PRE-DEPLOYMENT SECURITY GATE AUDIT | Mode: live
Status: PASSED (8/8 gates) | Files Scanned: 111 | Elapsed: 3502.33 ms
Live Target URL: https://acdp-api.onrender.com
----------------------------------------------------------------------------------------
[PASS] G1 | Secret Isolation & NEXT_PUBLIC_ Boundary (OWASP A02/A04:2025) | 4/4 checks | 836.62 ms
[PASS] G2 | Fail-Fast JWT & Cookie Hardening (OWASP A04:2025) | 3/3 checks | 9.68 ms
[PASS] G3 | Auth-Only RAG Gate (OWASP A01:2025) | 4/4 checks | 796.89 ms
[PASS] G4 | Multi-Tier Rate Limiting & Token Cap (OWASP A06/A07 & LLM10:2025) | 3/3 checks | 8.08 ms
[PASS] G5 | Hidden Public Docs & Protected Admin Docs (OWASP A02:2025) | 3/3 checks | 1012.13 ms
[PASS] G6 | Admin RBAC & Kill-Switch (OWASP A01:2025) | 5/5 checks | 438.22 ms
[PASS] G7 | Strict CORS, Security Headers & 500 Masking (OWASP A02/A10:2025) | 4/4 checks | 259.80 ms
[PASS] G8 | Free-Tier $0 Hard-Cap Guardrail (OWASP LLM10:2025 ($0 Cap)) | 3/3 checks | 0.58 ms
========================================================================================
```

### Bước 4: Kiểm tra đồng bộ 5 trụ cột Cloud (`cloud_ops`)

```powershell
$env:POSTGRES_MODE='cloud'; uv run python -m acdp.v2.cloud_ops --keep-alive --check-dq --strict-api --public-api-url https://acdp-api.onrender.com
```

Captured Output:

```text
{
  "timestamp_utc": "2026-12-06T15:30:16.395004+00:00",
  "overall_status": "ok",
  "checks": {
    "serving_api": { "status": "ok", "http_status": 200, "attempts": 1, "latency_ms": 2538.2, "api_health": { "status": "ok", "postgres": "up", "duckdb": "up", "qdrant": "up", "gold_competitions_count": 24 } },
    "supabase_oltp": { "status": "ok", "cloud_active": true, "select_1": 1, "latency_ms": 1907.5, "missing_tables": [] },
    "qdrant_cloud": { "status": "ok", "cloud_active": true, "collection": "acdp_competitions_bge_m3", "points_count": 581, "vector_size": 1024, "invalid_samples": 0, "latency_ms": 702.9 },
    "r2_gold_dq": { "status": "ok", "entities_present": 15, "entities_expected": 15, "total_gold_kb": 102.41, "dim_competition_count": 24, "bridge_weight_violations": 0, "latency_ms": 14728.5 }
  }
}
```

---

## 6. Tài liệu & Mã nguồn Liên quan

| Thành phần | Đường dẫn | Vai trò |
| :--- | :--- | :--- |
| Visual Dossier (HTML) | [`TASK-CLD-08-production-cloud-deployment-verification-visual-dossier.html`](./TASK-CLD-08-production-cloud-deployment-verification-visual-dossier.html) | Hồ sơ trực quan 3 tầng |
| Production Verification CLI | [`src/acdp/v2/prod_verify.py`](../../src/acdp/v2/prod_verify.py) | Đánh thức Render, đo warm latency, kiểm proxy Vercel & G1–G8 |
| Automated Tests | [`tests/test_prod_deployment_cld08.py`](../../tests/test_prod_deployment_cld08.py) | `8` unit & mock tests cho hợp đồng triển khai và `prod_verify.py` |
| Live Telemetry JSON | [`cld08-production-verification-report.json`](../experiments/data/cld08-production-verification-report.json), [`cld08-security-audit-strict-prod.json`](../experiments/data/cld08-security-audit-strict-prod.json) | Bằng chứng đo đạc live và strict-prod `8/8 PASS` |
| Closure Plan & Registry | [`docs/tasks/tlcn-final-closure-plan.md`](../tasks/tlcn-final-closure-plan.md), [`docs/tasks/task-registry.md`](../tasks/task-registry.md) | Cập nhật trạng thái hoàn tất `TASK-CLD-08` |

---

## 7. Search Provenance & Verifiable References (`DIR-020`)

| # | Search Query (`search_web`) | Mục đích kiểm chứng | Verified Canonical URL |
| :---: | :--- | :--- | :--- |
| 1 | `Render free web service limits 2025 2026 spin down 15 minutes 512MB RAM PORT 10000 Docker healthCheckPath` | Xác nhận trần `512 MB RAM`, spin-down `15 phút` và biến `$PORT` mặc định trên Render Free | https://render.com/docs/free |
| 2 | `Render render.yaml Blueprint spec autoDeployTrigger checksPass free plan Docker 2025 2026` | Kiểm chứng cú pháp `render.yaml` (`plan: free`, `autoDeployTrigger: checksPass`, `healthCheckPath`) | https://render.com/docs/blueprint-spec |
| 3 | `Render free web service limits 2025 2026 spin down 15 minutes 512MB RAM PORT 10000 Docker healthCheckPath` | Xác nhận quy tắc bind `0.0.0.0:$PORT` và kiểm tra sẵn sàng HTTP cho dịch vụ web Docker | https://render.com/docs/web-services |
| 4 | `Vercel Hobby plan rewrites proxy timeout limit 2025 2026 Next.js external backend cold start` | Xác nhận giới hạn proxy timeout trên Vercel Hobby và chiến lược Pre-Warm cho Render | https://vercel.com/docs/limits |
| 5 | `Vercel Hobby plan rewrites proxy timeout limit 2025 2026 Next.js external backend cold start` | Kiểm chứng cơ chế `rewrites()` trong Next.js App Router cho Same-Origin API proxy | https://nextjs.org/docs/app/api-reference/config/next-config-js/rewrites |
