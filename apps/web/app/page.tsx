import Link from "next/link";
import {
  ArrowRight,
  Bot,
  Brain,
  CirclePlay,
  Code2,
  Compass,
  Cpu,
  Landmark,
  Rocket,
  Search,
  Sparkles,
  UserCircle,
} from "lucide-react";
import { CompetitionCard } from "@/components/competitions/CompetitionCard";
import { FeaturedTabs } from "@/components/home/FeaturedTabs";
import { HomeBentoGrid } from "@/components/home/HomeBentoGrid";
import { HomeTutorial } from "@/components/home/HomeTutorial";
import {
  apiFetch,
  type AnalyticsDashboardDTO,
  type CompetitionSummaryDTO,
  type PaginatedCompetitionsDTO,
} from "@/lib/api-client";
import { formatVndCompact, isSimulatedCompetition } from "@/lib/formatters";

export const dynamic = "force-dynamic";

const QUICK_FILTERS = [
  { label: "Đang mở đăng ký", href: "/competitions?status=open" },
  { label: "Miễn phí tham gia", href: "/competitions?is_free=true" },
  { label: "AI & Data Science", href: "/competitions?domain=ai-data-science" },
  { label: "Software, Web & Mobile", href: "/competitions?domain=software-web-mobile" },
  { label: "Security, IoT & Embedded", href: "/competitions?domain=security-iot-embedded" },
];

const DOMAIN_ICONS: Record<string, typeof Brain> = {
  "ai-data-science": Brain,
  "software-web-mobile": Code2,
  "security-iot-embedded": Cpu,
  "web3-blockchain-fintech": Landmark,
  "startup-design-interdisciplinary": Rocket,
};

function dedupeByBaseName(items: CompetitionSummaryDTO[]): CompetitionSummaryDTO[] {
  const seen = new Set<string>();
  const out: CompetitionSummaryDTO[] = [];
  for (const item of items) {
    const baseKey = item.name
      .replace(/\(Mô phỏng\s*\d{4}\)/gi, "")
      .replace(/\b20\d{2}\b/g, "")
      .replace(/\s+/g, " ")
      .trim()
      .toLowerCase();
    if (seen.has(baseKey)) continue;
    seen.add(baseKey);
    out.push(item);
  }
  return out;
}

function curateHomepageLists(allItems: CompetitionSummaryDTO[]) {
  const realItems = allItems.filter((c) => !isSimulatedCompetition(c.name, c.tagline));
  const simItems = allItems.filter((c) => isSimulatedCompetition(c.name, c.tagline));

  // Prefer real open/upcoming items, then highest prize real items, avoiding duplicate 2026/2027 pairs
  const openReal = realItems.filter((c) => c.registration_status === "open");
  const openSim = simItems.filter((c) => c.registration_status === "open");
  const openPool = dedupeByBaseName([...openReal, ...openSim]);

  const prizePool = dedupeByBaseName([
    ...realItems.filter((c) => c.registration_status === "open" || c.registration_status === "upcoming"),
    ...realItems,
    ...simItems,
  ]);

  const freePool = dedupeByBaseName([
    ...realItems.filter((c) => c.is_free && c.registration_status !== "closed"),
    ...realItems.filter((c) => c.is_free),
    ...simItems.filter((c) => c.is_free),
  ]);

  const spotlight = openReal[0] ?? realItems.find((c) => c.registration_status === "upcoming") ?? realItems[0] ?? allItems[0] ?? null;

  return {
    realCount: realItems.length,
    simulatedCount: simItems.length,
    spotlight,
    openItems: openPool.slice(0, 6),
    prizeItems: prizePool.slice(0, 6),
    freeItems: freePool.slice(0, 6),
  };
}

