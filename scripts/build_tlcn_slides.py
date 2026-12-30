#!/usr/bin/env python3
"""
build_tlcn_slides.py - Generate final-ready 16-slide HTML defense deck (TASK-ACD-01).

Uses the exact original 1920x1080 background image (RTIC - HCMUTE.png), transparent
HCM-UTE logo at top-left, embedded architecture diagrams from report-diagrams/, real UI
screenshots (pic001.png, pic002.png), and verified project metrics. Zero external CDNs.

Usage:
    uv run python scripts/build_tlcn_slides.py
"""

from __future__ import annotations

import base64
import html
import io
import json
from pathlib import Path

from PIL import Image

# ==============================================================================
# Paths & Constants
# ==============================================================================
ROOT = Path(__file__).resolve().parent.parent
REG_DIR = Path(r"D:\Code\final-thesis\Quy dinh bao cao")
TEMPLATE_BG_PNG = REG_DIR / "RTIC - HCMUTE.png"
UI_PIC_STATS = REG_DIR / "pic001.png"
UI_PIC_HOME = REG_DIR / "pic002.png"
HCMUTE_LOGO_PNG = ROOT / "docs" / "assets" / "hcmute_logo.png"
DIAGRAMS_DIR = ROOT / "report-diagrams"
OUTPUT_HTML = ROOT / "docs" / "academic" / "Slide_BaoVe_TLCN.html"

LIVE_PORTAL_URL = "https://acdp-platform.vercel.app"
ADVISOR_NAME = "ThS. Trần Quang Khải"
ADVISOR_EMAIL = "khaitq@hcmute.edu.vn"
STUDENT_1_NAME = "Đỗ Kiến Hưng"
STUDENT_1_EMAIL = "23133030@student.hcmute.edu.vn"
STUDENT_2_NAME = "Nguyễn Văn Quang Duy"
STUDENT_2_EMAIL = "23110086@student.hcmute.edu.vn"
REPORT_DATE = "TP. Hồ Chí Minh, ngày 03 tháng 01 năm 2027"

# ==============================================================================
# Verified Results (Slide 12)
# ==============================================================================
METRIC_ROWS_DE: list[tuple[str, str]] = [
    ("Lớp Đồng (Bronze)", "38 tệp HTML gốc (~18 MB), kiểm tra SHA-256 đạt 100%"),
    ("Lớp Bạc (Silver)", "25 cuộc thi thật + 20 mẫu thử 2027 = 45 cuộc thi chuẩn hóa"),
    ("Delta Lake (Silver)", "3 phiên bản (v0 → v2), hỗ trợ gộp dữ liệu và khôi phục"),
    ("Lớp Vàng (Gold)", "15 bảng Parquet, tổng giải thưởng 7,84 tỷ VNĐ, đọc qua bộ nhớ đệm < 1 ms"),
]

METRIC_ROWS_APP: list[tuple[str, str]] = [
    ("Trợ lý thể lệ (RAG cơ bản)", "488 đoạn văn bản (khớp 45/45 cuộc thi), gắn nguồn URL gốc"),
    ("Giao diện & thống kê", "12 cuộc thi đang mở, 93% miễn phí, 7 cuộc thi có học bổng"),
    ("Cổng Web & API", "Phản hồi trung bình khoảng 100–200 ms, chi phí đám mây 0 đồng/tháng"),
    ("Kiểm thử tự động", "Hơn 220 kịch bản kiểm thử đạt 100%"),
]

# ==============================================================================
# Speaker Notes (keyboard shortcut: N)
# ==============================================================================
SPEAKER_NOTES: list[dict[str, str]] = [
    {
        "presenter": "Hưng / Duy",
        "time": "0.5 phút",
        "notes": "Chào Hội đồng và ThS. Trần Quang Khải. Giới thiệu tên đề tài và thời gian báo cáo ngày 03/01/2027.",
    },
    {
        "presenter": "Duy",
        "time": "0.5 phút",
        "notes": "Giới thiệu giảng viên hướng dẫn (khaitq@hcmute.edu.vn) và hai sinh viên thực hiện kèm phân công công việc chính.",
    },
    {
        "presenter": "Duy",
        "time": "",
        "notes": "Điểm qua 5 phần trình bày chính trước khi đi vào nội dung chi tiết.",
    },
    {
        "presenter": "Duy",
        "time": "1.0 phút",
        "notes": "Nêu 4 khó khăn thực tế sinh viên gặp phải khi tìm cuộc thi, đọc thể lệ, lập đội và xem thống kê.",
    },
    {
        "presenter": "Duy",
        "time": "1.0 phút",
        "notes": "Nêu mục tiêu hoàn thiện trong 15 tuần và ranh giới rõ giữa Tiểu luận chuyên ngành với Khóa luận tốt nghiệp.",
    },
    {
        "presenter": "Hưng & Duy",
        "time": "1.5 phút",
        "notes": "Giải thích sơ đồ tổng thể theo hướng Input → Xử lý → Output: thu thập web, lưu 3 tầng trên Cloudflare R2 và tách tải đọc/ghi.",
    },
    {
        "presenter": "Duy",
        "time": "1.0 phút",
        "notes": "Lớp Đồng: nhận danh sách URL/Sitemap/RSS, lọc trùng và kiểm tra ETag, tải trang bằng Crawl4AI, lưu HTML gốc kèm mã băm SHA-256 trên R2.",
    },
    {
        "presenter": "Hưng",
        "time": "1.5 phút",
        "notes": "Lớp Bạc: chuyển HTML sang Markdown, lọc đúng phạm vi, trích xuất dữ liệu theo mẫu, gộp bài trùng, kiểm tra điều kiện và lưu phiên bản bằng Delta Lake.",
    },
    {
        "presenter": "Hưng",
        "time": "1.0 phút",
        "notes": "Lớp Vàng: đọc 3 bảng lớp Bạc bằng DuckDB, chia trọng số 1/n để không cộng trùng giải thưởng, xuất 9 bảng lõi và 6 bảng tổng hợp.",
    },
    {
        "presenter": "Duy",
        "time": "1.5 phút",
        "notes": "Phần AI giữ cơ bản: dùng quy trình RAG có sẵn trên văn bản thể lệ sạch và thông tin cuộc thi để trả lời kèm link gốc.",
    },
    {
        "presenter": "Hưng",
        "time": "1.0 phút",
        "notes": "Tách riêng dữ liệu thống kê (DuckDB chỉ đọc) và dữ liệu người dùng (PostgreSQL 18, 8 bảng), phục vụ qua API và trang web Next.js.",
    },
    {
        "presenter": "Duy & Hưng",
        "time": "1.5 phút",
        "notes": "Trình bày số liệu thực tế đã chạy trên hệ thống: 38 HTML gốc, 45 cuộc thi chuẩn hóa, 7,84 tỷ VNĐ, 488 đoạn văn bản và hơn 220 bài kiểm thử đạt.",
    },
    {
        "presenter": "Hưng & Duy",
        "time": "",
        "notes": "Chạy thử trực tiếp các chức năng chính trên https://acdp-platform.vercel.app.",
    },
    {
        "presenter": "Hưng & Duy",
        "time": "1.0 phút",
        "notes": "Tóm tắt kết quả chính, nói rõ hạn chế hiện tại và hướng làm tiếp cho Khóa luận tốt nghiệp.",
    },
    {
        "presenter": "—",
        "time": "0.25 phút",
        "notes": "Danh sách 10 tài liệu tham khảo chính đánh số liên tục [1]–[10].",
    },
    {
        "presenter": "Hưng & Duy",
        "time": "0.25 phút",
        "notes": "Cảm ơn Hội đồng và thầy Khải. Mời Hội đồng đặt câu hỏi.",
    },
]


