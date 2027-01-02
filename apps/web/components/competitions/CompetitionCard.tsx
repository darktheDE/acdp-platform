"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Calendar, Clock, ExternalLink, FlaskConical, Trophy, Users, XCircle } from "lucide-react";
import type { CompetitionSummaryDTO } from "@/lib/api-client";
import {
  formatCompetitionPrizeLabel,
  formatDeadlineDisplay,
  formatModeLabel,
  formatStatusLabel,
  formatTeamProfileLabel,
  formatVndFull,
  getDeadlineCountdownLabel,
  isSimulatedCompetition,
  stripSimulatedTag,
} from "@/lib/formatters";
import { BookmarkButton } from "@/components/competitions/BookmarkButton";

export function CompetitionCard({
  item,
  headingLevel = "h2",
}: {
  item: CompetitionSummaryDTO;
  headingLevel?: "h2" | "h3";
}) {
  const prizeLabel = formatCompetitionPrizeLabel(item.total_prize_vnd, item.has_scholarship);
  const statusInfo = formatStatusLabel(item.registration_status);
  const simulated = isSimulatedCompetition(item.name, item.tagline);
  const cleanTagline = stripSimulatedTag(item.tagline);
  const deadlineFormatted = formatDeadlineDisplay(item.registration_deadline_raw);
  const [countdownLabel, setCountdownLabel] = useState<string | null>(null);

  useEffect(() => {
    setCountdownLabel(getDeadlineCountdownLabel(item.registration_deadline_raw, item.registration_status));
  }, [item.registration_deadline_raw, item.registration_status]);

  const statusClasses =
    statusInfo.tone === "open"
      ? "bg-emerald-50 text-[var(--color-status-success)] dark:bg-emerald-950/40"
      : statusInfo.tone === "upcoming"
        ? "bg-amber-50 text-[var(--color-status-warning)] dark:bg-amber-950/40"
        : "bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]";

  const HeadingTag = headingLevel;

  return (
    <article
      aria-labelledby={`comp-${item.competition_key}`}
      className="group flex flex-col justify-between rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-5 transition-all duration-200 hover:-translate-y-0.5 hover:border-[var(--color-brand-primary)]/40 hover:shadow-md"
    >
      <div>
        <div className="flex items-start justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${statusClasses}`}>
              {statusInfo.tone === "open" ? (
                <span className="relative flex h-2 w-2" aria-hidden="true">
                  <span className="absolute inline-flex h-full w-full rounded-full bg-current opacity-60 motion-safe:animate-ping" />
                  <span className="relative inline-flex h-2 w-2 rounded-full bg-current" />
                </span>
              ) : statusInfo.tone === "upcoming" ? (
                <Clock className="h-3 w-3" aria-hidden="true" />
              ) : (
                <XCircle className="h-3 w-3" aria-hidden="true" />
              )}
              <span>{statusInfo.label}</span>
            </span>
            {item.is_free && (
              <span className="whitespace-nowrap rounded-full bg-emerald-50/80 px-2 py-0.5 text-[11px] font-medium text-[var(--color-status-success)] dark:bg-emerald-950/30">
                Miễn phí
              </span>
            )}
            {simulated && (
              <span
                title="Bản ghi mô phỏng phục vụ minh họa dữ liệu năm 2027"
                className="inline-flex items-center gap-1 whitespace-nowrap rounded-full border border-[var(--color-border)] bg-[var(--color-canvas)] px-2 py-0.5 text-[11px] font-medium text-[var(--color-text-muted)]"
              >
                <FlaskConical className="h-3 w-3" aria-hidden="true" />
                <span>Mô phỏng</span>
              </span>
            )}
          </div>
          <BookmarkButton competitionKey={item.competition_key} iconOnly />
        </div>

        <HeadingTag
          id={`comp-${item.competition_key}`}
          title={item.name}
          className="mt-3 line-clamp-2 text-base font-semibold leading-snug text-[var(--color-text-primary)]"
        >
          <Link
            href={`/competitions/${item.competition_key}`}
            className="transition-colors hover:text-[var(--color-brand-primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--color-brand-primary)]"
          >
            {item.name}
          </Link>
        </HeadingTag>
        {cleanTagline && (
          <p className="mt-1 line-clamp-1 text-xs text-[var(--color-text-muted)]">{cleanTagline}</p>
        )}

        <div className="mt-4 space-y-2 border-t border-[var(--color-border)] pt-3 text-xs text-[var(--color-text-muted)]">
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-2 font-semibold text-[var(--color-brand-accent)]">
              <Trophy className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span
                className="font-mono tabular-nums"
                title={item.total_prize_vnd > 0 ? formatVndFull(item.total_prize_vnd) : prizeLabel}
              >
                {prizeLabel}
              </span>
            </span>
            <span className="whitespace-nowrap rounded-md bg-[var(--color-surface-subtle)] px-2 py-0.5 text-[11px] font-medium text-[var(--color-text-muted)]">
              {formatModeLabel(item.mode_canonical)}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <span className="inline-flex items-center gap-2">
              <Calendar className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span className="font-mono tabular-nums">Hạn ĐK: {deadlineFormatted}</span>
            </span>
            {countdownLabel && (
              <span className="inline-flex items-center whitespace-nowrap rounded bg-orange-50 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[var(--color-brand-accent)] dark:bg-orange-950/40">
                {countdownLabel}
              </span>
            )}
          </div>
          <div className="flex items-center gap-2">
            <Users className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>{formatTeamProfileLabel(item.team_profile)}</span>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {item.domain_groups.slice(0, 2).map((grp) => (
            <span
              key={grp}
              className="rounded-md border border-[var(--color-border)] bg-[var(--color-canvas)] px-2 py-0.5 text-[11px] text-[var(--color-text-primary)]"
            >
              {grp}
            </span>
          ))}
        </div>
      </div>

      <div className="mt-4 flex items-center gap-2 border-t border-[var(--color-border)] pt-3">
        <Link
          href={`/competitions/${item.competition_key}`}
          className="inline-flex min-h-9 flex-1 items-center justify-center whitespace-nowrap rounded-lg border border-[var(--color-border)] px-3 py-1.5 text-xs font-semibold text-[var(--color-text-primary)] transition-colors hover:bg-[var(--color-surface-subtle)]"
        >
          Chi tiết
        </Link>
        <a
          href={item.display_url || item.canonical_url}
          target="_blank"
          rel="noopener noreferrer"
          aria-label={`Mở nguồn tham khảo chính thức của ${item.name}`}
          className="inline-flex min-h-9 flex-1 items-center justify-center gap-1.5 whitespace-nowrap rounded-lg bg-[var(--color-brand-primary)] px-3 py-1.5 text-xs font-semibold text-white transition-opacity hover:opacity-90 dark:text-slate-950"
        >
          <span>Nguồn BTC</span>
          <ExternalLink className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        </a>
      </div>
    </article>
  );
}
