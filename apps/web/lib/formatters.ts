export function formatVndFull(amount: number | null | undefined): string {
  if (!amount || amount <= 0) return "0 VNĐ";
  return `${new Intl.NumberFormat("vi-VN").format(amount)} VNĐ`;
}

export function formatVndCompact(amount: number | null | undefined): string {
  if (!amount || amount <= 0) return "Theo thể lệ BTC";
  if (amount >= 1_000_000_000) {
    const val = amount / 1_000_000_000;
    return `${val.toFixed(val % 1 === 0 ? 0 : 2)} tỷ VNĐ`;
  }
  if (amount >= 1_000_000) {
    const val = amount / 1_000_000;
    return `${val.toFixed(val % 1 === 0 ? 0 : 1)} triệu VNĐ`;
  }
  return `${new Intl.NumberFormat("vi-VN").format(amount)} VNĐ`;
}

export function formatCompetitionPrizeLabel(
  totalPrizeVnd: number,
  hasScholarship?: boolean,
): string {
  if (totalPrizeVnd > 0) {
    return formatVndCompact(totalPrizeVnd);
  }
  return hasScholarship ? "Học bổng / Tài trợ" : "Theo thể lệ BTC";
}

export function formatStatusLabel(status: string | null | undefined): {
  label: string;
  tone: "open" | "upcoming" | "closed" | "unknown";
} {
  const s = (status || "").toLowerCase();
  if (s === "open") return { label: "Đang mở", tone: "open" };
  if (s === "upcoming") return { label: "Sắp diễn ra", tone: "upcoming" };
  if (s === "closed") return { label: "Đã đóng", tone: "closed" };
  return { label: "Chưa rõ", tone: "unknown" };
}

export function formatTeamProfileLabel(profile: string | null | undefined): string {
  if (!profile) return "Chưa rõ quy mô";
  const key = profile.trim();
  if (key === "Individual (1)") return "Cá nhân (1 người)";
  if (key === "Small Team (2-4)") return "Nhóm nhỏ (2–4 người)";
  if (key === "Large Team (5+)") return "Nhóm lớn (5+ người)";
  if (key === "Unspecified") return "Chưa rõ quy mô";
  return key;
}

export function formatModeLabel(mode: string | null | undefined): string {
  if (!mode) return "Chưa rõ";
  const key = mode.trim();
  if (key === "Online") return "Trực tuyến";
  if (key === "Offline") return "Trực tiếp";
  if (key === "Hybrid") return "Kết hợp";
  if (key === "Unknown") return "Chưa rõ";
  return key;
}

const MONTH_MAP: Record<string, number> = {
  jan: 1,
  january: 1,
  feb: 2,
  february: 2,
  mar: 3,
  march: 3,
  apr: 4,
  april: 4,
  may: 5,
  jun: 6,
  june: 6,
  jul: 7,
  july: 7,
  aug: 8,
  august: 8,
  sep: 9,
  sept: 9,
  september: 9,
  oct: 10,
  october: 10,
  nov: 11,
  november: 11,
  dec: 12,
  december: 12,
};

function pad2(n: number): string {
  return String(n).padStart(2, "0");
}

function parseFullDeadlineDate(raw: string | null | undefined): Date | null {
  if (!raw) return null;
  const s = raw.trim();
  if (!s) return null;

  // YYYY-MM-DD
  let m = s.match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/);
  if (m) {
    const year = Number(m[1]);
    const month = Number(m[2]);
    const day = Number(m[3]);
    if (month >= 1 && month <= 12 && day >= 1 && day <= 31) {
      return new Date(Date.UTC(year, month - 1, day));
    }
  }

  // DD/MM/YYYY or D/M/YYYY
  m = s.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/);
  if (m) {
    const day = Number(m[1]);
    const month = Number(m[2]);
    const year = Number(m[3]);
    if (month >= 1 && month <= 12 && day >= 1 && day <= 31) {
      return new Date(Date.UTC(year, month - 1, day));
    }
  }

  // Month DD, YYYY (e.g. Nov 01, 2026)
  m = s.match(/^([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})$/);
  if (m) {
    const month = MONTH_MAP[m[1].toLowerCase()];
    const day = Number(m[2]);
    const year = Number(m[3]);
    if (month && day >= 1 && day <= 31) {
      return new Date(Date.UTC(year, month - 1, day));
    }
  }

  // DD Month YYYY (e.g. 13 October 2026)
  m = s.match(/^(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})$/);
  if (m) {
    const day = Number(m[1]);
    const month = MONTH_MAP[m[2].toLowerCase()];
    const year = Number(m[3]);
    if (month && day >= 1 && day <= 31) {
      return new Date(Date.UTC(year, month - 1, day));
    }
  }

  return null;
}

export function formatDeadlineDisplay(raw: string | null | undefined): string {
  if (!raw || !raw.trim()) return "Chưa công bố";
  const parsed = parseFullDeadlineDate(raw);
  if (parsed) {
    return `${pad2(parsed.getUTCDate())}/${pad2(parsed.getUTCMonth() + 1)}/${parsed.getUTCFullYear()}`;
  }
  return raw.trim();
}

export function getDeadlineCountdownLabel(
  raw: string | null | undefined,
  status: string | null | undefined,
  referenceNow?: Date,
): string | null {
  const st = (status || "").toLowerCase();
  if (st !== "open" && st !== "upcoming") return null;
  const parsed = parseFullDeadlineDate(raw);
  if (!parsed) return null;
  const now = referenceNow ?? new Date();
  const todayUtc = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate());
  const diffDays = Math.round((parsed.getTime() - todayUtc) / 86_400_000);
  if (diffDays === 0) return "Hạn hôm nay";
  if (diffDays > 0 && diffDays <= 60) return `Còn ${diffDays} ngày`;
  return null;
}

export function isSimulatedCompetition(
  name: string | null | undefined,
  tagline?: string | null | undefined,
): boolean {
  const nameHit = name ? /\(Mô phỏng\s*\d{4}\)/i.test(name) : false;
  const tagHit = tagline ? /\[Dữ liệu mô phỏng/i.test(tagline) : false;
  return nameHit || tagHit;
}

export function stripSimulatedTag(text: string | null | undefined): string {
  if (!text) return "";
  return text.replace(/^\[Dữ liệu mô phỏng[^\]]*\]\s*/i, "").trim();
}