# ==============================================================================
# Asset Helpers
# ==============================================================================
def encode_png_bytes(data: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def load_raw_png_b64(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Required asset not found: {path}")
    return encode_png_bytes(path.read_bytes())


def load_resized_png_b64(
    path: Path,
    max_width: int | None = None,
    max_height: int | None = None,
) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Required asset not found: {path}")
    with Image.open(path) as img:
        img = img.convert("RGBA") if img.mode in ("RGBA", "LA", "P") else img.convert("RGB")
        w, h = img.size
        scale = 1.0
        if max_width and w > max_width:
            scale = min(scale, max_width / w)
        if max_height and h > max_height:
            scale = min(scale, max_height / h)
        if scale < 1.0:
            new_size = (max(1, round(w * scale)), max(1, round(h * scale)))
            img = img.resize(new_size, Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        return encode_png_bytes(buf.getvalue())


def esc(text: str) -> str:
    return html.escape(text, quote=True)


# ==============================================================================
# Shared Slide Chrome Components
# ==============================================================================
def render_header(title: str, subtitle: str | None = None) -> str:
    sub_html = f'<p class="s-subtitle">{esc(subtitle)}</p>' if subtitle else ""
    return f"""
      <header class="s-header">
        <h1 class="s-title">{esc(title)}</h1>
        <div class="s-title-rule"></div>
        {sub_html}
      </header>
    """


def render_footer(slide_num: int, total_slides: int) -> str:
    return f'<footer class="s-footer">{slide_num:02d} / {total_slides:02d}</footer>'


def render_ipo_bar(input_items: list[str], process_items: list[str], output_items: list[str]) -> str:
    def join_kw(items: list[str]) -> str:
        return " &nbsp;&bull;&nbsp; ".join(esc(it) for it in items)

    return f"""
      <div class="ipo-bar">
        <div class="ipo-zone">
          <div class="ipo-heading">INPUT</div>
          <div class="ipo-keywords">{join_kw(input_items)}</div>
        </div>
        <div class="ipo-sep" aria-hidden="true">&rarr;</div>
        <div class="ipo-zone ipo-zone-mid">
          <div class="ipo-heading">XỬ LÝ</div>
          <div class="ipo-keywords">{join_kw(process_items)}</div>
        </div>
        <div class="ipo-sep" aria-hidden="true">&rarr;</div>
        <div class="ipo-zone">
          <div class="ipo-heading">OUTPUT</div>
          <div class="ipo-keywords">{join_kw(output_items)}</div>
        </div>
      </div>
    """


def render_diagram_slide(
    slide_num: int,
    total_slides: int,
    title: str,
    subtitle: str,
    diagram_b64: str,
    caption: str,
    input_items: list[str],
    process_items: list[str],
    output_items: list[str],
) -> str:
    return f"""
    <section class="slide" data-slide="{slide_num}" aria-label="Slide {slide_num}: {esc(title)}">
      {render_header(title, subtitle)}
      <main class="s-body-diagram">
        <figure class="diagram-frame">
          <img class="diagram-img" src="{diagram_b64}" alt="{esc(caption)}" />
          <figcaption class="diagram-caption">{esc(caption)}</figcaption>
        </figure>
        {render_ipo_bar(input_items, process_items, output_items)}
      </main>
      {render_footer(slide_num, total_slides)}
    </section>
    """


# ==============================================================================
# Build All 16 Slides
# ==============================================================================
def build_all_slides(
    diagrams: dict[str, str],
    hcmute_logo_b64: str,
    pic_home_b64: str,
    pic_stats_b64: str,
) -> str:
    total = 16
    slides: list[str] = []

    # ------------------------------------------------------------------
    # SLIDE 01: Trang bìa
    # ------------------------------------------------------------------
    slides.append(f"""
    <section class="slide active" data-slide="1" aria-label="Slide 1: Trang bìa">
      <img class="hcmute-corner-logo" src="{hcmute_logo_b64}" alt="Logo Trường Đại học Công nghệ Kỹ thuật TP.HCM" />
      <main class="cover-main">
        <div class="cover-inst">
          <div class="cover-univ">TRƯỜNG ĐẠI HỌC CÔNG NGHỆ KỸ THUẬT TP.HCM</div>
          <div class="cover-faculty">KHOA CÔNG NGHỆ THÔNG TIN &mdash; BỘ MÔN HỆ THỐNG THÔNG TIN</div>
        </div>

        <div class="cover-tag">BÁO CÁO TIỂU LUẬN CHUYÊN NGÀNH</div>
        <div class="cover-rule"></div>

        <h1 class="cover-title-vi">
          Xây dựng hệ thống thu thập, xử lý dữ liệu và nền tảng hỗ trợ sinh viên tham gia các cuộc thi học thuật, công nghệ
        </h1>
        <p class="cover-title-en">
          Building a Data Pipeline and Platform for Academic Competition Discovery, Knowledge Management, and Teammate Recommendation
        </p>

        <div class="cover-people">
          <div class="cp-block">
            <div class="cp-label">Giảng viên hướng dẫn</div>
            <div class="cp-line"><strong>{esc(ADVISOR_NAME)}</strong> &mdash; {esc(ADVISOR_EMAIL)}</div>
          </div>
          <div class="cp-block">
            <div class="cp-label">Sinh viên thực hiện</div>
            <div class="cp-line"><strong>{esc(STUDENT_1_NAME)}</strong> &mdash; {esc(STUDENT_1_EMAIL)}</div>
            <div class="cp-line"><strong>{esc(STUDENT_2_NAME)}</strong> &mdash; {esc(STUDENT_2_EMAIL)}</div>
          </div>
        </div>

        <div class="cover-date">{esc(REPORT_DATE)}</div>
      </main>
      {render_footer(1, total)}
    </section>
    """)

    # ------------------------------------------------------------------
    # SLIDE 02: Giảng viên hướng dẫn & Nhóm thực hiện
    # ------------------------------------------------------------------
    slides.append(f"""
    <section class="slide" data-slide="2" aria-label="Slide 2: Giảng viên hướng dẫn và nhóm thực hiện">
      {render_header(
          "Giảng viên hướng dẫn & Nhóm thực hiện",
          "Khóa 2023–2027, ngành Kỹ thuật Dữ liệu",
      )}
      <main class="s-body-text">
        <div class="info-grid-2">
          <div>
            <div class="info-label">Giảng viên hướng dẫn</div>
            <div class="info-name">{esc(ADVISOR_NAME)}</div>
            <div class="info-meta">Bộ môn Hệ Thống Thông Tin, Khoa CNTT</div>
            <div class="info-meta">{esc(ADVISOR_EMAIL)}</div>
          </div>
          <div>
            <div class="info-label">Sinh viên thực hiện</div>
            <div class="info-student-row"><strong>{esc(STUDENT_1_NAME)}</strong> &mdash; {esc(STUDENT_1_EMAIL)}</div>
            <div class="info-student-row"><strong>{esc(STUDENT_2_NAME)}</strong> &mdash; {esc(STUDENT_2_EMAIL)}</div>
          </div>
        </div>

        <h2 class="sub-heading">Phân công công việc</h2>
        <table class="acad-table">
          <thead>
            <tr>
              <th style="width: 24%;">Hạng mục</th>
              <th style="width: 38%;">{esc(STUDENT_2_NAME)}</th>
              <th style="width: 38%;">{esc(STUDENT_1_NAME)}</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Thu thập &amp; Lớp Đồng</td>
              <td>Khởi tạo dự án, thu thập bộ mẫu đầu tiên và tải dữ liệu lên Cloudflare R2</td>
              <td>Tìm nguồn tự động, lưu HTML gốc, kiểm tra SHA-256 và tránh ghi đè dữ liệu</td>
            </tr>
            <tr>
              <td>Lớp Bạc &amp; Kiểm tra</td>
              <td>Xây dựng cấu trúc thông tin cuộc thi, giải thưởng, lịch trình và trích xuất dữ liệu</td>
              <td>Kết hợp luật lọc và trích xuất theo mẫu, gộp bài trùng và tích hợp Delta Lake</td>
            </tr>
            <tr>
              <td>Lớp Vàng &amp; Tra cứu</td>
              <td>Chuyển luồng đọc ghi sang Cloudflare R2 và tích hợp tra cứu cơ bản với Qdrant</td>
              <td>Thiết kế bảng thống kê hình sao, đối soát số liệu và tạo bộ nhớ đệm</td>
            </tr>
            <tr>
              <td>Trang web &amp; Triển khai</td>
              <td>Soạn thảo báo cáo nền và vẽ bộ sơ đồ kiến trúc ban đầu</td>
              <td>Xây dựng máy chủ API, cơ sở dữ liệu người dùng, giao diện web và đưa lên mạng</td>
            </tr>
          </tbody>
        </table>
      </main>
      {render_footer(2, total)}
    </section>
    """)

    # ------------------------------------------------------------------
    # SLIDE 03: Nội dung trình bày
    # ------------------------------------------------------------------
    agenda_rows = [
        ("1", "Đặt vấn đề, mục tiêu & phạm vi", "Slide 04–05", "Bốn khó khăn thực tế và giới hạn thực hiện trong 15 tuần"),
        ("2", "Kiến trúc & các tầng xử lý dữ liệu", "Slide 06–09", "Tổng quan hệ thống, lớp Đồng, lớp Bạc (Delta Lake) và lớp Vàng"),
        ("3", "Tra cứu thể lệ & trang web phục vụ", "Slide 10–11", "Hỏi đáp cơ bản trên dữ liệu sạch và cơ sở dữ liệu người dùng"),
        ("4", "Kết quả đạt được & chạy thử hệ thống", "Slide 12–13", "Số liệu thực tế và minh họa hệ thống trực tiếp"),
        ("5", "Kết luận, hạn chế & hướng làm tiếp", "Slide 14–16", "Tổng kết, những điểm còn thiếu và tài liệu tham khảo"),
    ]
    agenda_html = "\n".join(
        f"""
        <div class="agenda-item">
          <div class="agenda-idx">{num}</div>
          <div class="agenda-text">
            <div class="agenda-head">{esc(head)}</div>
            <div class="agenda-sub">{esc(sub)}</div>
          </div>
          <div class="agenda-range">{esc(srange)}</div>
        </div>
        """
        for num, head, srange, sub in agenda_rows
    )
    slides.append(f"""
    <section class="slide" data-slide="3" aria-label="Slide 3: Nội dung trình bày">
      {render_header("Nội dung trình bày")}
      <main class="s-body-text">
        <div class="agenda-wrap">{agenda_html}</div>
      </main>
      {render_footer(3, total)}
    </section>
    """)

    # ------------------------------------------------------------------
    # SLIDE 04: Đặt vấn đề
    # ------------------------------------------------------------------
    slides.append(f"""
    <section class="slide" data-slide="4" aria-label="Slide 4: Đặt vấn đề">
      {render_header(
          "Đặt vấn đề",
          "Bốn khó khăn thường gặp khi sinh viên tìm và tham gia cuộc thi công nghệ",
      )}
      <main class="s-body-text">
        <div class="grid-2x2-flat">
          <div class="flat-cell">
            <div class="cell-idx">01</div>
            <h2 class="cell-title">Thông tin nằm rời rạc</h2>
            <p class="cell-desc">Bài đăng nằm trên nhiều trang web, tin tức và mạng xã hội nên sinh viên dễ bỏ lỡ hạn đăng ký.</p>
          </div>
          <div class="flat-cell">
            <div class="cell-idx">02</div>
            <h2 class="cell-title">Thể lệ dài và khó đọc</h2>
            <p class="cell-desc">Quy định số lượng thành viên, đối tượng thi và giải thưởng viết tự do, mất nhiều thời gian tra cứu.</p>
          </div>
          <div class="flat-cell">
            <div class="cell-idx">03</div>
            <h2 class="cell-title">Khó lập đội và báo cáo</h2>
            <p class="cell-desc">Sinh viên chưa có chỗ lưu hồ sơ, lập đội và tổng hợp thông tin cuộc thi gọn gàng để gửi giảng viên.</p>
          </div>
          <div class="flat-cell">
            <div class="cell-idx">04</div>
            <h2 class="cell-title">Thiếu số liệu tổng hợp</h2>
            <p class="cell-desc">Chưa có nơi xem nhanh số cuộc thi theo lĩnh vực, lệ phí hay thời điểm mở đăng ký trong năm.</p>
          </div>
        </div>

        <div class="audience-line">
          <strong>Đối tượng sử dụng:</strong>
          Sinh viên &nbsp;&bull;&nbsp; Trưởng nhóm dự thi &nbsp;&bull;&nbsp; Giảng viên hướng dẫn &nbsp;&bull;&nbsp; Quản trị viên
        </div>
      </main>
      {render_footer(4, total)}
    </section>
    """)

    # ------------------------------------------------------------------
    # SLIDE 05: Mục tiêu & Phạm vi đề tài
    # ------------------------------------------------------------------
    slides.append(f"""
    <section class="slide" data-slide="5" aria-label="Slide 5: Mục tiêu và phạm vi đề tài">
      {render_header(
          "Mục tiêu & Phạm vi đề tài",
          "Hoàn thiện luồng xử lý dữ liệu trong 15 tuần trên các dịch vụ đám mây miễn phí",
      )}
      <main class="s-body-text">
        <ul class="clean-bullets bullets-2col">
          <li>Tự động gom và làm sạch dữ liệu cuộc thi công nghệ</li>
          <li>Lưu dữ liệu 3 tầng trên Cloudflare R2 kèm Delta Lake</li>
          <li>Tách riêng kho đọc thống kê và cơ sở dữ liệu người dùng</li>
          <li>Hỗ trợ hỏi đáp thể lệ cơ bản kèm liên kết nguồn gốc</li>
        </ul>

        <h2 class="sub-heading" style="margin-top: 26px;">Phạm vi thực hiện</h2>
        <table class="acad-table">
          <thead>
            <tr>
              <th style="width: 24%;">Nội dung</th>
              <th style="width: 38%;">Tiểu luận chuyên ngành (15 tuần)</th>
              <th style="width: 38%;">Khóa luận tốt nghiệp (dự kiến)</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Nguồn dữ liệu</td>
              <td>Các cuộc thi CNTT, AI, Dữ liệu, An toàn thông tin (2025–2027) đã chọn lọc</td>
              <td>Mở rộng 100–500 cuộc thi và chạy cập nhật định kỳ</td>
            </tr>
            <tr>
              <td>Cách cập nhật</td>
              <td>Chạy thu thập khi cần và quản lý phiên bản bằng Delta Lake ở lớp Bạc</td>
              <td>Thêm nhập link duyệt tay và quản trị tạo, sửa, xóa cuộc thi</td>
            </tr>
            <tr>
              <td>Dữ liệu thống kê</td>
              <td>Lưu trạng thái mới nhất của từng cuộc thi để tra cứu và vẽ biểu đồ</td>
              <td>Lưu lịch sử thay đổi hạn nộp và gửi email nhắc hạn</td>
            </tr>
            <tr>
              <td>Đánh giá</td>
              <td>So sánh với các trang sẵn có và xin ý kiến giảng viên hướng dẫn</td>
              <td>Đưa vào dùng thử ở câu lạc bộ sinh viên và lấy ý kiến đánh giá</td>
            </tr>
          </tbody>
        </table>
      </main>
      {render_footer(5, total)}
    </section>
    """)

    # ------------------------------------------------------------------
    # SLIDE 06: Kiến trúc tổng thể hệ thống
    # ------------------------------------------------------------------
    slides.append(render_diagram_slide(
        6, total,
        title="Kiến trúc tổng thể hệ thống",
        subtitle="Dữ liệu đi qua 3 tầng lưu trữ trên Cloudflare R2 trước khi phục vụ tra cứu và trang web",
        diagram_b64=diagrams["overview"],
        caption="Hình 1. Sơ đồ tổng thể hệ thống",
        input_items=["Trang web cuộc thi", "RSS / Sitemap", "Danh sách URL"],
        process_items=["Thu thập trang web", "Lưu & làm sạch 3 tầng (R2)", "Tách đọc thống kê / ghi người dùng"],
        output_items=["Bảng thống kê (Parquet / DuckDB)", "Trang web tra cứu", "Hỏi đáp thể lệ"],
    ))

    # ------------------------------------------------------------------
    # SLIDE 07: Thu thập dữ liệu & Lớp Đồng (Bronze)
    # ------------------------------------------------------------------
    slides.append(render_diagram_slide(
        7, total,
        title="Thu thập dữ liệu & Lớp Đồng (Bronze)",
        subtitle="Tìm nguồn cuộc thi và giữ nguyên tệp HTML gốc để dễ kiểm tra hoặc xử lý lại",
        diagram_b64=diagrams["bronze"],
        caption="Hình 2. Luồng tìm nguồn và lưu dữ liệu lớp Đồng",
        input_items=["URL có sẵn", "Sitemap / RSS", "API tìm kiếm (giới hạn lượt)"],
        process_items=["Chuẩn hóa URL", "Lọc trang rác", "Kiểm tra ETag", "Tải bằng Crawl4AI", "Tạo mã SHA-256"],
        output_items=["Tệp HTML gốc không bị ghi đè", "Lưu trên R2 theo ngày"],
    ))

    # ------------------------------------------------------------------
    # SLIDE 08: Làm sạch dữ liệu & Lớp Bạc (Silver)
    # ------------------------------------------------------------------
    slides.append(render_diagram_slide(
        8, total,
        title="Làm sạch dữ liệu & Lớp Bạc (Silver)",
        subtitle="Chuyển HTML thô thành bảng dữ liệu rõ ràng, gộp bài trùng và lưu phiên bản bằng Delta Lake",
        diagram_b64=diagrams["silver"],
        caption="Hình 3. Luồng làm sạch, trích xuất, gộp trùng và kiểm tra ở lớp Bạc",
        input_items=["Tệp HTML gốc từ lớp Đồng"],
        process_items=["HTML sang Markdown", "Lọc chủ đề", "Tách theo mẫu", "Gộp bài trùng", "Kiểm tra lỗi", "Delta Lake"],
        output_items=["Văn bản Markdown sạch", "3 bảng dữ liệu: cuộc thi, giải thưởng, lịch trình"],
    ))

    # ------------------------------------------------------------------
    # SLIDE 09: Mô hình dữ liệu lớp Vàng (Gold)
    # ------------------------------------------------------------------
    slides.append(render_diagram_slide(
        9, total,
        title="Mô hình dữ liệu lớp Vàng (Gold)",
        subtitle="Tổ chức theo lược đồ hình sao để tính tổng giải thưởng chính xác và lọc nhanh",
        diagram_b64=diagrams["gold_erd"],
        caption="Hình 4. Lược đồ hình sao lớp Vàng (4 bảng chiều, 3 bảng sự kiện, 2 bảng nối)",
        input_items=["3 bảng chuẩn hóa từ lớp Bạc"],
        process_items=["Xử lý bằng DuckDB", "Gán khóa chính", "Chia tỷ lệ 1/n (tránh cộng trùng)", "Tính trạng thái theo ngày", "Bộ nhớ đệm"],
        output_items=["9 bảng lõi hình sao", "6 bảng tổng hợp cho thống kê"],
    ))

    # ------------------------------------------------------------------
    # SLIDE 10: Tra cứu thể lệ (RAG cơ bản)
    # ------------------------------------------------------------------
    slides.append(render_diagram_slide(
        10, total,
        title="Tra cứu thể lệ (RAG cơ bản)",
        subtitle="Dùng quy trình hỏi đáp cơ bản trên dữ liệu sạch để trả lời ngắn gọn kèm nguồn gốc",
        diagram_b64=diagrams["rag_basic"],
        caption="Hình 5. Quy trình hỏi đáp cơ bản trên dữ liệu đã làm sạch",
        input_items=["Văn bản thể lệ sạch (lớp Bạc)", "Thông tin cuộc thi (lớp Vàng)"],
        process_items=["Chia đoạn văn bản", "Lưu vector vào Qdrant", "Tìm đúng theo cuộc thi đang hỏi"],
        output_items=["Câu trả lời ngắn kèm link gốc", "Từ chối khi không có dữ liệu"],
    ))

    # ------------------------------------------------------------------
    # SLIDE 11: Cổng Web & Cơ sở dữ liệu người dùng
    # ------------------------------------------------------------------
    slides.append(render_diagram_slide(
        11, total,
        title="Cổng Web & Cơ sở dữ liệu người dùng",
        subtitle="Tách riêng kho đọc thống kê (DuckDB) và kho lưu tương tác người dùng (PostgreSQL 18)",
        diagram_b64=diagrams["serving"],
        caption="Hình 6. Kiến trúc lớp phục vụ và 8 bảng dữ liệu người dùng trên PostgreSQL 18",
        input_items=["Bảng thống kê lớp Vàng (chỉ đọc)", "Thao tác người dùng (hồ sơ, lập đội)"],
        process_items=["DuckDB đọc thống kê", "PostgreSQL 18 lưu tài khoản & đội thi", "Khóa dòng khi duyệt thành viên", "Kết nối qua API"],
        output_items=["Trang web Next.js & FastAPI", "Tìm kiếm, thống kê, hồ sơ, ghép đội, in phiếu A4"],
    ))

    # ------------------------------------------------------------------
    # SLIDE 12: Kết quả đạt được
    # ------------------------------------------------------------------
    de_rows = "\n".join(
        f"<tr><td><strong>{esc(k)}</strong></td><td>{esc(v)}</td></tr>"
        for k, v in METRIC_ROWS_DE
    )
    app_rows = "\n".join(
        f"<tr><td><strong>{esc(k)}</strong></td><td>{esc(v)}</td></tr>"
        for k, v in METRIC_ROWS_APP
    )
    slides.append(f"""
    <section class="slide" data-slide="12" aria-label="Slide 12: Kết quả đạt được">
      {render_header(
          "Kết quả đạt được",
          "Số liệu chạy thực tế trên hệ thống và dữ liệu lưu trên Cloudflare R2",
      )}
      <main class="s-body-text">
        <div class="results-grid">
          <div>
            <h2 class="sub-heading">1. Đường ống xử lý dữ liệu</h2>
            <table class="acad-table">
              <thead>
                <tr>
                  <th style="width: 34%;">Tầng dữ liệu</th>
                  <th style="width: 66%;">Kết quả ghi nhận</th>
                </tr>
              </thead>
              <tbody>{de_rows}</tbody>
            </table>
          </div>
          <div>
            <h2 class="sub-heading">2. Ứng dụng &amp; kiểm thử</h2>
            <table class="acad-table">
              <thead>
                <tr>
                  <th style="width: 36%;">Hạng mục</th>
                  <th style="width: 64%;">Kết quả ghi nhận</th>
                </tr>
              </thead>
              <tbody>{app_rows}</tbody>
            </table>
          </div>
        </div>

        <div class="kpi-row">
          <div class="kpi-item"><div class="kpi-num">45</div><div class="kpi-cap">Cuộc thi chuẩn hóa</div></div>
          <div class="kpi-item"><div class="kpi-num">7,84 tỷ</div><div class="kpi-cap">Tổng quỹ giải (VNĐ)</div></div>
          <div class="kpi-item"><div class="kpi-num">93%</div><div class="kpi-cap">Cuộc thi miễn phí</div></div>
          <div class="kpi-item"><div class="kpi-num">0 đồng</div><div class="kpi-cap">Chi phí đám mây/tháng</div></div>
        </div>
      </main>
      {render_footer(12, total)}
    </section>
    """)

    # ------------------------------------------------------------------
    # SLIDE 13: Demo hệ thống trực tiếp
    # ------------------------------------------------------------------
    slides.append(f"""
    <section class="slide" data-slide="13" aria-label="Slide 13: Demo hệ thống trực tiếp">
      {render_header(
          "Demo hệ thống trực tiếp",
          f"Địa chỉ chạy thử: {LIVE_PORTAL_URL}",
      )}
      <main class="s-body-demo">
        <div class="ui-grid-2">
          <figure class="ui-fig">
            <img class="ui-img" src="{pic_home_b64}" alt="Trang chủ và tìm kiếm cuộc thi" />
            <figcaption class="diagram-caption">Hình 7. Trang chủ và tìm kiếm cuộc thi</figcaption>
          </figure>
          <figure class="ui-fig">
            <img class="ui-img" src="{pic_stats_b64}" alt="Trang thống kê và xu hướng cuộc thi" />
            <figcaption class="diagram-caption">Hình 8. Trang thống kê và xu hướng cuộc thi</figcaption>
          </figure>
        </div>
      </main>
      {render_footer(13, total)}
    </section>
    """)

    # ------------------------------------------------------------------
    # SLIDE 14: Kết luận, Hạn chế & Hướng phát triển
    # ------------------------------------------------------------------
    slides.append(f"""
    <section class="slide" data-slide="14" aria-label="Slide 14: Kết luận, hạn chế và hướng phát triển">
      {render_header("Kết luận, Hạn chế & Hướng phát triển")}
      <main class="s-body-text">
        <div class="cols-3-clean">
          <div class="col-clean">
            <h2 class="col-heading">Đã làm được</h2>
            <ul class="clean-bullets">
              <li>Chạy thông luồng dữ liệu 3 tầng trên Cloudflare R2 miễn phí</li>
              <li>Lưu phiên bản và khôi phục dữ liệu bằng Delta Lake ở lớp Bạc</li>
              <li>Tách kho thống kê DuckDB và cơ sở dữ liệu người dùng PostgreSQL 18</li>
              <li>Đưa trang web tra cứu, thống kê, lập đội và hỏi đáp lên hoạt động</li>
            </ul>
          </div>
          <div class="col-divider" aria-hidden="true"></div>
          <div class="col-clean">
            <h2 class="col-heading">Còn hạn chế</h2>
            <ul class="clean-bullets">
              <li>Thu thập rộng còn vướng bản quyền và dễ lỗi khi web đổi giao diện</li>
              <li>Chưa lưu lịch sử thay đổi hạn đăng ký ở lớp Vàng</li>
              <li>Chưa có tính năng tự động gợi ý đồng đội theo kỹ năng</li>
              <li>Chưa cho đông đảo sinh viên dùng thử để lấy góp ý</li>
            </ul>
          </div>
          <div class="col-divider" aria-hidden="true"></div>
          <div class="col-clean">
            <h2 class="col-heading">Hướng làm tiếp</h2>
            <ul class="clean-bullets">
              <li>Thêm chức năng dán link để bóc tách nháp và duyệt trước khi đăng</li>
              <li>Làm trang thêm, sửa, ẩn cuộc thi đồng bộ với Delta Lake</li>
              <li>Mở rộng 100–500 cuộc thi, lưu lịch sử đổi hạn và gửi email nhắc</li>
              <li>Cho câu lạc bộ sinh viên dùng thử và cải thiện giao diện</li>
            </ul>
          </div>
        </div>
      </main>
      {render_footer(14, total)}
    </section>
    """)

    # ------------------------------------------------------------------
    # SLIDE 15: Tài liệu tham khảo
    # ------------------------------------------------------------------
    refs_left = [
        ("[1]", "Apache Software Foundation, Apache Parquet Documentation, parquet.apache.org."),
        ("[2]", "Armbrust, M. et al., “Delta Lake: High-Performance ACID Table Storage over Cloud Object Stores,” PVLDB, Vol. 13, No. 12, 2020, pp. 3411–3424."),
        ("[3]", "Armbrust, M. et al., “Lakehouse: A New Generation of Open Platforms that Unify Data Warehousing and Advanced Analytics,” CIDR 2021."),
        ("[4]", "Chakrabarti, S., van den Berg, M., & Dom, B., “Focused crawling: a new approach to topic-specific Web resource discovery,” Computer Networks, 1999."),
        ("[5]", "Cloudflare Developers, Cloudflare R2 — S3 API Compatibility, developers.cloudflare.com."),
    ]
    refs_right = [
        ("[6]", "Crawl4AI Documentation, Crawl4AI Official Documentation, docs.crawl4ai.com."),
        ("[7]", "Databricks Documentation, What is the Medallion Lakehouse Architecture?, docs.databricks.com."),
        ("[8]", "Kimball, R., & Ross, M., The Data Warehouse Toolkit: The Definitive Guide to Dimensional Modeling, 3rd ed., Wiley, 2013."),
        ("[9]", "Lewis, P. et al., “Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks,” NeurIPS, Vol. 33, 2020, pp. 9459–9474."),
        ("[10]", "Raasveldt, M., & Mühleisen, H., “DuckDB: an Embeddable Analytical Database,” ACM SIGMOD '19, 2019, pp. 1981–1984."),
    ]

    def fmt_refs(items: list[tuple[str, str]]) -> str:
        return "\n".join(
            f'<div class="ref-row"><span class="ref-num">{esc(idx)}</span><span>{esc(txt)}</span></div>'
            for idx, txt in items
        )

    slides.append(f"""
    <section class="slide" data-slide="15" aria-label="Slide 15: Tài liệu tham khảo">
      {render_header("Tài liệu tham khảo")}
      <main class="s-body-text">
        <div class="refs-2col">
          <div class="refs-list">{fmt_refs(refs_left)}</div>
          <div class="refs-list">{fmt_refs(refs_right)}</div>
        </div>
      </main>
      {render_footer(15, total)}
    </section>
    """)

    # ------------------------------------------------------------------
    # SLIDE 16: Cảm ơn & Hỏi đáp
    # ------------------------------------------------------------------
    slides.append(f"""
    <section class="slide" data-slide="16" aria-label="Slide 16: Cảm ơn và hỏi đáp">
      <img class="hcmute-corner-logo" src="{hcmute_logo_b64}" alt="Logo Trường Đại học Công nghệ Kỹ thuật TP.HCM" />
      <main class="thanks-main">
        <h1 class="thanks-heading">TRÂN TRỌNG CẢM ƠN</h1>
        <div class="cover-rule thanks-rule"></div>
        <p class="thanks-desc">
          Cảm ơn Quý Thầy/Cô trong Hội đồng và {esc(ADVISOR_NAME)} đã lắng nghe và góp ý cho nhóm.
        </p>
        <div class="thanks-qa">Kính mời Quý Thầy/Cô đặt câu hỏi</div>
        <div class="thanks-contact">
          <div><strong>{esc(STUDENT_1_NAME)}</strong> &mdash; {esc(STUDENT_1_EMAIL)}</div>
          <div><strong>{esc(STUDENT_2_NAME)}</strong> &mdash; {esc(STUDENT_2_EMAIL)}</div>
          <div class="thanks-url">{esc(LIVE_PORTAL_URL)}</div>
        </div>
      </main>
      {render_footer(16, total)}
    </section>
    """)

    return "\n".join(slides)


# ==============================================================================
# Full HTML Document (100% Offline, Exact Viewport Scaling)
# ==============================================================================
def build_html_document(slides_html: str, total_slides: int, bg_png_b64: str) -> str:
    notes_json = json.dumps(SPEAKER_NOTES, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Báo Cáo Tiểu Luận Chuyên Ngành — ACDP (HCM-UTE)</title>
  <style>
    :root {{
      --navy: #1F497D;
      --ink: #111827;
      --body: #1E293B;
      --muted: #475569;
      --line: #CBD5E1;
      --line-light: #E2E8F0;
      --font-main: 'Calibri', 'Segoe UI', Arial, sans-serif;
    }}

    * {{
      box-sizing: border-box;
      margin: 0;
      padding: 0;
    }}

    html, body {{
      width: 100vw;
      height: 100vh;
      margin: 0;
      padding: 0;
      overflow: hidden;
      background: #0F172A;
      font-family: var(--font-main);
      color: var(--ink);
      -webkit-font-smoothing: antialiased;
    }}

    #viewport {{
      position: fixed;
      inset: 0;
      width: 100vw;
      height: 100vh;
      overflow: hidden;
      background: #0F172A;
    }}

    #stage {{
      position: absolute;
      left: 50%;
      top: 50%;
      width: 1920px;
      height: 1080px;
      transform-origin: center center;
      transform: translate(-50%, -50%) scale(1);
      overflow: hidden;
      background: #FFFFFF;
    }}

    /* Exact original RTIC - HCMUTE.png background */
    .slide {{
      position: absolute;
      inset: 0;
      width: 1920px;
      height: 1080px;
      display: none;
      overflow: hidden;
      background-color: #FFFFFF;
      background-image: url('{bg_png_b64}');
      background-size: 100% 100%;
      background-repeat: no-repeat;
      background-position: center;
    }}

    .slide.active {{
      display: block;
    }}

    /* Transparent HCM-UTE logo at top-left (no box, no background) */
    .hcmute-corner-logo {{
      position: absolute;
      left: 66px;
      top: 28px;
      height: 148px;
      width: auto;
      display: block;
      z-index: 10;
    }}

    /* ---------- Shared Header & Footer ---------- */
    .s-header {{
      position: absolute;
      top: 42px;
      left: 112px;
      right: 260px; /* Keep clear of top-right FIT-HCMUTE logo */
      z-index: 10;
    }}

    .s-title {{
      font-size: 48px;
      font-weight: 700;
      line-height: 1.15;
      color: var(--navy);
    }}

    .s-title-rule {{
      width: 100%;
      height: 2px;
      background: var(--line);
      margin-top: 12px;
    }}

    .s-subtitle {{
      margin-top: 10px;
      font-size: 24px;
      color: var(--muted);
      line-height: 1.3;
    }}

    /* Bottom-center page number — clear of both corner diamonds */
    .s-footer {{
      position: absolute;
      bottom: 22px;
      left: 50%;
      transform: translateX(-50%);
      font-size: 20px;
      font-weight: 700;
      color: var(--navy);
      letter-spacing: 0.5px;
      z-index: 10;
    }}

    /* ---------- Content Zones (clear of logo & corner diamonds) ---------- */
    .s-body-text {{
      position: absolute;
      top: 196px;
      left: 112px;
      right: 112px;
      bottom: 108px;
      z-index: 10;
      display: flex;
      flex-direction: column;
      justify-content: center;
    }}

    .s-body-diagram {{
      position: absolute;
      top: 190px;
      left: 110px;
      right: 110px;
      bottom: 102px;
      z-index: 10;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }}

    /* ---------- Slide 01: Cover ---------- */
    .cover-main {{
      position: absolute;
      top: 72px;
      left: 150px;
      right: 150px;
      bottom: 92px;
      z-index: 10;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      text-align: center;
    }}

    .cover-inst {{
      margin-bottom: 36px;
    }}

    .cover-univ {{
      font-size: 30px;
      font-weight: 700;
      color: var(--navy);
      letter-spacing: 0.6px;
    }}

    .cover-faculty {{
      font-size: 24px;
      font-weight: 600;
      color: var(--body);
      margin-top: 6px;
      letter-spacing: 0.4px;
    }}

    .cover-tag {{
      font-size: 24px;
      font-weight: 700;
      color: var(--navy);
      letter-spacing: 1.6px;
      margin-bottom: 14px;
    }}

    .cover-rule {{
      width: 180px;
      height: 3px;
      background: var(--navy);
      margin: 0 auto 30px auto;
    }}

    .cover-title-vi {{
      font-size: 52px;
      font-weight: 700;
      color: var(--ink);
      line-height: 1.24;
      max-width: 1440px;
      margin-bottom: 22px;
      text-wrap: balance;
    }}

    .cover-title-en {{
      font-size: 25px;
      font-style: italic;
      color: var(--muted);
      line-height: 1.38;
      max-width: 1440px;
      margin-bottom: 42px;
      text-wrap: balance;
    }}

    .cover-people {{
      display: flex;
      flex-direction: column;
      gap: 18px;
      margin-bottom: 34px;
    }}

    .cp-label {{
      font-size: 19px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.8px;
      color: var(--navy);
      margin-bottom: 4px;
    }}

    .cp-line {{
      font-size: 27px;
      color: var(--ink);
      line-height: 1.45;
    }}

    .cover-date {{
      font-size: 23px;
      color: var(--body);
      font-style: italic;
    }}

    /* ---------- Shared Tables & Lists ---------- */
    .sub-heading {{
      font-size: 26px;
      font-weight: 700;
      color: var(--navy);
      margin-bottom: 14px;
    }}

    .acad-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 22px;
      line-height: 1.4;
      background: rgba(255, 255, 255, 0.72);
    }}

    .acad-table thead th {{
      text-align: left;
      font-size: 22px;
      font-weight: 700;
      color: var(--navy);
      padding: 13px 16px;
      border-top: 2px solid var(--navy);
      border-bottom: 2px solid var(--navy);
      background: rgba(31, 73, 125, 0.06);
    }}

    .acad-table tbody td {{
      padding: 15px 16px;
      border-bottom: 1px solid var(--line);
      color: var(--body);
      vertical-align: top;
    }}

    .acad-table tbody tr:last-child td {{
      border-bottom: 2px solid var(--navy);
    }}

    .clean-bullets {{
      list-style: disc;
      padding-left: 28px;
      font-size: 25px;
      line-height: 1.5;
      color: var(--body);
    }}

    .clean-bullets li {{
      margin-bottom: 12px;
    }}

    .clean-bullets li::marker {{
      color: var(--navy);
    }}

    .bullets-2col {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px 48px;
    }}

    .plain-note {{
      margin-top: 24px;
      font-size: 22px;
      color: var(--muted);
      border-top: 1px solid var(--line);
      padding-top: 14px;
    }}

    /* ---------- Slide 02: Team ---------- */
    .info-grid-2 {{
      display: grid;
      grid-template-columns: 1fr 1.15fr;
      gap: 56px;
      padding-bottom: 26px;
      margin-bottom: 28px;
      border-bottom: 1px solid var(--line);
    }}

    .info-label {{
      font-size: 19px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.8px;
      color: var(--navy);
      margin-bottom: 8px;
    }}

    .info-name {{
      font-size: 36px;
      font-weight: 700;
      color: var(--ink);
      margin-bottom: 6px;
    }}

    .info-meta {{
      font-size: 23px;
      color: var(--muted);
      line-height: 1.45;
    }}

    .info-student-row {{
      font-size: 26px;
      line-height: 1.65;
      color: var(--ink);
    }}

    /* ---------- Slide 03: Agenda ---------- */
    .agenda-wrap {{
      border-top: 2px solid var(--navy);
    }}

    .agenda-item {{
      display: flex;
      align-items: baseline;
      gap: 32px;
      padding: 28px 10px;
      border-bottom: 1px solid var(--line);
    }}

    .agenda-idx {{
      font-size: 36px;
      font-weight: 700;
      color: var(--navy);
      width: 48px;
      flex-shrink: 0;
    }}

    .agenda-text {{
      flex: 1;
    }}

    .agenda-head {{
      font-size: 33px;
      font-weight: 700;
      color: var(--ink);
      margin-bottom: 4px;
    }}

    .agenda-sub {{
      font-size: 24px;
      color: var(--muted);
    }}

    .agenda-range {{
      font-size: 23px;
      font-weight: 700;
      color: var(--navy);
      min-width: 150px;
      text-align: right;
    }}

    /* ---------- Slide 04: Problems ---------- */
    .grid-2x2-flat {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 48px 64px;
    }}

    .flat-cell {{
      border-top: 2.5px solid var(--navy);
      padding-top: 18px;
    }}

    .cell-idx {{
      font-size: 22px;
      font-weight: 700;
      color: var(--navy);
      margin-bottom: 6px;
    }}

    .cell-title {{
      font-size: 34px;
      font-weight: 700;
      color: var(--ink);
      margin-bottom: 10px;
    }}

    .cell-desc {{
      font-size: 26px;
      line-height: 1.48;
      color: var(--body);
    }}

    .audience-line {{
      margin-top: 48px;
      padding-top: 18px;
      border-top: 1px solid var(--line);
      font-size: 25px;
      color: var(--body);
    }}

    .audience-line strong {{
      color: var(--navy);
      margin-right: 10px;
    }}

    /* ---------- Slides 06-11: Diagrams + IPO ---------- */
    .diagram-frame {{
      flex: 1;
      min-height: 0;
      background: rgba(255, 255, 255, 0.96);
      border: 1px solid var(--line);
      border-radius: 4px;
      padding: 16px 22px 10px 22px;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
    }}

    .diagram-img {{
      width: 100%;
      flex: 1;
      min-height: 0;
      object-fit: contain;
      display: block;
    }}

    .diagram-caption {{
      margin-top: 8px;
      font-size: 20px;
      font-style: italic;
      color: var(--muted);
      flex-shrink: 0;
    }}

    .ipo-bar {{
      height: 140px;
      flex-shrink: 0;
      display: grid;
      grid-template-columns: 1fr 42px 1.65fr 42px 1.15fr;
      align-items: stretch;
      background: rgba(255, 255, 255, 0.94);
      border: 1px solid var(--line);
      border-top: 3px solid var(--navy);
      border-radius: 4px;
      margin: 0 44px; /* Clear bottom corner diamonds */
    }}

    .ipo-zone {{
      padding: 10px 20px;
      display: flex;
      flex-direction: column;
      justify-content: center;
      gap: 6px;
    }}

    .ipo-zone-mid {{
      border-left: 1px solid var(--line-light);
      border-right: 1px solid var(--line-light);
    }}

    .ipo-heading {{
      font-size: 18px;
      font-weight: 700;
      letter-spacing: 1.2px;
      color: var(--navy);
    }}

    .ipo-keywords {{
      font-size: 22px;
      color: var(--ink);
      line-height: 1.35;
    }}

    .ipo-sep {{
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 28px;
      font-weight: 700;
      color: var(--navy);
    }}

    /* ---------- Slide 12: Results ---------- */
    .results-grid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 44px;
    }}

    .kpi-row {{
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 28px;
      margin-top: 40px;
      padding-top: 28px;
      border-top: 1px solid var(--line);
    }}

    .kpi-item {{
      text-align: center;
    }}

    .kpi-num {{
      font-size: 46px;
      font-weight: 700;
      color: var(--navy);
      line-height: 1.1;
      margin-bottom: 6px;
    }}

    .kpi-cap {{
      font-size: 22px;
      color: var(--muted);
    }}

    /* ---------- Slide 13: Demo ---------- */
    .s-body-demo {{
      position: absolute;
      top: 196px;
      left: 100px;
      right: 100px;
      bottom: 104px;
      z-index: 10;
      display: flex;
      flex-direction: column;
      justify-content: center;
    }}

    .demo-steps {{
      font-size: 24px;
      color: var(--body);
      padding: 12px 22px;
      background: rgba(255, 255, 255, 0.92);
      border: 1px solid var(--line);
      border-left: 4px solid var(--navy);
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: center;
      gap: 18px;
    }}

    .demo-steps strong {{
      color: var(--navy);
    }}

    .demo-steps .sep {{
      color: #94A3B8;
    }}

    .ui-grid-2 {{
      flex: 1;
      min-height: 0;
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 28px;
      align-items: center;
    }}

    .ui-fig {{
      background: rgba(255, 255, 255, 0.96);
      border: 1px solid var(--line);
      border-radius: 4px;
      padding: 14px 16px 12px 16px;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      min-height: 0;
    }}

    .ui-img {{
      width: 100%;
      height: auto;
      display: block;
      border: 1px solid #1E293B;
      border-radius: 2px;
    }}

    .demo-backup {{
      margin-top: 0;
      padding-top: 10px;
      text-align: center;
      font-size: 21px;
    }}

    /* ---------- Slide 14: Conclusions ---------- */
    .cols-3-clean {{
      display: grid;
      grid-template-columns: 1fr 1px 1fr 1px 1fr;
      gap: 40px;
      align-items: start;
      border-top: 2.5px solid var(--navy);
      padding-top: 30px;
    }}

    .col-divider {{
      background: var(--line);
      min-height: 440px;
      height: 100%;
    }}

    .col-heading {{
      font-size: 32px;
      font-weight: 700;
      color: var(--navy);
      margin-bottom: 22px;
    }}

    .col-clean .clean-bullets {{
      font-size: 25px;
      line-height: 1.5;
    }}

    .col-clean .clean-bullets li {{
      margin-bottom: 20px;
    }}

    /* ---------- Slide 15: References ---------- */
    .refs-2col {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 56px;
      border-top: 2px solid var(--navy);
      border-bottom: 2px solid var(--navy);
      padding: 36px 0;
    }}

    .refs-list {{
      display: flex;
      flex-direction: column;
      gap: 26px;
    }}

    .ref-row {{
      display: flex;
      gap: 14px;
      font-size: 24px;
      line-height: 1.44;
      color: var(--body);
    }}

    .ref-num {{
      font-weight: 700;
      color: var(--navy);
      min-width: 52px;
      flex-shrink: 0;
    }}

    /* ---------- Slide 16: Thank You ---------- */
    .thanks-main {{
      position: absolute;
      top: 130px;
      left: 160px;
      right: 160px;
      bottom: 100px;
      z-index: 10;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      text-align: center;
    }}

    .thanks-heading {{
      font-size: 76px;
      font-weight: 700;
      color: var(--navy);
      letter-spacing: 1px;
      margin-bottom: 18px;
    }}

    .thanks-rule {{
      margin-bottom: 30px;
    }}

    .thanks-desc {{
      font-size: 30px;
      color: var(--body);
      line-height: 1.45;
      max-width: 1060px;
      margin-bottom: 28px;
    }}

    .thanks-qa {{
      font-size: 31px;
      font-weight: 700;
      color: var(--ink);
      margin-bottom: 40px;
    }}

    .thanks-contact {{
      font-size: 26px;
      line-height: 1.65;
      color: var(--ink);
    }}

    .thanks-url {{
      margin-top: 10px;
      font-weight: 700;
      color: var(--navy);
    }}

    /* ---------- Invisible-Until-Hover HUD ---------- */
    .hud-edge {{
      position: fixed;
      left: 0;
      right: 0;
      bottom: 0;
      height: 44px;
      display: flex;
      align-items: center;
      justify-content: center;
      z-index: 200;
      opacity: 0;
      transition: opacity 0.18s ease;
    }}

    .hud-edge:hover {{
      opacity: 1;
    }}

    .hud-bar {{
      display: flex;
      gap: 8px;
      background: rgba(15, 23, 42, 0.9);
      padding: 6px 12px;
      border-radius: 6px;
    }}

    .hud-btn {{
      background: transparent;
      color: #F8FAFC;
      border: 1px solid rgba(255, 255, 255, 0.3);
      border-radius: 4px;
      padding: 4px 10px;
      font-size: 13px;
      font-family: var(--font-main);
      cursor: pointer;
    }}

    #notes-drawer {{
      position: fixed;
      left: 50%;
      bottom: 24px;
      transform: translateX(-50%);
      width: min(920px, 92vw);
      background: rgba(15, 23, 42, 0.96);
      color: #F8FAFC;
      border: 1px solid rgba(148, 163, 184, 0.4);
      border-radius: 6px;
      padding: 16px 22px;
      z-index: 300;
      display: none;
    }}

    #notes-drawer.open {{
      display: block;
    }}

    .notes-meta {{
      font-size: 14px;
      color: #93C5FD;
      font-weight: 700;
      margin-bottom: 6px;
      display: flex;
      justify-content: space-between;
    }}

    .notes-body {{
      font-size: 16px;
      line-height: 1.5;
    }}

    #grid-overlay {{
      position: fixed;
      inset: 0;
      background: rgba(15, 23, 42, 0.95);
      z-index: 400;
      display: none;
      padding: 32px;
      overflow-y: auto;
    }}

    #grid-overlay.open {{
      display: block;
    }}

    .grid-head {{
      color: #F8FAFC;
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 20px;
      font-size: 20px;
      font-weight: 700;
    }}

    .grid-list {{
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 14px;
    }}

    .grid-item {{
      background: #1E293B;
      border: 1px solid #475569;
      border-radius: 4px;
      padding: 16px;
      color: #F1F5F9;
      cursor: pointer;
      text-align: left;
      font-family: var(--font-main);
    }}

    .grid-item:hover, .grid-item.current {{
      border-color: #93C5FD;
      background: #0F172A;
    }}

    .grid-item strong {{
      display: block;
      color: #93C5FD;
      font-size: 14px;
      margin-bottom: 4px;
    }}

    @media print {{
      @page {{
        size: 1920px 1080px;
        margin: 0;
      }}
      html, body {{
        overflow: visible;
        width: auto;
        height: auto;
        background: #FFFFFF;
        -webkit-print-color-adjust: exact;
        print-color-adjust: exact;
      }}
      #viewport {{
        position: static;
        width: auto;
        height: auto;
        overflow: visible;
        background: #FFFFFF;
      }}
      #stage {{
        position: static;
        transform: none !important;
        width: 1920px;
        height: auto;
      }}
      .slide {{
        position: relative !important;
        display: block !important;
        page-break-after: always;
        break-after: page;
      }}
      .hud-edge, #notes-drawer, #grid-overlay {{
        display: none !important;
      }}
    }}
  </style>
