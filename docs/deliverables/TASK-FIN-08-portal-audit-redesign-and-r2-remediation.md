# `TASK-FIN-08`: Audit toàn diện web portal, redesign UI/UX, tối ưu SEO/CSP, sửa RAG Copilot và làm sạch dữ liệu backend / R2 / Qdrant

| Thuộc tính | Giá trị |
| :--- | :--- |
| Mã tác vụ | `TASK-FIN-08` (Cycle 12: TLCN Phase 1) |
| Trạng thái | Hoàn thành (`done`) |
| Ngày hoàn tất | `2027-01-02` |
| Phụ trách | Do Kien Hung (`darktheDE`) & Nguyen Van Quang Duy (`QuangDuyReal`) |
| Silver Delta Lake R2 | `s3://acdp-lakehouse/silver/delta/competitions` (Version `4`: `35` thực tế + `20` mô phỏng chuẩn hóa) |
| Qdrant Cloud | `acdp_competitions_bge_m3` (`55/55` khóa Gold `v4`, `480` điểm vector, `Missing=0`, `Orphans=0`) |
| Tệp Frontend chính | [`globals.css`](../../apps/web/app/globals.css), [`layout.tsx`](../../apps/web/app/layout.tsx), [`page.tsx`](../../apps/web/app/page.tsx), [`not-found.tsx`](../../apps/web/app/not-found.tsx), [`robots.ts`](../../apps/web/app/robots.ts), [`sitemap.ts`](../../apps/web/app/sitemap.ts), [`TopNav.tsx`](../../apps/web/components/layout/TopNav.tsx), [`CommandSearch.tsx`](../../apps/web/components/layout/CommandSearch.tsx), [`AppShell.tsx`](../../apps/web/components/layout/AppShell.tsx), [`FeaturedTabs.tsx`](../../apps/web/components/home/FeaturedTabs.tsx), [`HomeBentoGrid.tsx`](../../apps/web/components/home/HomeBentoGrid.tsx), [`CompetitionCard.tsx`](../../apps/web/components/competitions/CompetitionCard.tsx), [`FilterSidebar.tsx`](../../apps/web/components/competitions/FilterSidebar.tsx), [`CopilotWorkspace.tsx`](../../apps/web/components/copilot/CopilotWorkspace.tsx), [`dashboard/page.tsx`](../../apps/web/app/dashboard/page.tsx), [`competitions/page.tsx`](../../apps/web/app/competitions/page.tsx), [`[key]/page.tsx`](../../apps/web/app/competitions/%5Bkey%5D/page.tsx), [`next.config.ts`](../../apps/web/next.config.ts) |
| Tệp Backend & Test chính | [`gold_star_schema.py`](../../src/acdp/v2/gold_star_schema.py), [`mock_seed.py`](../../src/acdp/v2/mock_seed.py), [`gold_queries.py`](../../src/acdp/api/services/gold_queries.py), [`rag_service.py`](../../src/acdp/api/services/rag_service.py), [`analytics.py`](../../src/acdp/api/routers/analytics.py), [`competitions.py`](../../src/acdp/api/routers/competitions.py), [`openapi.json`](../../openapi.json), [`test_pipeline_audit_fin04.py`](../../tests/test_pipeline_audit_fin04.py), [`test_rag_qa07_gate.py`](../../tests/test_rag_qa07_gate.py), [`test_frontend_ux_and_root_sync.py`](../../tests/test_frontend_ux_and_root_sync.py) |

---

## 1. Tóm tắt điều hành và danh mục cải tiến FE / BE / R2

Tác vụ này giải quyết đồng bộ kết quả kiểm toán trực tiếp trang production `https://acdp-platform.vercel.app/` (`24` hạng mục FE UI/UX, chức năng, nội dung, SEO và dữ liệu) thành bốn nhóm nâng cấp hoàn chỉnh, bảo toàn thương hiệu trung tính và tương thích ngược toàn bộ hợp đồng API.

