"""Source registries, search patterns, and keyword filters for ACDP v2 Discovery."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

TRACKING_QUERY_PARAMS = frozenset(
    {
        "utm_source",
        "utm_medium",
        "utm_campaign",
        "utm_term",
        "utm_content",
        "fbclid",
        "gclid",
        "ref",
        "mc_cid",
        "mc_eid",
        "igshid",
    }
)

STATIC_ASSET_EXTENSIONS = (
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".svg",
    ".webp",
    ".ico",
    ".css",
    ".js",
    ".woff",
    ".woff2",
    ".ttf",
    ".zip",
    ".rar",
    ".mp4",
    ".mp3",
)

NOISE_KEYWORDS = (
    "lich-thi",
    "lịch thi",
    "de-cuong",
    "đề cương",
    "thoi-khoa-bieu",
    "thời khóa biểu",
    "diem-thi",
    "điểm thi",
    "tuyen-dung-nhan-su",
    "thcs",
    "tieu-hoc",
    "mam-non",
    "/tag/",
    "/tags/",
    "tong-ket",
    "tổng kết",
    "trao-giai",
    "trao giải",
    "dat-giai",
    "đạt giải",
    "be-mac",
    "bế mạc",
    "soi-noi",
    "sôi nổi",
    "phuong-an",
    "phương án",
    "/login",
    "/signin",
    "/signup",
    "/register-account",
    "/privacy",
    "/terms-of-service",
    "/cookie-policy",
    "huong-dan-sinh-vien",
    "/category/",
    "/categories/",
    "/archive/",
    "ket-qua",
    "kết quả",
    "vinh-danh",
    "vinh danh",
    "khep-lai",
    "khép lại",
    "chuc-mung",
    "chúc mừng",
    "but-pha",
    "bứt phá",
    "olympic-tieng-anh",
    "toeic",
    "ielts",
    "phim-ngan",
    "ve-tranh",
    "am-nhac",
    "hung-bien",
)

UPCOMING_INTENT_KEYWORDS = (
    "mở đơn",
    "mo-don",
    "đăng ký",
    "dang-ky",
    "khởi động",
    "khoi-dong",
    "phát động",
    "phat-dong",
    "thể lệ",
    "the-le",
    "upcoming",
    "open registration",
    "register now",
    "call for",
    "sắp diễn ra",
)

RELEVANCE_KEYWORDS_HIGH = (
    "hackathon",
    "datathon",
    "ai challenge",
    "coding challenge",
    "cuộc thi",
    "cuoc-thi",
    "hội thi",
    "hoi-thi",
    "olympic",
    "icpc",
    "codetour",
    "dataforlife",
    "eureka",
    "ctf",
    "buildathon",
    "svattt",
)

RELEVANCE_KEYWORDS_MEDIUM = (
    "ai",
    "trí tuệ nhân tạo",
    "dữ liệu",
    "data science",
    "lập trình",
    "cntt",
    "công nghệ thông tin",
    "sinh viên",
    "students",
    "giải thưởng",
    "thể lệ",
    "prize",
    "2027",
    "2028",
)

TECH_DOMAIN_KEYWORDS = (
    "ai",
    "trí tuệ nhân tạo",
    "tri tue nhan tao",
    "dữ liệu",
    "du lieu",
    "data",
    "lập trình",
    "lap trinh",
    "cntt",
    "công nghệ",
    "cong nghe",
    "coding",
    "hackathon",
    "datathon",
    "icpc",
    "olp",
    "olympic",
    "makerthon",
    "tin học",
    "tin hoc",
    "phần mềm",
    "phan mem",
    "codetour",
    "dataforlife",
    "ctf",
    "cybersecurity",
    "an toàn thông tin",
    "an toan thong tin",
    "machine learning",
    "kaggle",
    "svattt",
    "buildathon",
)

def build_future_tier2_queries(reference_year: int | None = None) -> list[tuple[str, str]]:
    """Build interleaved Tier 2 queries anchored to [current_year, current_year + 1] with zero school bias."""
    y0 = reference_year if reference_year is not None else datetime.now(UTC).year
    y1 = y0 + 1
    return [
        (
            "C_enterprise_hackathon",
            f'("hackathon" OR "datathon" OR "coding challenge") ("Vietnam" OR "TP.HCM" OR "Hà Nội") ("sinh viên" OR "students") ({y0} OR {y1})',
        ),
        (
            "C_luma_devpost_vn",
            f'(site:lu.ma OR site:devpost.com) ("hackathon" OR "buildathon" OR "AI") ("Vietnam" OR "Ho Chi Minh" OR "Hanoi") ({y0} OR {y1})',
        ),
        (
            "C_vn_tech_corporate",
            f'("FPT" OR "Viettel" OR "VNG" OR "VinAI" OR "Zalo" OR "NAVER" OR "MoMo" OR "VNPT") ("hackathon" OR "AI challenge" OR "cuộc thi lập trình" OR "data challenge") ({y0} OR {y1})',
        ),
        (
            "C_ybox_vn_contests",
            f'site:ybox.vn ("cuộc thi" OR "hackathon" OR "datathon") (CNTT OR AI OR "dữ liệu" OR "lập trình") ({y0} OR {y1})',
        ),
        (
            "G_kaggle_zindi_data",
            f'(site:kaggle.com/competitions OR site:zindi.africa/competitions OR site:drivendata.org/competitions) ("data science" OR "machine learning" OR "AI") ({y0} OR {y1})',
        ),
        (
            "A_edu_vn_ai_data",
            f'site:edu.vn ("phát động cuộc thi" OR "khởi động cuộc thi" OR "thể lệ cuộc thi" OR "hackathon") (CNTT OR AI OR "dữ liệu") ({y0} OR {y1}) -filetype:pdf -"lịch thi" -"đề cương" -"kết quả" -"tổng kết"',
        ),
        (
            "C_vn_cyber_blockchain",
            f'("SVATTT" OR "Sinh viên với An toàn thông tin" OR "CTF Việt Nam" OR "Web3 Hackathon Vietnam" OR "ETHVietnam") ("sinh viên" OR "cuộc thi" OR "hackathon") ({y0} OR {y1})',
        ),
        (
            "C_enterprise_ai_vn",
            f'("AI hackathon" OR "data challenge" OR "code tour" OR "cybersecurity CTF") ("Việt Nam" OR "Vietnam") ({y0} OR {y1})',
        ),
        (
            "G_unstop_hackathons",
            f'site:unstop.com/hackathons ("AI" OR "data" OR "coding" OR "machine learning") ("online" OR "global" OR "students") ({y0} OR {y1})',
        ),
        (
            "C_topdev_vnoi",
            f'(site:topdev.vn OR site:vnoi.info) ("hackathon" OR "coding" OR "ICPC" OR "OLP") ({y0} OR {y1})',
        ),
        (
            "C_vn_ai_data_open",
            f'("AI Challenge" OR "Datathon" OR "Data Science Competition" OR "Cuộc thi Khoa học Dữ liệu") ("Việt Nam" OR "TP.HCM" OR "Hà Nội" OR "sinh viên") ({y0} OR {y1}) -"tổng kết" -"kết quả"',
        ),
        (
            "B_gov_vn_ai",
            f'site:gov.vn ("phát động" OR "thể lệ" OR "cuộc thi" OR "hội thi") ("trí tuệ nhân tạo" OR "dữ liệu" OR "tin học") ({y0} OR {y1})',
        ),
        (
            "G_ctftime_security",
            f'(site:ctftime.org OR "CTF" OR "cybersecurity competition") ("university" OR "students" OR "Vietnam" OR "open") ({y0} OR {y1})',
        ),
        (
            "A_edu_vn_olympic",
            f'site:edu.vn ("olympic tin học" OR "lập trình sinh viên" OR "ICPC") ({y0} OR {y1}) -filetype:pdf -"hướng dẫn"',
        ),
        (
            "G_mlh_devfolio_global",
            f'(site:mlh.io OR site:devfolio.co OR site:dorahacks.io) ("hackathon" OR "AI" OR "buildathon") ("online" OR "global" OR "students") ({y0} OR {y1})',
        ),
        (
            "A_edu_vn_nckh",
            f'site:edu.vn ("cuộc thi" OR "hội thi") ("khoa học dữ liệu" OR "trí tuệ nhân tạo" OR "an toàn thông tin") ({y0} OR {y1}) -"tổng kết" -"kết quả"',
        ),
        (
            "G_asean_apac_student",
            f'("ASEAN" OR "APAC" OR "Asia Pacific" OR "Southeast Asia") ("AI hackathon" OR "datathon" OR "coding competition") ("university" OR "students") ({y0} OR {y1})',
        ),
        (
            "B_gov_vn_hcm_hn",
            f'site:gov.vn ("tin học trẻ" OR "AI Challenge" OR "khởi nghiệp công nghệ") ({y0} OR {y1})',
        ),
        (
            "D_edu_pdf_rules",
            f'site:edu.vn ("thể lệ" OR "quy chế" OR "kế hoạch") "cuộc thi" (CNTT OR AI OR "dữ liệu") ({y0} OR {y1}) filetype:pdf',
        ),
        (
            "D_gov_pdf_rules",
            f'site:gov.vn ("thể lệ" OR "kế hoạch") ("cuộc thi" OR "hội thi") ("trí tuệ nhân tạo" OR "tin học") ({y0} OR {y1}) filetype:pdf',
        ),
    ]


# Standardized Tier 2 search patterns (20 interleaved queries: 18 web + 2 PDF rules)
DEFAULT_TIER2_QUERIES: list[tuple[str, str]] = build_future_tier2_queries()

DEFAULT_GDELT_QUERIES: list[str] = [
    "(hackathon OR datathon) vietnam",
    '("cuoc thi" OR "hoi thi") ("tri tue nhan tao" OR "du lieu" OR "lap trinh") vietnam',
]

DEFAULT_RSS_FEEDS: list[tuple[str, str]] = [
    ("vnexpress_khoahoc", "https://vnexpress.net/rss/khoa-hoc.rss"),
    ("tuoitre_khoahoc", "https://tuoitre.vn/rss/khoa-hoc.rss"),
    ("vnexpress_sohoa", "https://vnexpress.net/rss/so-hoa.rss"),
    ("thanhnien_congnghe", "https://thanhnien.vn/rss/cong-nghe.rss"),
    ("vietnamnet_congnghe", "https://vietnamnet.vn/rss/cong-nghe.rss"),
]


@dataclass(frozen=True)
class JsonApiSourceConfig:
    """Configuration for a zero-quota public JSON competition API."""

    name: str
    kind: Literal["devpost", "ctftime", "unstop"]
    url: str
    max_items: int = 15


DEFAULT_TIER1_JSON_APIS: list[JsonApiSourceConfig] = [
    JsonApiSourceConfig(
        name="devpost_prize",
        kind="devpost",
        url="https://devpost.com/api/hackathons?status[]=upcoming&status[]=open&challenge_type[]=online&order_by=prize-amount&per_page=15",
        max_items=12,
    ),
    JsonApiSourceConfig(
        name="devpost_recent",
        kind="devpost",
        url="https://devpost.com/api/hackathons?status[]=upcoming&status[]=open&challenge_type[]=online&order_by=recently-added&per_page=15",
        max_items=12,
    ),
    JsonApiSourceConfig(
        name="ctftime_open",
        kind="ctftime",
        url="https://ctftime.org/api/v1/events/",
        max_items=12,
    ),
    JsonApiSourceConfig(
        name="unstop_online",
        kind="unstop",
        url="https://unstop.com/api/public/opportunity/search-result?opportunity=hackathons&per_page=20&oppstatus=open&type=online",
        max_items=10,
    ),
]

DEFAULT_SITEMAP_URLS: list[str] = [
    "https://ybox.vn/sitemap.xml",
]


@dataclass(frozen=True)
class HubSourceConfig:
    """Configuration for a public Vietnamese/event competition hub."""

    name: str
    url: str
    link_contains: tuple[str, ...] = ()


DEFAULT_VIETNAM_HUBS: list[HubSourceConfig] = [
    HubSourceConfig(name="ybox", url="https://ybox.vn/cuoc-thi", link_contains=("/cuoc-thi/", "/tin-tuyen-dung/")),
    HubSourceConfig(name="khoahoctre", url="https://khoahoctre.com.vn/", link_contains=("cuoc-thi", "hoi-thi", "giai-thuong", "eureka")),
    HubSourceConfig(name="vnoi", url="https://vnoi.info/", link_contains=("icpc", "olp", "contest", "ky-thi", "cuoc-thi")),
    HubSourceConfig(name="topdev", url="https://topdev.vn/blog/category/su-kien/", link_contains=("hackathon", "cuoc-thi", "coding", "ai", "su-kien")),
    HubSourceConfig(name="luma", url="https://lu.ma/ho-chi-minh-city", link_contains=("hackathon", "ai", "buildathon", "data", "tech")),
]

CURATED_SEED_URLS: list[str] = [
    "https://codetour.org/",
    "https://www.vietnamaichallenge.com/",
    "https://datadna.onyxdata.co.uk/challenges/",
    "https://itconsultantchallenge.org/vi",
    "https://rmit-hackathon.com/",
    "https://thucchien.ai/",
    "https://www.lotushack.org/",
    "https://dataforlife.vn/",
    "https://vietnamdatathon.com/",
    "https://challenge.zalo.ai/",
    "https://qvic.vn/",
    "https://event.navercorp.vn/",
    "https://ai-arena-vietnam.vnu.edu.vn/",
    "https://aichallenge.hochiminhcity.gov.vn/",
    "https://www.rmithackaventure.com/",
    "https://www.datathon.site/",
    "https://hbac.io.vn/",
    "https://cyber2026.kcntt.edu.vn/",
]