</head>
<body>
  <div id="viewport">
    <div id="stage">
      {slides_html}
    </div>
  </div>

  <div class="hud-edge" aria-label="Điều khiển trình chiếu">
    <div class="hud-bar">
      <button class="hud-btn" type="button" onclick="prevSlide()">&#8592;</button>
      <button class="hud-btn" type="button" onclick="nextSlide()">&#8594;</button>
      <button class="hud-btn" type="button" onclick="toggleGrid()">Danh sách (G)</button>
      <button class="hud-btn" type="button" onclick="toggleNotes()">Ghi chú (N)</button>
      <button class="hud-btn" type="button" onclick="toggleFullscreen()">Toàn màn hình (F)</button>
    </div>
  </div>

  <div id="notes-drawer" role="region" aria-label="Ghi chú người trình bày">
    <div class="notes-meta">
      <span id="notes-presenter"></span>
      <span id="notes-time"></span>
    </div>
    <div class="notes-body" id="notes-body"></div>
  </div>

  <div id="grid-overlay" role="dialog" aria-label="Danh sách slide">
    <div class="grid-head">
      <span>Tổng quan {total_slides} slide (Esc để đóng)</span>
      <button class="hud-btn" type="button" onclick="toggleGrid()">Đóng</button>
    </div>
    <div class="grid-list" id="grid-list"></div>
  </div>

  <script>
    (function () {{
      const slides = Array.from(document.querySelectorAll('.slide'));
      const stage = document.getElementById('stage');
      const notesDrawer = document.getElementById('notes-drawer');
      const notesPresenter = document.getElementById('notes-presenter');
      const notesTime = document.getElementById('notes-time');
      const notesBody = document.getElementById('notes-body');
      const gridOverlay = document.getElementById('grid-overlay');
      const gridList = document.getElementById('grid-list');
      const speakerNotes = {notes_json};
      const total = slides.length;
      let current = 0;

      function fitStage() {{
        const vw = document.documentElement.clientWidth || window.innerWidth;
        const vh = document.documentElement.clientHeight || window.innerHeight;
        const scale = Math.min(vw / 1920, vh / 1080);
        stage.style.transform = 'translate(-50%, -50%) scale(' + scale + ')';
      }}

      function updateNotes() {{
        const info = speakerNotes[current] || {{ presenter: '—', time: '', notes: '' }};
        notesPresenter.textContent = 'Người trình bày: ' + info.presenter + '  |  Slide ' + String(current + 1).padStart(2, '0') + '/' + total;
        notesTime.textContent = 'Thời lượng: ' + info.time;
        notesBody.textContent = info.notes;
      }}

      function renderGrid() {{
        gridList.innerHTML = '';
        slides.forEach((el, idx) => {{
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.className = 'grid-item' + (idx === current ? ' current' : '');
          const label = el.getAttribute('aria-label') || ('Slide ' + (idx + 1));
          const title = label.replace(/^Slide\\s+\\d+:\\s*/, '');
          btn.innerHTML = '<strong>' + String(idx + 1).padStart(2, '0') + ' / ' + total + '</strong><span>' + title + '</span>';
          btn.addEventListener('click', () => {{
            goToSlide(idx);
            gridOverlay.classList.remove('open');
          }});
          gridList.appendChild(btn);
        }});
      }}

      function goToSlide(index) {{
        const next = Math.max(0, Math.min(total - 1, index));
        slides[current].classList.remove('active');
        current = next;
        slides[current].classList.add('active');
        updateNotes();
        if (window.location.hash !== '#slide-' + (current + 1)) {{
          history.replaceState(null, '', '#slide-' + (current + 1));
        }}
      }}

      window.nextSlide = function () {{ goToSlide(current + 1); }};
      window.prevSlide = function () {{ goToSlide(current - 1); }};
      window.goToSlide = goToSlide;
      window.fitStage = fitStage;
      window.toggleNotes = function () {{ notesDrawer.classList.toggle('open'); }};
      window.toggleGrid = function () {{
        const isOpen = gridOverlay.classList.toggle('open');
        if (isOpen) renderGrid();
      }};
      window.toggleFullscreen = function () {{
        if (!document.fullscreenElement) {{
          document.documentElement.requestFullscreen?.();
        }} else {{
          document.exitFullscreen?.();
        }}
      }};

      document.addEventListener('keydown', function (e) {{
        if (e.key === 'ArrowRight' || e.key === ' ' || e.key === 'PageDown') {{
          if (!gridOverlay.classList.contains('open')) {{
            e.preventDefault();
            goToSlide(current + 1);
          }}
        }} else if (e.key === 'ArrowLeft' || e.key === 'PageUp') {{
          if (!gridOverlay.classList.contains('open')) {{
            e.preventDefault();
            goToSlide(current - 1);
          }}
        }} else if (e.key === 'Home') {{
          e.preventDefault();
          goToSlide(0);
        }} else if (e.key === 'End') {{
          e.preventDefault();
          goToSlide(total - 1);
        }} else if (e.key === 'n' || e.key === 'N') {{
          window.toggleNotes();
        }} else if (e.key === 'g' || e.key === 'G') {{
          window.toggleGrid();
        }} else if (e.key === 'f' || e.key === 'F') {{
          window.toggleFullscreen();
        }} else if (e.key === 'Escape') {{
          gridOverlay.classList.remove('open');
          notesDrawer.classList.remove('open');
        }}
      }});

      window.addEventListener('resize', fitStage);
      window.addEventListener('load', fitStage);
      document.addEventListener('DOMContentLoaded', fitStage);
      fitStage();

      const m = window.location.hash.match(/^#slide-(\\d+)$/);
      goToSlide(m ? parseInt(m[1], 10) - 1 : 0);
    }})();
  </script>
</body>
</html>
"""


def main() -> None:
    print("[1/5] Loading exact RTIC - HCMUTE.png background...")
    bg_png_b64 = load_raw_png_b64(TEMPLATE_BG_PNG)

    print("[2/5] Loading transparent HCM-UTE logo...")
    hcmute_logo_b64 = load_resized_png_b64(HCMUTE_LOGO_PNG, max_height=300)

    print("[3/5] Loading real UI screenshots (pic001.png, pic002.png)...")
    pic_stats_b64 = load_resized_png_b64(UI_PIC_STATS, max_width=1366)
    pic_home_b64 = load_resized_png_b64(UI_PIC_HOME, max_width=1366)

    print("[4/5] Encoding architecture diagrams from report-diagrams/...")
    diagram_files = {
        "overview": "acdp_pipeline_v2.png",
        "bronze": "ch2_bronze_discovery_pipeline.png",
        "silver": "ch2_silver_hybrid_pipeline.png",
        "gold_erd": "ch2_gold_star_schema_erd.png",
        "rag_basic": "traditional-rag.png",
        "serving": "ch2_serving_oltp_erd.png",
    }
    diagrams: dict[str, str] = {}
    for key, filename in diagram_files.items():
        path = DIAGRAMS_DIR / filename
        diagrams[key] = load_resized_png_b64(path, max_width=1650)
        print(f"      - {key:9s}: {filename}")

    print("[5/5] Building final-ready HTML presentation...")
    slides_html = build_all_slides(diagrams, hcmute_logo_b64, pic_home_b64, pic_stats_b64)
    full_html = build_html_document(slides_html, total_slides=16, bg_png_b64=bg_png_b64)

    OUTPUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_HTML.write_text(full_html, encoding="utf-8")
    size_mb = OUTPUT_HTML.stat().st_size / (1024 * 1024)
    print(f"[DONE] Wrote {OUTPUT_HTML} ({size_mb:.2f} MB, 16 slides)")


if __name__ == "__main__":
    main()
