import type { CompetitionTeamDTO, TeamSummaryResponse } from "@/lib/api-client";
import { formatCompetitionPrizeLabel, formatStatusLabel } from "@/lib/formatters";

export function formatTeamStatusText(status: CompetitionTeamDTO["status"]): string {
  if (status === "recruiting") return "Đang tuyển thành viên";
  if (status === "full") return "Đã đủ người";
  return "Đã đóng tuyển";
}

export function buildTeamEmailSummaryText(
  data: TeamSummaryResponse,
  pageUrl: string,
): string {
  const { team, competition, is_competition_archived } = data;
  const members = team.members ?? [];
  const lines: string[] = [
    "TỔNG HỢP THÔNG TIN ĐỘI THI & CUỘC THI",
    "==================================================",
    "",
    "1. THÔNG TIN CUỘC THI",
    `- Tên cuộc thi: ${competition?.name || team.competition_name}`,
  ];

  if (competition && !is_competition_archived) {
    const regStatus = formatStatusLabel(competition.registration_status).label;
    const prizeText = formatCompetitionPrizeLabel(
      competition.total_prize_vnd,
      competition.has_scholarship,
    );
    const organizersText = competition.organizers?.length
      ? competition.organizers.join(", ")
      : "Chưa công bố";
    lines.push(
      `- Trạng thái: ${regStatus}`,
      `- Hạn đăng ký: ${competition.registration_deadline_raw || "Chưa công bố"}`,
      `- Hình thức & Lệ phí: ${competition.mode_canonical} · ${competition.is_free ? "Miễn phí" : "Theo thể lệ BTC"}`,
      `- Giải thưởng: ${prizeText}`,
      `- Quy mô đội theo thể lệ: ${competition.team_profile || "Theo thể lệ BTC"}`,
      `- Đơn vị tổ chức: ${organizersText}`,
      `- Nguồn tham khảo: ${competition.display_url || competition.canonical_url}`,
    );
    if (competition.official_rules_url && competition.official_rules_url !== competition.canonical_url) {
      lines.push(`- Thể lệ chính thức: ${competition.official_rules_url}`);
    }
    if (competition.team_registration_deadline_raw) {
      lines.push(`- Hạn chốt danh sách đội: ${competition.team_registration_deadline_raw}`);
    }
    if (competition.organizer_contact) {
      lines.push(`- Liên hệ BTC: ${competition.organizer_contact}`);
    }
    if (competition.requires_advisor === true) {
      lines.push("- Lưu ý: Cuộc thi yêu cầu giảng viên hướng dẫn / cố vấn xác nhận.");
    }
  } else {
    lines.push(
      "- Trạng thái dữ liệu: Thông tin chi tiết cuộc thi hiện đã lưu trữ hoặc ngừng cập nhật.",
    );
  }

  lines.push(
    "",
    "2. THÔNG TIN ĐỘI THI",
    `- Tên đội: ${team.name}`,
    `- Trạng thái: ${formatTeamStatusText(team.status)} (${team.approved_count}/${team.max_members} thành viên)`,
  );
  if (team.description) {
    lines.push(`- Mục tiêu & định hướng: ${team.description}`);
  }
  if (team.contact_note) {
    lines.push(`- Liên hệ nội bộ: ${team.contact_note}`);
  }

  lines.push("", `3. DANH SÁCH THÀNH VIÊN CHÍNH THỨC (${members.length})`);

  members.forEach((m, idx) => {
    const roleLabel = m.member_role === "leader" ? "Đội trưởng" : "Thành viên";
    const positionPart =
      m.desired_position && m.member_role !== "leader"
        ? ` - ${m.desired_position}`
        : "";
    const academicParts = [m.faculty, m.major, m.academic_year].filter(Boolean);
    const mssvPart = m.student_or_staff_id ? ` | Mã: ${m.student_or_staff_id}` : "";
    lines.push(
      `${idx + 1}. ${m.full_name} (${roleLabel}${positionPart})${mssvPart}`,
    );
    if (academicParts.length > 0) {
      lines.push(`   Đơn vị: ${academicParts.join(" · ")}`);
    }
    const contactParts = [
      m.email ? `Email: ${m.email}` : null,
      m.phone ? `SĐT: ${m.phone}` : null,
    ].filter(Boolean);
    if (contactParts.length > 0) {
      lines.push(`   Liên hệ: ${contactParts.join(" | ")}`);
    }
    if (m.skills && m.skills.length > 0) {
      lines.push(`   Kỹ năng: ${m.skills.join(", ")}`);
    }
    if (m.achievements_summary) {
      lines.push(`   Thành tích: ${m.achievements_summary}`);
    }
    const linkParts = [
      m.cv_url ? `CV: ${m.cv_url}` : null,
      m.github_url ? `GitHub: ${m.github_url}` : null,
      m.linkedin_url ? `LinkedIn: ${m.linkedin_url}` : null,
    ].filter(Boolean);
    if (linkParts.length > 0) {
      lines.push(`   Hồ sơ: ${linkParts.join(" | ")}`);
    }
  });

  if (pageUrl) {
    lines.push("", `Trang thông tin chi tiết: ${pageUrl}`);
  }

  return lines.join("\n");
}
