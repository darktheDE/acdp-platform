"use client";

import Link from "next/link";
import { useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  Building2,
  Calendar,
  Check,
  Copy,
  Crown,
  ExternalLink,
  FileText,
  Github,
  Link2,
  Linkedin,
  Lock,
  Mail,
  MapPin,
  Phone,
  Printer,
  Trophy,
  Users,
} from "lucide-react";
import { LogoMonochrome } from "@/components/brand/AcdpLogo";
import {
  apiFetchBlob,
  type CompetitionTeamDTO,
  type TeamMemberDTO,
  type TeamSummaryResponse,
} from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import {
  formatCompetitionPrizeLabel,
  formatStatusLabel,
  formatVndFull,
} from "@/lib/formatters";
import {
  buildTeamEmailSummaryText,
  formatTeamStatusText,
} from "@/lib/team-summary";

function getTeamBadgeClass(status: CompetitionTeamDTO["status"]): string {
  if (status === "recruiting") {
    return "bg-emerald-50 text-[var(--color-status-success)] dark:bg-emerald-950/40";
  }
  if (status === "full") {
    return "bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300";
  }
  return "bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]";
}

export function TeamSummarySheet({ data }: { data: TeamSummaryResponse }) {
  const { user, accessToken } = useAuth();
  const { team, competition, is_competition_archived } = data;
  const members = team.members ?? [];
  const lookingRoles = team.looking_for_roles ?? [];
  const requiredSkills = team.required_skills ?? [];

  const [copiedSummary, setCopiedSummary] = useState(false);
  const [copiedLink, setCopiedLink] = useState(false);
  const [cvError, setCvError] = useState<string | null>(null);

  const printedDate = new Date(data.generated_at).toLocaleDateString("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });

  const isMemberOrPrivileged =
    Boolean(user) &&
    (team.viewer_is_leader ||
      team.viewer_membership_status === "approved" ||
      user?.role === "lecturer" ||
      user?.role === "admin");

  const handlePrint = () => {
    window.print();
  };

  const handleCopySummary = async () => {
    try {
      const text = buildTeamEmailSummaryText(data, window.location.href);
      await navigator.clipboard.writeText(text);
      setCopiedSummary(true);
      setTimeout(() => setCopiedSummary(false), 2500);
    } catch {
      setCvError("Trình duyệt không cho phép sao chép tự động. Vui lòng thử lại.");
    }
  };

  const handleCopyLink = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setCopiedLink(true);
      setTimeout(() => setCopiedLink(false), 2500);
    } catch {
      setCvError("Không thể sao chép liên kết vào bộ nhớ tạm.");
    }
  };

  const handleDownloadCv = async (member: TeamMemberDTO) => {
    if (!member.cv_download_path || !accessToken) return;
    setCvError(null);
    try {
      const blob = await apiFetchBlob(member.cv_download_path, { token: accessToken });
      const url = URL.createObjectURL(blob);
      window.open(url, "_blank", "noopener,noreferrer");
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch {
      setCvError(`Không thể mở tệp CV PDF của ${member.full_name}.`);
    }
  };

  const regInfo = competition ? formatStatusLabel(competition.registration_status) : null;
  const prizeLabel = competition
    ? formatCompetitionPrizeLabel(competition.total_prize_vnd, competition.has_scholarship)
    : null;

  return (
    <div className="space-y-6 print:space-y-4">
      {/* Top action bar (hidden when printing) */}
      <div className="flex flex-wrap items-center justify-between gap-3 print:hidden">
        <div className="flex flex-wrap items-center gap-4">
          <Link
            href={`/competitions/${team.competition_key}`}
            className="inline-flex min-h-9 items-center gap-1.5 text-sm font-medium text-[var(--color-brand-primary)] hover:underline"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Quay lại cuộc thi</span>
          </Link>
          <Link
            href="/teams"
            className="inline-flex min-h-9 items-center gap-1.5 text-sm font-medium text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)] hover:underline"
          >
            <Users className="h-4 w-4" aria-hidden="true" />
            <span>Đội thi của tôi</span>
          </Link>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => void handleCopyLink()}
            className="inline-flex min-h-9 items-center gap-1.5 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-1.5 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
          >
            {copiedLink ? <Check className="h-3.5 w-3.5 text-[var(--color-status-success)]" aria-hidden="true" /> : <Link2 className="h-3.5 w-3.5" aria-hidden="true" />}
            <span>{copiedLink ? "Đã sao chép liên kết" : "Sao chép liên kết"}</span>
          </button>
          <button
            type="button"
            onClick={() => void handleCopySummary()}
            className="inline-flex min-h-9 items-center gap-1.5 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-1.5 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
          >
            {copiedSummary ? <Check className="h-3.5 w-3.5 text-[var(--color-status-success)]" aria-hidden="true" /> : <Copy className="h-3.5 w-3.5" aria-hidden="true" />}
            <span>{copiedSummary ? "Đã sao chép tóm tắt" : "Sao chép tóm tắt"}</span>
          </button>
          <button
            type="button"
            onClick={handlePrint}
            className="inline-flex min-h-9 items-center gap-1.5 rounded-lg bg-[var(--color-brand-primary)] px-4 py-1.5 text-xs font-semibold text-white transition-opacity hover:opacity-90 dark:text-slate-950"
          >
            <Printer className="h-3.5 w-3.5" aria-hidden="true" />
            <span>In / Lưu PDF</span>
          </button>
        </div>
      </div>

      {cvError && (
        <p
          role="alert"
          className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-900/50 dark:bg-rose-950/30 dark:text-rose-300 print:hidden"
        >
          {cvError}
        </p>
      )}

      {/* Print-only formal institutional header */}
      <header className="hidden items-center justify-between border-b-2 border-slate-900 pb-3 print:flex">
        <div className="flex items-center gap-2.5">
          <LogoMonochrome size={24} />
          <div>
            <p className="text-xs font-bold uppercase tracking-wide text-slate-900">
              ACDP — Nền tảng Khám phá Cuộc thi Công nghệ
            </p>
            <p className="text-[11px] text-slate-600">
              Phiếu tổng hợp thông tin đội thi &amp; cuộc thi
            </p>
          </div>
        </div>
        <p className="font-mono text-[11px] text-slate-600">Ngày xuất: {printedDate}</p>
      </header>

      {/* Section 1: Team Overview */}
      <section className="space-y-4 rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 print:break-inside-avoid print:rounded-lg print:p-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className={`rounded-md px-2.5 py-0.5 text-xs font-semibold ${getTeamBadgeClass(team.status)}`}>
                {formatTeamStatusText(team.status)}
              </span>
              <span className="rounded-md bg-[var(--color-surface-subtle)] px-2.5 py-0.5 font-mono text-xs font-semibold text-[var(--color-text-primary)]">
                {team.approved_count}/{team.max_members} thành viên
              </span>
            </div>
            <h1 className="mt-2.5 text-2xl font-bold tracking-tight text-[var(--color-text-primary)] sm:text-3xl print:text-xl">
              {team.name}
            </h1>
            <p className="mt-1 text-sm text-[var(--color-text-muted)]">
              Cuộc thi tham dự:{" "}
              <Link
                href={`/competitions/${team.competition_key}`}
                className="font-semibold text-[var(--color-brand-primary)] hover:underline print:text-slate-900 print:no-underline"
              >
                {competition?.name || team.competition_name}
              </Link>
            </p>
          </div>
        </div>

        {team.description && (
          <p className="text-sm leading-relaxed text-[var(--color-text-primary)]">
            {team.description}
          </p>
        )}

        {(lookingRoles.length > 0 || requiredSkills.length > 0) && (
          <div className="flex flex-wrap items-center gap-1.5 text-xs">
            {lookingRoles.map((role) => (
              <span
                key={role}
                className="rounded-full border border-[var(--color-brand-primary)]/30 bg-[var(--color-brand-primary)]/5 px-2.5 py-0.5 font-medium text-[var(--color-brand-primary)]"
              >
                Vị trí cần: {role}
              </span>
            ))}
            {requiredSkills.map((sk) => (
              <span
                key={sk}
                className="rounded-md bg-[var(--color-surface-subtle)] px-2 py-0.5 text-[var(--color-text-primary)]"
              >
                {sk}
              </span>
            ))}
          </div>
        )}

        {team.contact_note && (
          <div className="rounded-lg border border-emerald-200/80 bg-emerald-50/60 px-3.5 py-2.5 text-xs text-[var(--color-text-primary)] dark:border-emerald-900/40 dark:bg-emerald-950/20">
            <span className="font-semibold text-[var(--color-status-success)]">
              Thông tin liên hệ của đội:{" "}
            </span>
            <span>{team.contact_note}</span>
          </div>
        )}

        {!isMemberOrPrivileged && (
          <div className="flex items-start gap-2 rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] px-3.5 py-2.5 text-xs text-[var(--color-text-muted)] print:hidden">
            <Lock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--color-brand-primary)]" aria-hidden="true" />
            <span>
              Email liên hệ, ghi chú nội bộ và tệp CV PDF chỉ hiển thị đầy đủ cho thành viên chính thức trong đội hoặc cố vấn được cấp quyền.
            </span>
          </div>
        )}
      </section>

      {/* Section 2: Competition Brief */}
      <section className="space-y-4 rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 print:break-inside-avoid print:rounded-lg print:p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-bold text-[var(--color-text-primary)]">
            Thông tin Cuộc thi
          </h2>
          {competition && !is_competition_archived && (
            <div className="flex flex-wrap items-center gap-1.5">
              {regInfo && (
                <span className="rounded-md bg-[var(--color-surface-subtle)] px-2 py-0.5 text-xs font-semibold text-[var(--color-text-primary)]">
                  {regInfo.label}
                </span>
              )}
              {competition.is_free && (
                <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-[var(--color-status-success)] dark:bg-emerald-950/40">
                  Miễn phí tham gia
                </span>
              )}
              <span className="rounded-md bg-[var(--color-surface-subtle)] px-2 py-0.5 font-mono text-xs text-[var(--color-text-muted)]">
                {competition.mode_canonical}
              </span>
              {competition.domain_groups.map((grp) => (
                <span
                  key={grp}
                  className="rounded-md border border-[var(--color-border)] px-2 py-0.5 text-xs text-[var(--color-text-primary)]"
                >
                  {grp}
                </span>
              ))}
            </div>
          )}
        </div>

        {is_competition_archived || !competition ? (
          <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-800 dark:border-amber-900/50 dark:bg-amber-950/30 dark:text-amber-200">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <div>
              <p className="font-semibold">{team.competition_name}</p>
              <p className="mt-0.5">
                Thông tin chi tiết cuộc thi hiện đã được lưu trữ hoặc tạm ngừng cập nhật trên hệ thống.
              </p>
            </div>
          </div>
        ) : (
          <>
            <div>
              <h3 className="text-lg font-bold text-[var(--color-text-primary)]">
                {competition.name}
              </h3>
              {competition.tagline && (
                <p className="mt-0.5 text-xs text-[var(--color-text-muted)]">
                  {competition.tagline}
                </p>
              )}
              {competition.summary && (
                <p className="mt-2 text-sm leading-relaxed text-[var(--color-text-muted)]">
                  {competition.summary}
                </p>
              )}
            </div>

            <div className="grid gap-3 border-t border-[var(--color-border)] pt-4 text-xs sm:grid-cols-2 lg:grid-cols-4 print:grid-cols-2">
              <div className="space-y-0.5">
                <p className="flex items-center gap-1.5 text-[var(--color-text-muted)]">
                  <Trophy className="h-3.5 w-3.5 text-[var(--color-brand-accent)]" aria-hidden="true" />
                  <span>Giải thưởng</span>
                </p>
                <p
                  className="font-mono text-sm font-semibold text-[var(--color-brand-accent)]"
                  title={formatVndFull(competition.total_prize_vnd)}
                >
                  {prizeLabel}
                </p>
              </div>
              <div className="space-y-0.5">
                <p className="flex items-center gap-1.5 text-[var(--color-text-muted)]">
                  <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Hạn đăng ký</span>
                </p>
                <p className="font-mono font-semibold text-[var(--color-text-primary)]">
                  {competition.registration_deadline_raw || "Chưa công bố"}
                </p>
              </div>
              <div className="space-y-0.5">
                <p className="flex items-center gap-1.5 text-[var(--color-text-muted)]">
                  <Users className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Quy mô đội (thể lệ)</span>
                </p>
                <p className="font-semibold text-[var(--color-text-primary)]">
                  {competition.team_profile || "Theo thể lệ BTC"}
                </p>
              </div>
              <div className="space-y-0.5">
                <p className="flex items-center gap-1.5 text-[var(--color-text-muted)]">
                  <Building2 className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Đơn vị tổ chức</span>
                </p>
                <p className="font-semibold text-[var(--color-text-primary)]">
                  {competition.organizers.length > 0
                    ? competition.organizers.join(", ")
                    : "Chưa công bố"}
                </p>
              </div>
            </div>

            {(competition.target_audience ||
              competition.location ||
              competition.submission_platform ||
              competition.team_registration_deadline_raw ||
              competition.organizer_contact ||
              competition.requires_advisor === true) && (
              <div className="grid gap-2 border-t border-[var(--color-border)] pt-3 text-xs text-[var(--color-text-muted)] sm:grid-cols-2">
                {competition.target_audience && (
                  <p>
                    <strong className="text-[var(--color-text-primary)]">Đối tượng dự thi: </strong>
                    {competition.target_audience}
                  </p>
                )}
                {(competition.location || competition.submission_platform) && (
                  <p className="flex items-start gap-1">
                    <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    <span>
                      {[competition.location, competition.submission_platform]
                        .filter(Boolean)
                        .join(" · ")}
                    </span>
                  </p>
                )}
                {competition.team_registration_deadline_raw && (
                  <p>
                    <strong className="text-[var(--color-text-primary)]">Hạn chốt danh sách đội: </strong>
                    <span className="font-mono">{competition.team_registration_deadline_raw}</span>
                  </p>
                )}
                {competition.organizer_contact && (
                  <p className="break-words">
                    <strong className="text-[var(--color-text-primary)]">Liên hệ BTC: </strong>
                    {competition.organizer_contact}
                  </p>
                )}
                {competition.requires_advisor === true && (
                  <div className="sm:col-span-2">
                    <span className="inline-flex items-center gap-1.5 rounded-md border border-amber-200 bg-amber-50 px-2.5 py-1 text-[11px] font-semibold text-amber-800 dark:border-amber-900/50 dark:bg-amber-950/30 dark:text-amber-200">
                      <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                      <span>Yêu cầu giảng viên hướng dẫn / cố vấn xác nhận</span>
                    </span>
                  </div>
                )}
              </div>
            )}

            {(competition.required_skills ?? []).length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5 border-t border-[var(--color-border)] pt-3 text-xs">
                <span className="font-semibold text-[var(--color-text-primary)]">Kỹ năng yêu cầu:</span>
                {(competition.required_skills ?? []).map((skill) => (
                  <span
                    key={skill}
                    className="rounded-md bg-[var(--color-surface-subtle)] px-2 py-0.5 text-[11px] text-[var(--color-text-primary)]"
                  >
                    {skill}
                  </span>
                ))}
              </div>
            )}

            {competition.timeline_stages.length > 0 && (
              <div className="border-t border-[var(--color-border)] pt-3">
                <p className="text-xs font-semibold text-[var(--color-text-primary)]">
                  Lộ trình các vòng thi ({competition.timeline_stages.length})
                </p>
                <ol className="mt-2 grid gap-2 sm:grid-cols-2 print:grid-cols-2">
                  {competition.timeline_stages.map((st) => (
                    <li
                      key={st.stage_order}
                      className="rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] px-3 py-2 text-xs"
                    >
                      <p className="font-semibold text-[var(--color-text-primary)]">
                        {st.stage_order}. {st.stage_name}
                      </p>
                      <p className="font-mono text-[11px] text-[var(--color-brand-primary)]">
                        {st.start_date_raw || "?"} &rarr; {st.end_date_raw || "?"}
                      </p>
                    </li>
                  ))}
                </ol>
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--color-border)] pt-3 text-xs">
              <div className="flex flex-wrap items-center gap-4 print:hidden">
                <a
                  href={competition.display_url || competition.canonical_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 font-semibold text-[var(--color-brand-primary)] hover:underline"
                >
                  <span>Trang chính thức BTC</span>
                  <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                </a>
                {competition.official_rules_url && competition.official_rules_url !== competition.canonical_url && (
                  <a
                    href={competition.official_rules_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1.5 font-semibold text-[var(--color-text-primary)] hover:text-[var(--color-brand-primary)] hover:underline"
                  >
                    <span>Thể lệ chính thức</span>
                    <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                  </a>
                )}
              </div>
              <div className="hidden space-y-0.5 font-mono text-[11px] text-slate-700 print:block">
                <p>Trang chính thức BTC: {competition.display_url || competition.canonical_url}</p>
                {competition.official_rules_url && competition.official_rules_url !== competition.canonical_url && (
                  <p>Thể lệ chính thức: {competition.official_rules_url}</p>
                )}
              </div>
            </div>
          </>
        )}
      </section>

      {/* Section 3: Approved Team Members */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-[var(--color-text-primary)]">
            Danh sách Thành viên tham gia ({members.length}/{team.max_members})
          </h2>
          <span className="text-xs text-[var(--color-text-muted)]">
            Chỉ gồm các thành viên chính thức đã tham gia đội
          </span>
        </div>

        <div className="space-y-3">
          {members.map((m, index) => {
            const memberSkills = m.skills ?? [];
            const academicLine = [m.faculty, m.major, m.academic_year]
              .filter(Boolean)
              .join(" · ");

            return (
              <article
                key={m.membership_id}
                className="space-y-2.5 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 print:break-inside-avoid print:rounded-lg print:p-3.5"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold text-[var(--color-text-muted)]">
                        {String(index + 1).padStart(2, "0")}.
                      </span>
                      <h3 className="text-sm font-bold text-[var(--color-text-primary)]">
                        {m.full_name}
                      </h3>
                      {m.member_role === "leader" ? (
                        <span className="inline-flex items-center gap-1 rounded bg-[var(--color-brand-primary)]/10 px-2 py-0.5 text-[11px] font-semibold text-[var(--color-brand-primary)]">
                          <Crown className="h-3 w-3" aria-hidden="true" />
                          <span>Đội trưởng</span>
                        </span>
                      ) : (
                        <span className="rounded bg-[var(--color-surface-subtle)] px-2 py-0.5 text-[11px] font-medium text-[var(--color-text-primary)]">
                          Thành viên
                        </span>
                      )}
                      {m.desired_position && m.member_role !== "leader" && (
                        <span className="rounded border border-[var(--color-brand-primary)]/30 px-2 py-0.5 text-[11px] font-medium text-[var(--color-brand-primary)]">
                          {m.desired_position}
                        </span>
                      )}
                      {m.student_or_staff_id && (
                        <span className="font-mono text-xs text-[var(--color-text-muted)]">
                          Mã: {m.student_or_staff_id}
                        </span>
                      )}
                    </div>
                    {academicLine && (
                      <p className="mt-1 text-xs text-[var(--color-text-muted)]">
                        {academicLine}
                      </p>
                    )}
                  </div>

                  {/* Interactive CV / Portfolio buttons (screen only) */}
                  <div className="flex flex-wrap items-center gap-1.5 print:hidden">
                    {user && m.has_uploaded_cv && (
                      <button
                        type="button"
                        onClick={() => void handleDownloadCv(m)}
                        className="inline-flex min-h-8 items-center gap-1 rounded-lg border border-[var(--color-border)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
                      >
                        <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Xem CV PDF</span>
                      </button>
                    )}
                    {m.cv_url && (
                      <a
                        href={m.cv_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex min-h-8 items-center gap-1 rounded-lg border border-[var(--color-border)] px-2.5 py-1 text-xs font-medium text-[var(--color-brand-primary)] hover:bg-[var(--color-surface-subtle)]"
                      >
                        <span>Link CV</span>
                        <ExternalLink className="h-3 w-3" aria-hidden="true" />
                      </a>
                    )}
                    {m.github_url && (
                      <a
                        href={m.github_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex min-h-8 items-center gap-1 rounded-lg border border-[var(--color-border)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
                      >
                        <Github className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>GitHub</span>
                      </a>
                    )}
                    {m.linkedin_url && (
                      <a
                        href={m.linkedin_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex min-h-8 items-center gap-1 rounded-lg border border-[var(--color-border)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
                      >
                        <Linkedin className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>LinkedIn</span>
                      </a>
                    )}
                  </div>
                </div>

                {(m.email || m.phone) && (
                  <div className="flex flex-wrap items-center gap-4 text-xs text-[var(--color-text-primary)]">
                    {m.email && (
                      <span className="inline-flex items-center gap-1.5 font-mono">
                        <Mail className="h-3.5 w-3.5 text-[var(--color-text-muted)]" aria-hidden="true" />
                        <span>{m.email}</span>
                      </span>
                    )}
                    {m.phone && (
                      <span className="inline-flex items-center gap-1.5 font-mono">
                        <Phone className="h-3.5 w-3.5 text-[var(--color-text-muted)]" aria-hidden="true" />
                        <span>{m.phone}</span>
                      </span>
                    )}
                  </div>
                )}

                {memberSkills.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {memberSkills.map((sk) => (
                      <span
                        key={sk}
                        className="rounded bg-[var(--color-surface-subtle)] px-2 py-0.5 text-[11px] text-[var(--color-text-primary)]"
                      >
                        {sk}
                      </span>
                    ))}
                  </div>
                )}

                {m.bio && (
                  <p className="text-xs leading-relaxed text-[var(--color-text-muted)]">
                    {m.bio}
                  </p>
                )}

                {m.achievements_summary && (
                  <p className="rounded-lg bg-[var(--color-canvas)] px-3 py-2 text-xs text-[var(--color-text-primary)]">
                    <span className="font-semibold">Thành tích nổi bật: </span>
                    <span>{m.achievements_summary}</span>
                  </p>
                )}

                {/* Print-only portfolio URLs */}
                {(m.has_uploaded_cv || m.cv_url || m.github_url || m.linkedin_url) && (
                  <div className="hidden space-y-0.5 border-t border-slate-200 pt-2 font-mono text-[10px] text-slate-700 print:block">
                    {m.has_uploaded_cv && (
                      <p>CV PDF: Đã đính kèm trên hệ thống ({m.cv_filename || "CV.pdf"})</p>
                    )}
                    {m.cv_url && <p>Link CV: {m.cv_url}</p>}
                    {m.github_url && <p>GitHub: {m.github_url}</p>}
                    {m.linkedin_url && <p>LinkedIn: {m.linkedin_url}</p>}
                  </div>
                )}
              </article>
            );
          })}
        </div>
      </section>
    </div>
  );
}