| Trụ cột | Vấn đề gốc phát hiện | Giải pháp đã triển khai | Tệp tiêu biểu |
| :--- | :--- | :--- | :--- |
| **1. Sửa lỗi UI/UX & logic FE** | Biểu đồ Donut cắt cụt và tràn ngang `580/390` trên mobile `/dashboard`; trục X `SeasonalityChart` lặp nhãn `07/26`, `08/26`; badge `Đối tác / Tài trợ` gãy 4 dòng; nút `CompetitionCard` rớt 2 dòng; lỗi console `401 /api/v1/auth/refresh` ở mọi route; mất trạng thái `BookmarkButton` sau reload; mất ngữ cảnh sau login; thiếu trang 404 tiếng Việt; tương phản nút Swagger Dark Mode kém | Mở khóa chiều cao mobile và thêm `min-w-0` tại `ChartCard`/`OrganizerRanking`; gộp tháng giao kỳ ở `SeasonalityChart`; chuyển nút Lưu lên góc trên card và Việt hóa toàn bộ `mode`/`team_profile`/`DD/MM/YYYY`; thêm cờ phiên `localStorage` và `bookmarkedKeys` trong `AuthProvider`; giữ `?next=` an toàn ở `/login`; thêm `dark:text-slate-950` và `URL.revokeObjectURL` ở `/admin`; tạo `not-found.tsx` | [`ChartCard.tsx`](../../apps/web/components/charts/ChartCard.tsx), [`ModeDonutChart.tsx`](../../apps/web/components/charts/ModeDonutChart.tsx), [`SeasonalityChart.tsx`](../../apps/web/components/charts/SeasonalityChart.tsx), [`OrganizerRanking.tsx`](../../apps/web/components/charts/OrganizerRanking.tsx), [`CompetitionCard.tsx`](../../apps/web/components/competitions/CompetitionCard.tsx), [`auth-context.tsx`](../../apps/web/lib/auth-context.tsx), [`not-found.tsx`](../../apps/web/app/not-found.tsx) |
| **2. Redesign Shell, Hero & Bento Grid** | Header, Hero, trang chủ và Footer 1 dòng thiếu điểm neo thị giác; màn hình khách tại `/copilot` và `/teams` là login wall trống; `FilterSidebar` chưa tự áp dụng khi đổi select | Header kính mờ `h-16` kèm hộp tìm nhanh **`Ctrl+K` / `⌘K`** và User Dropdown; Split Asymmetric Hero 60/40 có Live Spotlight cuộc thi thật đang mở + thẻ hỏi nhanh AI; Ecosystem Strip top 8 đơn vị BTC; `FeaturedTabs` chống trùng cặp 2026/2027; lưới 5 lĩnh vực; Bento Grid 4 năng lực; Footer 4 cột kèm trạng thái hệ thống; nâng cấp login wall 2 cột và auto-apply bộ lọc | [`TopNav.tsx`](../../apps/web/components/layout/TopNav.tsx), [`CommandSearch.tsx`](../../apps/web/components/layout/CommandSearch.tsx), [`AppShell.tsx`](../../apps/web/components/layout/AppShell.tsx), [`page.tsx`](../../apps/web/app/page.tsx), [`FeaturedTabs.tsx`](../../apps/web/components/home/FeaturedTabs.tsx), [`HomeBentoGrid.tsx`](../../apps/web/components/home/HomeBentoGrid.tsx), [`FilterSidebar.tsx`](../../apps/web/components/competitions/FilterSidebar.tsx) |
| **3. SEO, Caching & Bảo mật CSP** | `/robots.txt` và `/sitemap.xml` trả `404`; thiếu Open Graph/canonical/title động; toàn bộ trang công khai dùng `cache: "no-store"`; thiếu header `Content-Security-Policy` | Thêm `robots.ts`, `sitemap.ts` (an toàn build offline), `metadataBase`/OG/Twitter/canonical ở `layout.tsx`, `generateMetadata` động trên `/competitions/[key]`, metadata layout riêng cho `/login`, `/teams`, `/bookmarks`, `/profile`, `/admin` (`noindex`); bật `next: { revalidate: 120 }`; cấu hình CSP header (`connect-src 'self' https:` trên Vercel) | [`layout.tsx`](../../apps/web/app/layout.tsx), [`robots.ts`](../../apps/web/app/robots.ts), [`sitemap.ts`](../../apps/web/app/sitemap.ts), [`api-client.ts`](../../apps/web/lib/api-client.ts), [`next.config.ts`](../../apps/web/next.config.ts) |
| **4. Backend, `include_simulated` & R2 Rebuild** | Trộn 20 bản `(Mô phỏng 2027)` vào KPI tổng làm double-count; `Qualcomm` (`December 2026`) và `DS2S` (`None`, năm 2026) chưa tự đóng; mốc hạn mock data chồng lấn và lệch số mùa/tháng đầu tên; `SETA` trỏ microsite `502` | Mở rộng `_parse_expiry_date` (`December 2026`, `tháng 12 năm 2026`) và tự đóng năm cũ không hạn; chỉnh `mock_seed.py` tách chặt hạn `open` Q1 2027 < `upcoming` Q2–Q3 2027, tăng số mùa (`mùa 4 → 5`, `lần thứ 35 → 36`), đồng bộ tháng đầu tên; thêm `include_simulated` mặc định `true` ở API và mặc định ẩn mô phỏng trên `/dashboard` & KPI trang chủ; thay URL `502` của SETA bằng bài `ybox.vn` `200 OK`; rebuild Silver Delta `v4`, 3 Silver Parquets và 15 Gold Parquets trên R2 | [`gold_star_schema.py`](../../src/acdp/v2/gold_star_schema.py), [`mock_seed.py`](../../src/acdp/v2/mock_seed.py), [`gold_queries.py`](../../src/acdp/api/services/gold_queries.py), [`analytics.py`](../../src/acdp/api/routers/analytics.py), [`competitions.py`](../../src/acdp/api/routers/competitions.py), [`openapi.json`](../../openapi.json) |
| **5. Sửa lỗi RAG Copilot false-abstention & Đồng bộ Qdrant Cloud `v4`** | Câu hỏi mẫu 1 (năm 1–2, miễn phí) bị từ chối sai khi `domain_filter` còn dính hoặc LLM quá cứng nhắc; câu hỏi mẫu 4 (ghép nhóm liên trường) bị xếp tụt khỏi top 6 và `grounded=False`; `is_abstention_answer()` xóa citation khi có lưu ý đầu câu; Qdrant lệch 7 khóa sau Silver Delta `v4` | Bổ sung Rule 5 vào `SYSTEM_PROMPT` cho tiêu chí sinh viên mở/liên trường; mở rộng `_NEEDS_SILVER_RULEBOOK` (`liên trường|khác trường|ghép nhóm|ghép đội`); cập nhật `_filter_catalog_by_query()` lọc bỏ chỉ năm 3–4 và chấm điểm `team_description` + `target_audience`; sửa `is_abstention_answer()` ưu tiên cấu trúc gạch đầu dòng + URL (`>= 220` ký tự); reset `domainFilter` khi tạo phiên mới/chọn câu hỏi gợi ý và thêm thanh `"Bỏ lọc (tất cả cuộc thi)"` trên `CopilotWorkspace.tsx`; nạp lại bản thiếu + dọn orphan trên Qdrant Cloud (`55/55`, `480` pts) | [`rag_service.py`](../../src/acdp/api/services/rag_service.py), [`CopilotWorkspace.tsx`](../../apps/web/components/copilot/CopilotWorkspace.tsx), [`test_rag_qa07_gate.py`](../../tests/test_rag_qa07_gate.py) |

