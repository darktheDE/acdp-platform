"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowRight, CheckCircle2, Gift, Trophy } from "lucide-react";
import { CompetitionCard } from "@/components/competitions/CompetitionCard";
import type { CompetitionSummaryDTO } from "@/lib/api-client";

type TabId = "open" | "prize" | "free";

export function FeaturedTabs({
  openItems,
  prizeItems,
  freeItems,
  totalCount,
}: {
  openItems: CompetitionSummaryDTO[];
  prizeItems: CompetitionSummaryDTO[];
  freeItems: CompetitionSummaryDTO[];
  totalCount: number;
}) {
  const defaultTab: TabId = openItems.length > 0 ? "open" : "prize";
  const [activeTab, setActiveTab] = useState<TabId>(defaultTab);

  const tabs: Array<{ id: TabId; label: string; count: number; icon: typeof Trophy; href: string }> = [
    {
      id: "open",
      label: "Đang mở đăng ký",
      count: openItems.length,
      icon: CheckCircle2,
      href: "/competitions?status=open",
    },
    {
      id: "prize",
      label: "Giải thưởng cao nhất",
      count: prizeItems.length,
      icon: Trophy,
      href: "/competitions?sort=prize_desc",
    },
    {
      id: "free",
      label: "Miễn phí tham gia",
      count: freeItems.length,
      icon: Gift,
      href: "/competitions?is_free=true",
    },
  ];

  const items =
    activeTab === "open" ? openItems : activeTab === "prize" ? prizeItems : freeItems;
  const currentTab = tabs.find((t) => t.id === activeTab) ?? tabs[0];

  return (
    <section aria-label="Sân chơi nổi bật" className="space-y-5">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-[var(--color-text-primary)]">
            Sân chơi Nổi bật
          </h2>
          <p className="mt-1 text-sm text-[var(--color-text-muted)]">
            Ưu tiên hiển thị cuộc thi chính thức đang nhận đăng ký và có quỹ giải thưởng cao
          </p>
        </div>

        <Link
          href="/competitions"
          className="inline-flex min-h-9 shrink-0 items-center gap-1.5 text-sm font-semibold text-[var(--color-brand-primary)] hover:underline"
        >
          <span>Xem toàn bộ ({totalCount})</span>
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </Link>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          role="tablist"
          aria-label="Lọc nhanh cuộc thi nổi bật"
          className="inline-flex flex-wrap gap-1 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-1"
        >
          {tabs.map((tab) => {
            const Icon = tab.icon;
            const selected = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={selected}
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex min-h-9 cursor-pointer items-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                  selected
                    ? "bg-[var(--color-brand-primary)] text-white dark:text-slate-950"
                    : "text-[var(--color-text-muted)] hover:bg-[var(--color-surface-subtle)] hover:text-[var(--color-text-primary)]"
                }`}
              >
                <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        <Link
          href={currentTab.href}
          className="inline-flex min-h-9 items-center gap-1 text-xs font-medium text-[var(--color-text-muted)] hover:text-[var(--color-brand-primary)] hover:underline"
        >
          <span>Mở bộ lọc &ldquo;{currentTab.label}&rdquo;</span>
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Link>
      </div>

      {items.length > 0 ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((item) => (
            <CompetitionCard key={item.competition_key} item={item} headingLevel="h3" />
          ))}
        </div>
      ) : (
        <div className="rounded-2xl border border-dashed border-[var(--color-border)] bg-[var(--color-surface)] p-8 text-center text-sm text-[var(--color-text-muted)]">
          Chưa có cuộc thi nào trong nhóm này.{" "}
          <Link href="/competitions" className="font-semibold text-[var(--color-brand-primary)] hover:underline">
            Xem tất cả cuộc thi
          </Link>
        </div>
      )}
    </section>
  );
}
