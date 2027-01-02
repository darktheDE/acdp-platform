import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft, Bot, Calendar, ExternalLink, FlaskConical, MapPin, Trophy, Users } from "lucide-react";
import { BookmarkButton } from "@/components/competitions/BookmarkButton";
import { CompetitionTeamsSection } from "@/components/competitions/CompetitionTeamsSection";
import { apiFetch, ApiError, type CompetitionDetailDTO } from "@/lib/api-client";
import {
  formatCompetitionPrizeLabel,
  formatDeadlineDisplay,
  formatModeLabel,
  formatStatusLabel,
  formatTeamProfileLabel,
  formatVndFull,
  isSimulatedCompetition,
  stripSimulatedTag,
} from "@/lib/formatters";

export const dynamic = "force-dynamic";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ key: string }>;
}): Promise<Metadata> {
  const { key } = await params;
  try {
    const comp = await apiFetch<CompetitionDetailDTO>(`/api/v1/competitions/${key}`, {
      next: { revalidate: 120 },
    });
    const description =
      comp.summary?.slice(0, 155) ||
      `Xem thể lệ, giải thưởng, lộ trình vòng thi và nguồn tham khảo chính thức của ${comp.name}.`;
    return {
      title: comp.name,
      description,
      alternates: { canonical: `/competitions/${key}` },
      openGraph: {
        title: `${comp.name} | ACDP`,
        description,
        type: "article",
      },
    };
  } catch {
    return {
      title: "Chi tiết Cuộc thi",
    };
  }
}

function extractHost(urlStr: string): string {
  try {
    return new URL(urlStr).hostname;
  } catch {
    return "";
  }
}

function formatEligibilityLabel(level: string | null | undefined): string | null {
  if (!level || level === "unknown") return null;
  if (level === "undergraduate") return "Sinh viên đại học";
  if (level === "all_students") return "Học sinh / Sinh viên";
  if (level === "open") return "Mở rộng mọi đối tượng";
  return level;
}