export default async function HomePage() {
  let overview: AnalyticsDashboardDTO | null = null;
  let allCompetitions: PaginatedCompetitionsDTO | null = null;

  const [overviewRes, compsRes] = await Promise.allSettled([
    apiFetch<AnalyticsDashboardDTO>("/api/v1/analytics/overview?include_simulated=false", {
      next: { revalidate: 120 },
    }),
    apiFetch<PaginatedCompetitionsDTO>("/api/v1/competitions?sort=prize_desc&page_size=60", {
      next: { revalidate: 120 },
    }),
  ]);

  if (overviewRes.status === "fulfilled") {
    overview = overviewRes.value;
  }
  if (compsRes.status === "fulfilled") {
    allCompetitions = compsRes.value;
  }

  const allItems = allCompetitions?.items ?? [];
  const curated = curateHomepageLists(allItems);
  const totalCount = allCompetitions?.total ?? overview?.kpi.total_competitions ?? 0;
  const openCount = overview?.kpi.open_competitions ?? curated.openItems.length;
  const realTotalPrize = allItems
    .filter((c) => !isSimulatedCompetition(c.name, c.tagline))
    .reduce((sum, c) => sum + (c.total_prize_vnd || 0), 0);
  const displayPrizePool =
    curated.simulatedCount > 0 && realTotalPrize > 0
      ? realTotalPrize
      : (overview?.kpi.total_prize_pool_vnd ?? 0);
  const displayCompCount = curated.realCount > 0 ? curated.realCount : totalCount;

  const topOrganizers = (overview?.top_organizers ?? [])
    .filter((o, idx, arr) => arr.findIndex((x) => x.organizer_slug === o.organizer_slug) === idx)
    .slice(0, 8);

  const domains = [...(overview?.domains ?? [])].sort(
    (a, b) => b.competition_count - a.competition_count,
  );

  const spotlightPrompt = curated.spotlight
    ? `/copilot?q=${encodeURIComponent(`Thể lệ, điều kiện dự thi và giải thưởng của ${curated.spotlight.name} như thế nào?`)}`
    : "/copilot";

  return (
    <div className="home-sections space-y-12 pb-6 sm:space-y-14">
      {/* 1. Split Asymmetric Hero (60 / 40) */}
      <section className="bg-dot-grid hero-ambient relative overflow-hidden rounded-3xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 sm:p-8 lg:p-12">
        <div className="grid items-center gap-8 lg:grid-cols-12 lg:gap-10">
          <div className="animate-fade-up lg:col-span-7">
            <Link
              href="/competitions?status=open"
              className="inline-flex min-h-8 items-center gap-2 rounded-full border border-[var(--color-border)] bg-[var(--color-surface)]/90 px-3 py-1 text-xs font-semibold text-[var(--color-text-primary)] shadow-2xs transition-colors hover:border-[var(--color-status-success)]/50"
            >
              <span className="relative flex h-2 w-2" aria-hidden="true">
                <span className="absolute inline-flex h-full w-full rounded-full bg-[var(--color-status-success)] opacity-70 motion-safe:animate-ping" />
                <span className="relative inline-flex h-2 w-2 rounded-full bg-[var(--color-status-success)]" />
              </span>
              <span>
                {openCount > 0 ? `${openCount} cuộc thi đang mở đăng ký` : "Cập nhật từ nguồn chính thức BTC"}
              </span>
              <ArrowRight className="h-3.5 w-3.5 text-[var(--color-text-muted)]" aria-hidden="true" />
            </Link>

            <h1 className="mt-5 text-3xl font-bold leading-tight tracking-tight text-[var(--color-text-primary)] sm:text-4xl lg:text-5xl">
              Tìm đúng cuộc thi,{" "}
              <span className="text-[var(--color-brand-primary)]">hiểu rõ thể lệ</span>{" "}
              trước khi ra sân
            </h1>

            <p className="mt-4 max-w-xl text-sm leading-relaxed text-[var(--color-text-muted)] sm:text-base">
              Khám phá hackathon, sân chơi AI, Lập trình &amp; An toàn thông tin; hỏi nhanh điều lệ kèm trích dẫn nguồn chính thức và ghép đội theo kỹ năng.
            </p>

            <form
              action="/competitions"
              method="get"
              className="mt-6 flex max-w-xl flex-col gap-2 rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-1.5 shadow-sm sm:flex-row sm:items-center"
            >
              <label htmlFor="home-search" className="visually-hidden">
                Tìm kiếm cuộc thi theo tên hoặc lĩnh vực
              </label>
              <div className="relative flex-1">
                <Search
                  className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--color-text-muted)]"
                  aria-hidden="true"
                />
                <input
                  id="home-search"
                  name="q"
                  type="search"
                  placeholder="Tìm AI, Hackathon, Data, Security..."
                  className="min-h-11 w-full rounded-xl bg-transparent pl-9 pr-3 text-sm text-[var(--color-text-primary)] outline-none placeholder:text-[var(--color-text-muted)] focus-visible:ring-2 focus-visible:ring-[var(--color-brand-primary)]"
                />
              </div>
              <button
                type="submit"
                className="inline-flex min-h-11 shrink-0 cursor-pointer items-center justify-center gap-2 whitespace-nowrap rounded-xl bg-[var(--color-brand-primary)] px-5 py-2 text-sm font-semibold text-white transition-opacity hover:opacity-90 dark:text-slate-950"
              >
                <span>Tìm cuộc thi</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </button>
            </form>

            <div className="mt-4 flex flex-wrap items-center gap-2">
              <span className="text-xs font-medium text-[var(--color-text-muted)]">Gợi ý:</span>
              {QUICK_FILTERS.map((chip) => (
                <Link
                  key={chip.href}
                  href={chip.href}
                  className="inline-flex min-h-9 items-center whitespace-nowrap rounded-full border border-[var(--color-border)] bg-[var(--color-surface)]/80 px-3 py-1 text-xs font-medium text-[var(--color-text-primary)] transition-colors hover:border-[var(--color-brand-primary)] hover:text-[var(--color-brand-primary)]"
                >
                  {chip.label}
                </Link>
              ))}
            </div>

            <a
              href="#huong-dan"
              className="mt-4 inline-flex min-h-11 items-center gap-2 rounded-lg px-1 text-sm font-semibold text-[var(--color-brand-primary)] hover:underline focus-visible:outline-2 focus-visible:outline-offset-4"
            >
              <CirclePlay aria-hidden="true" className="size-5" />
              Xem hướng dẫn
            </a>

            {overview && (
              <dl className="mt-8 grid grid-cols-2 gap-x-6 gap-y-4 border-t border-[var(--color-border)] pt-6 sm:grid-cols-4">
                <div>
                  <dt className="text-xs text-[var(--color-text-muted)]">Cuộc thi chính thức</dt>
                  <dd className="mt-1 font-mono text-2xl font-bold tabular-nums text-[var(--color-text-primary)]">
                    {displayCompCount}
                    {curated.simulatedCount > 0 && (
                      <span className="ml-1 text-xs font-normal text-[var(--color-text-muted)]" title="Tổng hợp thêm dữ liệu mô phỏng 2027">
                        (+{curated.simulatedCount})
                      </span>
                    )}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-[var(--color-text-muted)]">Quỹ giải thưởng</dt>
                  <dd className="mt-1 whitespace-nowrap font-mono text-lg font-bold tabular-nums text-[var(--color-brand-accent)] sm:text-xl">
                    {formatVndCompact(displayPrizePool)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-[var(--color-text-muted)]">Miễn phí tham gia</dt>
                  <dd className="mt-1 font-mono text-2xl font-bold tabular-nums text-[var(--color-status-success)]">
                    {overview.kpi.free_participation_pct.toFixed(0)}%
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-[var(--color-text-muted)]">Đơn vị BTC &amp; Tài trợ</dt>
                  <dd className="mt-1 font-mono text-2xl font-bold tabular-nums text-[var(--color-brand-primary)]">
                    {overview.kpi.unique_organizers}
                  </dd>
                </div>
              </dl>
            )}
          </div>

          {/* Right Column: Live Spotlight Stack (Proof-through-Demonstration) */}
          <div className="animate-fade-up-delay-1 space-y-3.5 lg:col-span-5">
            {curated.spotlight ? (
              <>
                <div className="flex items-center justify-between px-1">
                  <span className="inline-flex items-center gap-1.5 font-mono text-[11px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
                    <Sparkles className="h-3.5 w-3.5 text-[var(--color-brand-accent)]" aria-hidden="true" />
                    <span>Tiêu điểm hôm nay</span>
                  </span>
                  <Link href="/competitions" className="text-xs font-medium text-[var(--color-brand-primary)] hover:underline">
                    Tất cả &rarr;
                  </Link>
                </div>
                <CompetitionCard item={curated.spotlight} headingLevel="h2" />
                <Link
                  href={spotlightPrompt}
                  className="group flex items-start gap-3 rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)]/95 p-4 shadow-xs transition-all hover:border-[var(--color-brand-primary)]/40 hover:shadow-md"
                >
                  <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[var(--color-brand-primary)]/10 text-[var(--color-brand-primary)]">
                    <Bot className="h-4 w-4" aria-hidden="true" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="text-xs font-semibold text-[var(--color-text-primary)]">
                      Hỏi nhanh Trợ lý Thể lệ AI
                    </p>
                    <p className="mt-0.5 line-clamp-2 text-[11px] leading-relaxed text-[var(--color-text-muted)]">
                      &ldquo;Điều kiện dự thi, quy mô đội và giải thưởng của {curated.spotlight.name} là gì?&rdquo;
                    </p>
                  </div>
                  <ArrowRight className="mt-1 h-4 w-4 shrink-0 text-[var(--color-text-muted)] transition-transform group-hover:translate-x-0.5 group-hover:text-[var(--color-brand-primary)]" aria-hidden="true" />
                </Link>
              </>
            ) : (
              <div className="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 text-center">
                <Compass className="mx-auto h-10 w-10 text-[var(--color-brand-primary)]" aria-hidden="true" />
                <p className="mt-3 text-sm font-semibold text-[var(--color-text-primary)]">
                  Đang đồng bộ danh sách cuộc thi nổi bật
                </p>
                <Link
                  href="/competitions"
                  className="mt-4 inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-[var(--color-border)] px-4 py-2 text-xs font-semibold text-[var(--color-brand-primary)] hover:bg-[var(--color-surface-subtle)]"
                >
                  <span>Mở trang khám phá</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </div>
            )}
          </div>
        </div>
      </section>

      <HomeTutorial />

      {/* 2. Ecosystem Organizer Trust Strip */}
      {topOrganizers.length > 0 && (
        <section aria-label="Đơn vị tổ chức và đồng hành tiêu biểu" className="space-y-3">
          <p className="text-center font-mono text-[11px] font-medium uppercase tracking-wider text-[var(--color-text-muted)]">
            Tổng hợp dữ liệu cuộc thi từ các đơn vị tổ chức &amp; đồng hành tiêu biểu
          </p>
          <div className="flex flex-wrap items-center justify-center gap-2.5">
            {topOrganizers.map((org) => (
              <span
                key={org.organizer_slug}
                className="inline-flex min-h-9 items-center rounded-full border border-[var(--color-border)] bg-[var(--color-surface)] px-3.5 py-1 text-xs font-medium text-[var(--color-text-muted)]"
              >
                {org.organizer_name}
              </span>
            ))}
          </div>
        </section>
      )}

      {/* 3. Featured Competitions with Interactive Tabs */}
      <FeaturedTabs
        openItems={curated.openItems}
        prizeItems={curated.prizeItems}
        freeItems={curated.freeItems}
        totalCount={totalCount}
      />

      {/* 4. Explore by 5 Domains */}
      {domains.length > 0 && (
        <section aria-label="Khám phá theo nhóm lĩnh vực" className="space-y-5">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <h2 className="text-2xl font-bold tracking-tight text-[var(--color-text-primary)]">
                Khám phá theo Lĩnh vực
              </h2>
              <p className="mt-1 text-sm text-[var(--color-text-muted)]">
                Chọn đúng nhóm chuyên môn để lọc nhanh sân chơi phù hợp định hướng của bạn
              </p>
            </div>
            <Link
              href="/dashboard"
              className="inline-flex min-h-9 items-center gap-1 text-sm font-semibold text-[var(--color-brand-primary)] hover:underline"
            >
              <span>Xem biểu đồ chi tiết</span>
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>

          <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-5">
            {domains.map((dom) => {
              const Icon = DOMAIN_ICONS[dom.domain_slug] || Compass;
              return (
                <Link
                  key={dom.domain_slug}
                  href={`/competitions?domain=${encodeURIComponent(dom.domain_slug)}`}
                  className="group flex flex-col justify-between rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 transition-all duration-200 hover:-translate-y-0.5 hover:border-[var(--color-brand-primary)]/40 hover:shadow-md"
                >
                  <div>
                    <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-[var(--color-surface-subtle)] text-[var(--color-brand-primary)] transition-colors group-hover:bg-[var(--color-brand-primary)] group-hover:text-white dark:group-hover:text-slate-950">
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </span>
                    <h3 className="mt-3 text-sm font-bold leading-snug text-[var(--color-text-primary)]">
                      {dom.domain_group}
                    </h3>
                  </div>
                  <div className="mt-4 space-y-0.5 border-t border-[var(--color-border)] pt-2.5 text-xs">
                    <p className="font-mono font-semibold text-[var(--color-text-primary)] tabular-nums">
                      {dom.competition_count} cuộc thi
                    </p>
                    <p className="font-mono text-[11px] text-[var(--color-brand-accent)] tabular-nums">
                      {formatVndCompact(dom.allocated_prize_vnd)}
                    </p>
                  </div>
                </Link>
              );
            })}
          </div>
        </section>
      )}

      {/* 5. Bento Grid Showcase */}
      <HomeBentoGrid />

      {/* 6. Closing CTA Band */}
      <section className="overflow-hidden rounded-3xl border border-[var(--color-border)] bg-[var(--color-brand-primary)] p-7 text-white dark:bg-[var(--color-surface)] dark:text-[var(--color-text-primary)] sm:p-10">
        <div className="flex flex-col items-start justify-between gap-6 lg:flex-row lg:items-center">
          <div className="max-w-2xl">
            <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">
              Sẵn sàng tìm đồng đội cho mùa thi tiếp theo?
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-white/85 dark:text-[var(--color-text-muted)]">
              Hoàn thiện hồ sơ Mini-CV trong 1 phút để lưu cuộc thi mục tiêu, ghép đội theo kỹ năng bổ trợ và xuất phiếu đội thi PDF chuẩn A4.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link
              href="/profile"
              className="inline-flex min-h-11 items-center gap-2 whitespace-nowrap rounded-xl bg-white px-5 py-2.5 text-sm font-semibold text-[#1E3A8A] transition-opacity hover:opacity-95 dark:bg-[var(--color-brand-primary)] dark:text-slate-950"
            >
              <UserCircle className="h-4 w-4" aria-hidden="true" />
              <span>Tạo Hồ sơ Mini-CV</span>
            </Link>
            <Link
              href="/competitions"
              className="inline-flex min-h-11 items-center gap-2 whitespace-nowrap rounded-xl border border-white/30 bg-white/10 px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-white/20 dark:border-[var(--color-border)] dark:bg-transparent dark:text-[var(--color-text-primary)] dark:hover:bg-[var(--color-surface-subtle)]"
            >
              <Compass className="h-4 w-4" aria-hidden="true" />
              <span>Khám phá ngay</span>
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