---

## 2. Measured benchmarks và kiểm chứng trước / sau

| Chỉ số / hạng mục kiểm chứng | Trước `TASK-FIN-08` | Sau `TASK-FIN-08` | Kết luận |
| :--- | :---: | :---: | :--- |
| **Lỗi console `401 /api/v1/auth/refresh` (khách)** | `1` lỗi đỏ / mọi route | `0` lỗi đỏ | Khắc phục hoàn toàn bằng cờ phiên client |
| **Tràn ngang mobile `/dashboard` (`390×844`)** | `OverflowX=True` (`580/390`) & Donut cắt cụt | `OverflowX=False` (`390/390`) | Biểu đồ Donut hiển thị trọn vẹn, bảng BTC cuộn nội bộ |
| **Lỗi CSP trên `/competitions/[key]`** | Chặn local API khi test | `cspErrs=[]` (`0` vi phạm) | An toàn trên cả local preview lẫn Vercel prod |
| **Command Search (`Ctrl+K`)** | Chưa có | `CTRL+K_MODAL_OPEN=True` | Đóng/mở bàn phím mượt, gợi ý live cuộc thi |
| **SEO `/robots.txt` & `/sitemap.xml`** | HTTP `404` / `404` | HTTP `200` (`111 B`) / `200` (`13,968 B`) | Đầy đủ `canonical`, `og:title` động, `noindex` cho `/admin` |
| **Silver Delta Lake (`R2`)** | `v3` (`55` dòng, 22 hạn cũ chưa đóng) | `v4` (`55` dòng: `35` thật + `20` mô phỏng sạch) | `22` bản ghi thật hết hạn đã về `closed`; giữ lịch sử `v0..v4` |
| **Mốc hạn `mock_seed` 2027** | Chồng lấn tháng & lệch số mùa | `open=[2027-01-20..2027-03-27]` · `upcoming=[2027-05-05..2027-08-25]` | `Data for Life mùa 5`, `August 2027 DataDNA`, `lần thứ 36` |
| **Gold Star Schema (`15` Parquet R2)** | `total=55`, `open=14`, `10,087,383,680 VND` | `total=55`, `open=13` (`1` thật + `12` mock), `8,615,091,840 VND` | **`bridge_diff_vnd = 0.00`** |
| **Qdrant Cloud parity (`v4`)** | `48/55` (`7` missing, `7` orphan) | `55/55` (`480` pts, `Missing=0`, `Orphans=0`) | Đồng bộ 1-1 khóa `competition_key` với Gold `v4` |
| **RAG 4 câu hỏi mẫu (`/copilot`)** | Câu 1 lỗi khi dính `domain_filter`; câu 4 lỗi `grounded=False` | **4/4 `grounded=True`** (Gemini & Groq `qwen/qwen3.8-27b`) | Câu 1: `6` cits; câu 4: `1` cit (Gemini) / `4` cits (Groq) |
| **Kiểm thử tự động `pytest`** | Chưa có test mới cho `fin08` & RAG | **`36 passed, 8 warnings` (`11.48 s`)** | Gồm `rag_qa07_gate`, `rag_eval`, `fin04`, `frontend_ux` |
| **Kiểm tra kiểu & build Next.js `16.4.6`** | Chưa có các route SEO/404 mới | `tsc --noEmit`: `0` lỗi · `Compiled successfully in 1839ms` | `14` route (`/_not-found`, `/robots.txt`, `/sitemap.xml`) |

