import type { Metadata } from "next";
import Link from "next/link";
import { DomainBarChart } from "@/components/charts/DomainBarChart";
import { ModeDonutChart } from "@/components/charts/ModeDonutChart";
import { OrganizerRanking } from "@/components/charts/OrganizerRanking";
import { SeasonalityChart } from "@/components/charts/SeasonalityChart";
import { apiFetch, type AnalyticsDashboardDTO } from "@/lib/api-client";
import { formatVndCompact, formatVndFull } from "@/lib/formatters";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Thống kê & Xu hướng",
};

export default async function DashboardPage() {
  const data = await apiFetch<AnalyticsDashboardDTO>("/api/v1/analytics/overview");
  const { kpi } = data;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-1 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--color-text-primary)] sm:text-3xl">
            Thống kê &amp; Xu hướng Cuộc thi
          </h1>
          <p className="mt-1 text-sm text-[var(--color-text-muted)]">
            Phân tích phân bổ lĩnh vực, mùa cao điểm theo tháng và hình thức thi đấu giúp bạn chọn cuộc thi phù hợp
          </p>
        </div>
        <span className="font-mono text-xs text-[var(--color-text-muted)]">
          {kpi.unique_domains} lĩnh vực · {kpi.unique_organizers} đơn vị
        </span>
      </div>

      <section aria-label="Chỉ số KPI tổng quan" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Link
          href="/competitions"
          className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 transition-colors hover:border-[var(--color-brand-primary)]"
        >
          <p className="text-xs font-medium text-[var(--color-text-muted)]">Tổng số cuộc thi</p>
          <p className="mt-1 font-mono text-3xl font-bold tabular-nums text-[var(--color-text-primary)]">
            {kpi.total_competitions}
          </p>
          <p className="mt-1 text-xs text-[var(--color-brand-primary)]">
            Xem danh sách {kpi.unique_domains} lĩnh vực &rarr;
          </p>
        </Link>

        <Link
          href="/competitions?status=open"
          className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 transition-colors hover:border-[var(--color-brand-primary)]"
        >
          <p className="text-xs font-medium text-[var(--color-text-muted)]">Đang mở đăng ký</p>
          <p
            className={`mt-1 font-mono text-3xl font-bold tabular-nums ${
              kpi.open_competitions > 0 ? "text-[var(--color-status-success)]" : "text-[var(--color-text-muted)]"
            }`}
          >
            {kpi.open_competitions}
          </p>
          <p className="mt-1 text-xs text-[var(--color-text-muted)]">
            Lọc nhanh các cuộc thi đang nhận đơn &rarr;
          </p>
        </Link>

        <Link
          href="/competitions?is_free=true"
          className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 transition-colors hover:border-[var(--color-brand-primary)]"
        >
          <p className="text-xs font-medium text-[var(--color-text-muted)]">Miễn phí tham gia</p>
          <p className="mt-1 font-mono text-3xl font-bold tabular-nums text-[var(--color-status-success)]">
            {kpi.free_participation_pct.toFixed(0)}%
          </p>
          <p className="mt-1 text-xs text-[var(--color-text-muted)]">
            {kpi.scholarship_competitions} cuộc thi có học bổng &rarr;
          </p>
        </Link>

        <Link
          href="/competitions?sort=prize_desc"
          className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 transition-colors hover:border-[var(--color-brand-primary)]"
        >
          <p className="text-xs font-medium text-[var(--color-text-muted)]">Tổng quỹ giải thưởng</p>
          <p
            title={formatVndFull(kpi.total_prize_pool_vnd)}
            className="mt-1 font-mono text-2xl font-bold tabular-nums text-[var(--color-brand-accent)]"
          >
            {formatVndCompact(kpi.total_prize_pool_vnd)}
          </p>
          <p className="mt-1 text-xs text-[var(--color-text-muted)]">
            Xếp hạng theo giá trị giải thưởng &rarr;
          </p>
        </Link>
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <DomainBarChart data={data.domains} />
        <SeasonalityChart data={data.seasonality} />
        <ModeDonutChart data={data.mode_team_matrix} />
        <OrganizerRanking data={data.top_organizers} />
      </div>
    </div>
  );
}
