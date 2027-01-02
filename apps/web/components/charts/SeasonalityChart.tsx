"use client";

import { useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartCard } from "@/components/charts/ChartCard";
import type { SeasonalityMetricDTO } from "@/lib/api-client";
import { formatVndCompact } from "@/lib/formatters";

type ViewMode = "month" | "term";

const TERM_COLORS: Record<string, string> = {
  HK1: "var(--color-chart-1)",
  HK2: "var(--color-chart-2)",
  "Hè": "var(--color-chart-3)",
};

const TERM_ORDER: Record<string, number> = {
  HK1: 1,
  HK2: 2,
  "Hè": 3,
};

const EXAM_WINDOW_MONTHS = new Set([1, 4, 6, 7, 10]);

function getTermColor(term: string | null | undefined): string {
  if (!term) return "var(--color-chart-1)";
  return TERM_COLORS[term] ?? "var(--color-chart-4)";
}

interface TermAggRow {
  label: string;
  academic_year: string;
  academic_term: string;
  competition_count: number;
  total_prize_vnd: number;
}

interface MonthlyAggRow {
  label: string;
  year: number;
  month: number;
  competition_count: number;
  total_prize_vnd: number;
  academic_year: string;
  academic_term: string;
  termLabel: string;
  dominantCount: number;
}