---

## 3. Manual test & advisor demo runbook

### Lệnh kiểm tra tự động và kiểm chứng R2 (PowerShell)

```powershell
uv run pytest tests/test_rag_qa07_gate.py tests/test_rag_eval.py tests/test_pipeline_audit_fin04.py tests/test_frontend_ux_and_root_sync.py
uv run python -m acdp.api.export_openapi
Set-Location apps/web; npm run typecheck; npm run build
uv run python -c "from acdp.v2 import gold_star_schema; print(gold_star_schema.verify_analytics_from_r2())"
```

### Kết quả thực tế đã ghi nhận (verbatim captured outputs)

```text
>> [DELTA COMMITTED] {'table_uri': 's3://acdp-lakehouse/silver/delta/competitions', 'version': 4, 'inserted': 55, 'updated': 0, 'unchanged': 0, 'total_rows': 55, 'committed': True, 'mode': 'overwrite'}
>> [R2 SILVER PARQUET ZSTD] 55 rows (53,364 bytes) -> s3://acdp-lakehouse/silver/competitions.parquet
>> [R2 SILVER PARQUET ZSTD] 140 rows (10,105 bytes) -> s3://acdp-lakehouse/silver/prizes.parquet
>> [R2 SILVER PARQUET ZSTD] 151 rows (14,568 bytes) -> s3://acdp-lakehouse/silver/timeline_stages.parquet
>> [R2 SYNC COMPLETE] 15 Gold Parquet objects active on R2.
>> [R2 VERIFY] {'total_competitions': 55, 'open_competitions': 13, 'total_prize_pool_vnd': 8615091840, 'free_participation_pct': 94.5, 'scholarship_competitions': 11, 'avg_team_size_max': 4.2, 'bridge_diff_vnd': 0.0}
FINAL PARITY: Gold=55 | Qdrant pts=480 | Qdrant unique keys=55 | Missing=0 | Orphans=0

36 passed, 8 warnings in 11.48s
[Prompt 1 | gemini] ctxs=1 | grounded=True | cits=6 | ms=3107
[Prompt 2 | gemini] ctxs=1 | grounded=True | cits=1 | ms=1776
[Prompt 3 | gemini] ctxs=1 | grounded=True | cits=1 | ms=1877
[Prompt 4 | gemini] ctxs=2 | grounded=True | cits=1 | ms=1630
[Groq qwen/qwen3.8-27b | Prompt 1] grounded=True | cits=6 | is_abs=False
[Groq qwen/qwen3.8-27b | Prompt 4] grounded=True | cits=4 | is_abs=False
▲ Next.js 16.4.6 (Turbopack) | Compiled successfully in 1839ms
DASHBOARD_390: scrollWidth=390 clientWidth=390 overflowX=False consoleErrs=0
DETAIL_1440: title=GEFE 2027 Humanlog Hackathon | ACDP scrollWidth=1440 clientWidth=1440 overflowX=False cspErrs=[]
SEO /robots.txt: HTTP 200 (111 bytes)
SEO /sitemap.xml: HTTP 200 (13968 bytes)
CTRL+K_MODAL_OPEN=True
```