export default async function CompetitionDetailPage({
  params,
}: {
  params: Promise<{ key: string }>;
}) {
  const { key } = await params;
  let comp: CompetitionDetailDTO;
  try {
    comp = await apiFetch<CompetitionDetailDTO>(`/api/v1/competitions/${key}`, {
      next: { revalidate: 120 },
    });
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) {
      notFound();
    }
    throw err;
  }

  const statusInfo = formatStatusLabel(comp.registration_status);
  const prizeLabel = formatCompetitionPrizeLabel(comp.total_prize_vnd, comp.has_scholarship);
  const simulated = isSimulatedCompetition(comp.name, comp.tagline);
  const cleanTagline = stripSimulatedTag(comp.tagline);
  const deadlineFormatted = formatDeadlineDisplay(comp.registration_deadline_raw);
  const isSubmissionUrl = Boolean(comp.submission_platform && /^https?:\/\//i.test(comp.submission_platform.trim()));
  const canonicalHost = extractHost(comp.canonical_url);
  const copilotQuery = new URLSearchParams();
  if (canonicalHost) copilotQuery.set("domain", canonicalHost);
  copilotQuery.set("q", `Thể lệ, điều kiện dự thi và giải thưởng của ${comp.name} như thế nào?`);
  const copilotHref = `/copilot?${copilotQuery.toString()}`;

  return (
    <div className="space-y-6">
      <div>
        <Link
          href="/competitions"
          className="inline-flex min-h-9 items-center gap-1.5 text-sm font-medium text-[var(--color-brand-primary)] hover:underline"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>Quay lại danh sách cuộc thi</span>
        </Link>
      </div>

      <section className="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-md bg-[var(--color-surface-subtle)] px-2.5 py-1 text-xs font-semibold text-[var(--color-text-primary)]">
            {statusInfo.label}
          </span>
          {comp.is_free && (
            <span className="rounded-md bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-[var(--color-status-success)] dark:bg-emerald-950/40">
              Miễn phí tham gia
            </span>
          )}
          <span className="rounded-md bg-[var(--color-surface-subtle)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-muted)]">
            {formatModeLabel(comp.mode_canonical)}
          </span>
          {simulated && (
            <span className="inline-flex items-center gap-1 rounded-md border border-[var(--color-border)] bg-[var(--color-canvas)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-muted)]">
              <FlaskConical className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Dữ liệu mô phỏng</span>
            </span>
          )}
          {comp.domain_groups.map((grp) => (
            <span
              key={grp}
              className="rounded-md border border-[var(--color-border)] px-2.5 py-1 text-xs text-[var(--color-text-primary)]"
            >
              {grp}
            </span>
          ))}
        </div>

        <h1 className="mt-3 text-2xl font-bold tracking-tight text-[var(--color-text-primary)] sm:text-3xl">
          {comp.name}
        </h1>
        {cleanTagline && <p className="mt-1 text-sm text-[var(--color-text-muted)]">{cleanTagline}</p>}
        {comp.summary && <p className="mt-4 text-sm leading-relaxed text-[var(--color-text-primary)]">{comp.summary}</p>}

        <div className="mt-6 grid gap-3 border-t border-[var(--color-border)] pt-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
          <div className="flex items-center gap-2 font-semibold text-[var(--color-brand-accent)]">
            <Trophy className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span className="font-mono tabular-nums" title={formatVndFull(comp.total_prize_vnd)}>
              {prizeLabel}
            </span>
          </div>
          <div className="flex items-center gap-2 text-[var(--color-text-muted)]">
            <Calendar className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span className="font-mono tabular-nums">Hạn ĐK: {deadlineFormatted}</span>
          </div>
          <div className="flex items-center gap-2 text-[var(--color-text-muted)]">
            <Users className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{formatTeamProfileLabel(comp.team_profile)}</span>
          </div>
          <div className="flex items-center gap-2 text-[var(--color-text-muted)]">
            <MapPin className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{comp.location || formatModeLabel(comp.mode_canonical)}</span>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap gap-3">
          <a
            href={comp.display_url || comp.canonical_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex min-h-10 items-center gap-2 rounded-lg bg-[var(--color-brand-primary)] px-4 py-2 text-sm font-semibold text-white dark:text-slate-950"
          >
            <span>Nguồn tham khảo</span>
            <ExternalLink className="h-4 w-4" aria-hidden="true" />
          </a>
          {comp.official_rules_url && comp.official_rules_url !== comp.canonical_url && (
            <a
              href={comp.official_rules_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-10 items-center gap-2 rounded-lg border border-[var(--color-border)] px-4 py-2 text-sm font-semibold text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
            >
              <span>Thể lệ chính thức</span>
              <ExternalLink className="h-4 w-4" aria-hidden="true" />
            </a>
          )}
          <Link
            href={copilotHref}
            className="inline-flex min-h-10 items-center gap-2 rounded-lg border border-[var(--color-border)] px-4 py-2 text-sm font-semibold text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
          >
            <Bot className="h-4 w-4" aria-hidden="true" />
            <span>Hỏi trợ lý về thể lệ cuộc thi này</span>
          </Link>
          <a
            href="#competition-teams"
            className="inline-flex min-h-10 items-center gap-2 rounded-lg border border-[var(--color-brand-primary)]/40 bg-[var(--color-brand-primary)]/5 px-4 py-2 text-sm font-semibold text-[var(--color-brand-primary)] hover:bg-[var(--color-brand-primary)]/10"
          >
            <Users className="h-4 w-4" aria-hidden="true" />
            <span>Tìm &amp; Lập đội thi</span>
          </a>
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          {comp.challenge_overview && (
            <section className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
              <h2 className="text-base font-semibold text-[var(--color-text-primary)]">
                Nội dung &amp; Đề bài Thử thách
              </h2>
              <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-[var(--color-text-muted)]">
                {comp.challenge_overview}
              </p>
            </section>
          )}

          <section className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
            <h2 className="text-base font-semibold text-[var(--color-text-primary)]">
              Cơ cấu Giải thưởng ({comp.prizes.length})
            </h2>
            {comp.prizes.length === 0 ? (
              <p className="mt-2 text-sm text-[var(--color-text-muted)]">
                Thông tin cơ cấu giải chi tiết xem thêm tại nguồn tham khảo.
              </p>
            ) : (
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <caption className="visually-hidden">Chi tiết giải thưởng cuộc thi</caption>
                  <thead className="bg-[var(--color-surface-subtle)]">
                    <tr>
                      <th scope="col" className="px-3 py-2">Hạng giải</th>
                      <th scope="col" className="px-3 py-2">Phần thưởng</th>
                      <th scope="col" className="px-3 py-2 text-right">Quy đổi VNĐ</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comp.prizes.map((p) => (
                      <tr key={p.tier_rank} className="border-t border-[var(--color-border)]">
                        <td className="px-3 py-2 font-medium">{p.tier_name}</td>
                        <td className="px-3 py-2">{p.reward_description}</td>
                        <td className="px-3 py-2 text-right font-mono tabular-nums">
                          {p.estimated_value_vnd > 0 ? formatVndFull(p.estimated_value_vnd) : p.is_scholarship ? "Học bổng" : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {comp.total_prize_vnd > 0 &&
              comp.prizes.length > 0 &&
              comp.prizes.every((p) => (p.estimated_value_vnd || 0) <= 0) && (
                <p className="mt-3 rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] px-3 py-2 text-xs text-[var(--color-text-muted)]">
                  Tổng giá trị quỹ giải thưởng theo công bố BTC:{" "}
                  <strong className="font-mono text-[var(--color-brand-accent)]">
                    {formatVndFull(comp.total_prize_vnd)}
                  </strong>{" "}
                  (bao gồm học bổng hoặc hiện vật quy đổi).
                </p>
              )}
          </section>

          <section className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
            <h2 className="text-base font-semibold text-[var(--color-text-primary)]">
              Lộ trình các Vòng thi ({comp.timeline_stages.length})
            </h2>
            {comp.timeline_stages.length === 0 ? (
              <p className="mt-2 text-sm text-[var(--color-text-muted)]">
                Lịch trình chi tiết các vòng thi xem thêm tại nguồn tham khảo.
              </p>
            ) : (
              <ol className="mt-4 space-y-4 border-l-2 border-[var(--color-border)] pl-4">
                {comp.timeline_stages.map((st) => (
                  <li key={st.stage_order} className="relative">
                    <p className="text-sm font-semibold text-[var(--color-text-primary)]">
                      {st.stage_order}. {st.stage_name}
                    </p>
                    <p className="font-mono text-xs text-[var(--color-brand-primary)]">
                      {st.start_date_raw || "?"} &rarr; {st.end_date_raw || "?"}
                    </p>
                    {st.description && (
                      <p className="mt-1 text-xs text-[var(--color-text-muted)]">{st.description}</p>
                    )}
                  </li>
                ))}
              </ol>
            )}
          </section>

          <CompetitionTeamsSection
            competitionKey={comp.competition_key}
            competitionName={comp.name}
          />
        </div>

        <aside className="space-y-4">
          <BookmarkButton competitionKey={comp.competition_key} />
          <div className="space-y-2 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 text-xs">
            <h2 className="text-sm font-semibold text-[var(--color-text-primary)]">Thông tin Dự thi &amp; BTC</h2>
            {comp.target_audience && (
              <p className="text-[var(--color-text-muted)]">
                <strong>Đối tượng:</strong> {comp.target_audience}
              </p>
            )}
            <p className="text-[var(--color-text-muted)]">
              <strong>Lệ phí:</strong> {comp.is_free ? "Miễn phí" : "Theo thể lệ BTC"}
            </p>
            <p className="text-[var(--color-text-muted)]">
              <strong>BTC:</strong> {comp.organizers.join(", ") || "Chưa công bố"}
            </p>
            {comp.partners_and_sponsors.length > 0 && (
              <p className="text-[var(--color-text-muted)]">
                <strong>Đối tác &amp; Tài trợ:</strong> {comp.partners_and_sponsors.join(", ")}
              </p>
            )}
            {comp.submission_platform && (
              <p className="break-words text-[var(--color-text-muted)]">
                <strong>Nền tảng nộp bài:</strong>{" "}
                {isSubmissionUrl ? (
                  <a
                    href={comp.submission_platform.trim()}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="break-all font-medium text-[var(--color-brand-primary)] underline-offset-2 hover:underline"
                  >
                    {comp.submission_platform.trim()}
                  </a>
                ) : (
                  comp.submission_platform
                )}
              </p>
            )}
            {comp.team_registration_deadline_raw && (
              <p className="text-[var(--color-text-muted)]">
                <strong>Hạn chốt đội:</strong> {formatDeadlineDisplay(comp.team_registration_deadline_raw)}
              </p>
            )}
            {comp.is_individual_allowed !== null && comp.is_individual_allowed !== undefined && (
              <p className="text-[var(--color-text-muted)]">
                <strong>Thi cá nhân:</strong>{" "}
                {comp.is_individual_allowed ? "Cho phép đăng ký 1 người" : "Yêu cầu theo đội"}
              </p>
            )}
            {formatEligibilityLabel(comp.eligibility_level) && (
              <p className="text-[var(--color-text-muted)]">
                <strong>Bậc đối tượng:</strong> {formatEligibilityLabel(comp.eligibility_level)}
              </p>
            )}
            {comp.requires_advisor !== null && comp.requires_advisor !== undefined && (
              <p className="text-[var(--color-text-muted)]">
                <strong>Yêu cầu cố vấn:</strong> {comp.requires_advisor ? "Có yêu cầu cố vấn" : "Không bắt buộc"}
              </p>
            )}
            {comp.organizer_contact && (
              <p className="break-words text-[var(--color-text-muted)]">
                <strong>Liên hệ BTC:</strong> {comp.organizer_contact}
              </p>
            )}
            {(comp.allowed_majors ?? []).length > 0 && (
              <p className="text-[var(--color-text-muted)]">
                <strong>Ngành ưu tiên:</strong> {(comp.allowed_majors ?? []).join(", ")}
              </p>
            )}
            {(comp.required_skills ?? []).length > 0 && (
              <div className="pt-1">
                <p className="mb-1.5 font-semibold text-[var(--color-text-primary)]">Kỹ năng yêu cầu:</p>
                <div className="flex flex-wrap gap-1.5">
                  {(comp.required_skills ?? []).map((skill) => (
                    <span
                      key={skill}
                      className="rounded-md bg-[var(--color-surface-subtle)] px-2 py-0.5 text-[11px] font-medium text-[var(--color-text-primary)]"
                    >
                      {skill}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        </aside>
      </div>
    </div>
  );
}