export function SeasonalityChart({ data }: { data: SeasonalityMetricDTO[] }) {
  const [mounted, setMounted] = useState(false);
  const [viewMode, setViewMode] = useState<ViewMode>("month");

  useEffect(() => {
    setMounted(true);
  }, []);

  const monthlyData = useMemo<MonthlyAggRow[]>(() => {
    const grouped = new Map<string, MonthlyAggRow & { termCounts: Map<string, number>; terms: string[]; years: string[] }>();
    for (const s of data) {
      if (s.year === null || s.month === null) continue;
      const key = `${s.year}-${String(s.month).padStart(2, "0")}`;
      const term = s.academic_term || "Chưa rõ";
      const acadYear = s.academic_year || "Chưa rõ";
      const existing = grouped.get(key);
      if (existing) {
        existing.competition_count += s.competition_count;
        existing.total_prize_vnd += s.total_prize_vnd;
        existing.termCounts.set(term, (existing.termCounts.get(term) ?? 0) + s.competition_count);
        if (!existing.terms.includes(term)) existing.terms.push(term);
        if (!existing.years.includes(acadYear)) existing.years.push(acadYear);
      } else {
        grouped.set(key, {
          label: `${String(s.month).padStart(2, "0")}/${String(s.year).slice(-2)}`,
          year: s.year,
          month: s.month,
          competition_count: s.competition_count,
          total_prize_vnd: s.total_prize_vnd,
          academic_year: acadYear,
          academic_term: term,
          termLabel: term,
          dominantCount: s.competition_count,
          termCounts: new Map([[term, s.competition_count]]),
          terms: [term],
          years: [acadYear],
        });
      }
    }
    return Array.from(grouped.values())
      .map((row) => {
        let dominantTerm = row.academic_term;
        let maxCnt = -1;
        for (const [t, cnt] of row.termCounts.entries()) {
          if (cnt > maxCnt) {
            maxCnt = cnt;
            dominantTerm = t;
          }
        }
        return {
          label: row.label,
          year: row.year,
          month: row.month,
          competition_count: row.competition_count,
          total_prize_vnd: row.total_prize_vnd,
          academic_year: row.years.join(" / "),
          academic_term: dominantTerm,
          termLabel: row.terms.join(" / "),
          dominantCount: maxCnt,
        };
      })
      .sort((a, b) => (a.year !== b.year ? a.year - b.year : a.month - b.month));
  }, [data]);

  const termData = useMemo<TermAggRow[]>(() => {
    const grouped = new Map<string, TermAggRow>();
    for (const row of data) {
      if (!row.academic_term || row.academic_term === "Không xác định") continue;
      const year = row.academic_year || "Chưa rõ";
      const term = row.academic_term;
      const key = `${year}|${term}`;
      const existing = grouped.get(key);
      if (existing) {
        existing.competition_count += row.competition_count;
        existing.total_prize_vnd += row.total_prize_vnd;
      } else {
        grouped.set(key, {
          label: `${term} (${year.slice(2, 4)}-${year.slice(-2)})`,
          academic_year: year,
          academic_term: term,
          competition_count: row.competition_count,
          total_prize_vnd: row.total_prize_vnd,
        });
      }
    }
    return Array.from(grouped.values()).sort((a, b) => {
      if (a.academic_year !== b.academic_year) {
        return a.academic_year.localeCompare(b.academic_year);
      }
      return (TERM_ORDER[a.academic_term] ?? 9) - (TERM_ORDER[b.academic_term] ?? 9);
    });
  }, [data]);

  return (
    <ChartCard
      title="Mùa cao điểm Cuộc thi theo Tháng & Học kỳ"
      subtitle="Phân bổ theo tháng và khung học kỳ HK1 (22 tuần) · HK2 (22 tuần) · Hè (4 tuần)"
      ariaLabel="Biểu đồ số lượng cuộc thi theo tháng và học kỳ"
      tableContent={
        <table className="w-full text-left text-xs">
          <caption className="visually-hidden">Số liệu cuộc thi theo tháng và học kỳ</caption>
          <thead className="bg-[var(--color-surface-subtle)] text-[var(--color-text-primary)]">
            <tr>
              <th scope="col" className="px-3 py-2">Tháng / Năm</th>
              <th scope="col" className="px-3 py-2">Học kỳ</th>
              <th scope="col" className="px-3 py-2 text-right">Số cuộc thi</th>
              <th scope="col" className="px-3 py-2 text-right">Tổng giải</th>
            </tr>
          </thead>
          <tbody>
            {data.map((s, idx) => (
              <tr key={`${s.year}-${s.month}-${idx}`} className="border-t border-[var(--color-border)]">
                <td className="px-3 py-2 font-mono">
                  {s.year && s.month ? `${String(s.month).padStart(2, "0")}/${s.year}` : "Chưa rõ"}
                </td>
                <td className="px-3 py-2">
                  {s.academic_term ? `${s.academic_term} (${s.academic_year})` : "Chưa rõ"}
                </td>
                <td className="px-3 py-2 text-right font-mono tabular-nums">{s.competition_count}</td>
                <td className="px-3 py-2 text-right font-mono tabular-nums">{formatVndCompact(s.total_prize_vnd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      }
    >
      <div className="flex h-full flex-col gap-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="inline-flex rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] p-0.5 text-[11px]">
            <button
              type="button"
              onClick={() => setViewMode("month")}
              className={`min-h-9 rounded-md px-3 py-1 font-medium transition-colors ${
                viewMode === "month"
                  ? "bg-[var(--color-brand-primary)] text-white dark:text-slate-950"
                  : "text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)]"
              }`}
            >
              Theo tháng
            </button>
            <button
              type="button"
              onClick={() => setViewMode("term")}
              className={`min-h-9 rounded-md px-3 py-1 font-medium transition-colors ${
                viewMode === "term"
                  ? "bg-[var(--color-brand-primary)] text-white dark:text-slate-950"
                  : "text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)]"
              }`}
            >
              Theo học kỳ (HK1 · HK2 · Hè)
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-[11px] text-[var(--color-text-muted)]">
            <span className="inline-flex items-center gap-1">
              <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: TERM_COLORS.HK1 }} />
              HK1 (17/08–16/01)
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: TERM_COLORS.HK2 }} />
              HK2 (17/01–10/07)
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: TERM_COLORS["Hè"] }} />
              Hè (11/07–16/08)
            </span>
          </div>
        </div>

        <div className="min-h-0 flex-1">
          {mounted ? (
            viewMode === "month" ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={monthlyData} margin={{ top: 8, right: 16, left: 0, bottom: 12 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border)" />
                  <XAxis dataKey="label" tick={{ fill: "var(--color-text-muted)", fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fill: "var(--color-text-muted)", fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "var(--color-surface)",
                      borderColor: "var(--color-border)",
                      color: "var(--color-text-primary)",
                      fontSize: "12px",
                    }}
                    formatter={(value, _name, item) => {
                      const payload = item?.payload as (SeasonalityMetricDTO & { termLabel?: string }) | undefined;
                      const prizeText =
                        payload && payload.total_prize_vnd > 0 ? ` (${formatVndCompact(payload.total_prize_vnd)})` : "";
                      const examNote =
                        payload?.month && EXAM_WINDOW_MONTHS.has(payload.month)
                          ? " — lưu ý: giai đoạn thường trùng lịch thi cuối đợt"
                          : "";
                      return [
                        `${String(value)} cuộc thi${prizeText}${examNote}`,
                        payload?.termLabel ? `${payload.termLabel} · ${payload.academic_year}` : "Số lượng",
                      ];
                    }}
                  />
                  <Bar dataKey="competition_count" name="Số cuộc thi" radius={[4, 4, 0, 0]}>
                    {monthlyData.map((entry) => (
                      <Cell key={`month-cell-${entry.label}`} fill={getTermColor(entry.academic_term)} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={termData} margin={{ top: 8, right: 16, left: 0, bottom: 12 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border)" />
                  <XAxis dataKey="label" tick={{ fill: "var(--color-text-muted)", fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fill: "var(--color-text-muted)", fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "var(--color-surface)",
                      borderColor: "var(--color-border)",
                      color: "var(--color-text-primary)",
                      fontSize: "12px",
                    }}
                    formatter={(value, _name, item) => {
                      const payload = item?.payload as TermAggRow | undefined;
                      const prizeText =
                        payload && payload.total_prize_vnd > 0 ? ` (${formatVndCompact(payload.total_prize_vnd)})` : "";
                      return [
                        `${String(value)} cuộc thi${prizeText}`,
                        payload ? `${payload.academic_term} · Năm học ${payload.academic_year}` : "Số lượng",
                      ];
                    }}
                  />
                  <Bar dataKey="competition_count" name="Số cuộc thi" radius={[4, 4, 0, 0]}>
                    {termData.map((entry) => (
                      <Cell key={`term-cell-${entry.academic_year}-${entry.academic_term}`} fill={getTermColor(entry.academic_term)} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            )
          ) : (
            <div className="h-full w-full animate-pulse rounded-lg bg-[var(--color-surface-subtle)]" />
          )}
        </div>
      </div>
    </ChartCard>
  );
}