### Kịch bản demo trực tiếp với giảng viên hướng dẫn

1. Mở trang chủ `/` trên cả Light Mode, Dark Mode và mobile `390×844` để trình bày Split Hero, Live Spotlight `GEFE 2027 Humanlog Hackathon`, tab *Sân chơi Nổi bật*, Bento Grid 4 năng lực và Footer 4 cột.
2. Nhấn **`Ctrl+K`** trên TopNav để gõ tìm nhanh cuộc thi (ví dụ `AI` hoặc `Zalo`) và chuyển nhanh giữa các phân hệ.
3. Mở `/dashboard` kiểm chứng mặc định **Dữ liệu thực tế** (`35` cuộc thi) và bật **Gồm mô phỏng 2027** (`55` cuộc thi) để cho thấy KPI và 4 biểu đồ tính toán nhất quán không double-counting.
4. Mở `/competitions`, tích **Ẩn bản mô phỏng 2027**, rồi vào chi tiết `GEFE 2027 Humanlog Hackathon` để đối chiếu chú thích quỹ giải thưởng học bổng `2.000.000.000 VNĐ` và đường dẫn nền tảng nộp bài có thể nhấp trực tiếp.
5. Mở `/copilot`, thử câu hỏi mẫu 1 (*sinh viên năm 1–2 và miễn phí tham gia*) và câu hỏi mẫu 4 (*AI / Data ghép nhóm liên trường*); thử chọn 1 cuộc thi ở bộ lọc bên trái để thấy thanh cảnh báo phạm vi kèm nút **"Bỏ lọc (tất cả cuộc thi)"**, sau đó bấm lại câu hỏi gợi ý để xác nhận phạm vi tự động reset và trả về trích dẫn hợp lệ.

---

## 4. Search provenance & verifiable references (`DIR-020`)

| Truy vấn tìm kiếm đã chạy | Tài liệu / chuẩn tham chiếu | URL chính thức đã kiểm chứng |
| :--- | :--- | :--- |
| `best competition hackathon platform UI UX design case study Devpost Unstop DoraHacks Kaggle Luma 2025 2026` | Devpost (nền tảng hackathon chuẩn thẻ & showcase dự án) | <https://devpost.com/> |
| `best competition hackathon platform UI UX design case study Devpost Unstop DoraHacks Kaggle Luma 2025 2026` | Unstop (tín hiệu hạn đăng ký & funnel thi đấu) | <https://unstop.com/> |
| `modern developer portal SaaS homepage hero section navbar footer design best practices case studies Linear Vercel Luma 2025 2026` | Linear (precision typography, hairline border, Command Search) | <https://linear.app/> |
| `modern developer portal SaaS homepage hero section navbar footer design best practices case studies Linear Vercel Luma 2025 2026` | Vercel (proof-through-demonstration & footer đa cột) | <https://vercel.com/> |
| `marketplace discovery portal homepage hero search UX bento grid card hierarchy footer design best practices 2025 2026` | Next.js App Router: `robots.ts`, `sitemap.ts`, `generateMetadata` | <https://nextjs.org/docs/app/getting-started/metadata-and-og-images> |
| `"Hack4Biz" 2026 British University Vietnam BUV official website competition` | Cổng thông tin British University Vietnam (BUV) | <https://www.buv.edu.vn/> |
| `"Olympic Tin học sinh viên" "68261" OR "cấp Đại học năm 2026" site:haui.edu.vn` | Cổng Olympic Tin học Sinh viên Việt Nam (`www.` sống `200 OK`) | <https://www.olp.vn/> |
| `ACDP Production Web Portal` | Giao diện triển khai thực tế trên Vercel | <https://acdp-platform.vercel.app/> |
