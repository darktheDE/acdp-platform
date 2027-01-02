"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { ChartCard } from "@/components/charts/ChartCard";
import type { ModeTeamMetricDTO } from "@/lib/api-client";

const MODE_COLORS = [
  "var(--color-chart-1)",
  "var(--color-chart-2)",
  "var(--color-chart-3)",
  "var(--color-chart-5)",
];

const MODE_LABELS: Record<string, string> = {
  Online: "Trực tuyến (Online)",
  Offline: "Trực tiếp (Offline)",
  Hybrid: "Kết hợp (Hybrid)",
  Unknown: "Chưa rõ",
};

const TEAM_LABELS: Record<string, string> = {
  "Individual (1)": "Cá nhân (1 người)",
  "Small Team (2-4)": "Nhóm nhỏ (2–4 người)",
  "Large Team (5+)": "Nhóm lớn (5+ người)",
  Unspecified: "Chưa rõ quy mô",
};

export function ModeDonutChart({ data }: { data: ModeTeamMetricDTO[] }) {
  const router = useRouter();
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  const byMode = Object.values(
    data.reduce<Record<string, { mode: string; label: string; count: number }>>((acc, row) => {
      if (!acc[row.mode_canonical]) {
        acc[row.mode_canonical] = {
          mode: row.mode_canonical,
          label: MODE_LABELS[row.mode_canonical] || row.mode_canonical,
          count: 0,
        };
      }
      acc[row.mode_canonical].count += row.competition_count;
      return acc;
    }, {}),
  );

  const byTeam = Object.values(
    data.reduce<Record<string, { profile: string; label: string; count: number }>>((acc, row) => {
      if (!acc[row.team_profile]) {
        acc[row.team_profile] = {
          profile: row.team_profile,
          label: TEAM_LABELS[row.team_profile] || row.team_profile,
          count: 0,
        };
      }
      acc[row.team_profile].count += row.competition_count;
      return acc;
    }, {}),
  ).sort((a, b) => b.count - a.count);

  return (
    <ChartCard
      title="Hình thức Tổ chức & Quy mô Đội"
      subtitle="Nhấp vào hình thức thi để lọc nhanh; đối chiếu số lượng thi cá nhân hay lập nhóm"
      ariaLabel="Biểu đồ tròn phân bố hình thức tổ chức và quy mô đội thi"
      chartContainerClassName="min-h-80 w-full min-w-0 sm:h-80"
      tableContent={
        <table className="w-full text-left text-xs">
          <caption className="visually-hidden">Ma trận hình thức tổ chức và quy mô đội thi</caption>
          <thead className="bg-[var(--color-surface-subtle)] text-[var(--color-text-primary)]">
            <tr>
              <th scope="col" className="px-3 py-2">Hình thức</th>
              <th scope="col" className="px-3 py-2">Quy mô đội</th>
              <th scope="col" className="px-3 py-2 text-right">Số cuộc thi</th>
            </tr>
          </thead>
          <tbody>
            {data.map((row, idx) => (
              <tr key={`${row.mode_canonical}-${row.team_profile}-${idx}`} className="border-t border-[var(--color-border)]">
                <td className="px-3 py-2 font-medium">{MODE_LABELS[row.mode_canonical] || row.mode_canonical}</td>
                <td className="px-3 py-2">{TEAM_LABELS[row.team_profile] || row.team_profile}</td>
                <td className="px-3 py-2 text-right font-mono tabular-nums">{row.competition_count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      }
    >
      {mounted ? (
        <div className="flex h-full flex-col items-center justify-center gap-4 sm:flex-row">
          <div className="h-52 w-full shrink-0 sm:h-56 sm:w-1/2">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={byMode}
                  dataKey="count"
                  nameKey="label"
                  innerRadius={48}
                  outerRadius={82}
                  paddingAngle={3}
                  stroke="var(--color-surface)"
                  strokeWidth={2}
                  cursor="pointer"
                  onClick={(entry) => {
                    const m = (entry as unknown as { mode?: string })?.mode;
                    if (m && m !== "Unknown") {
                      router.push(`/competitions?mode=${encodeURIComponent(m)}`);
                    }
                  }}
                >
                  {byMode.map((entry, idx) => (
                    <Cell key={entry.mode} fill={MODE_COLORS[idx % MODE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{
                    backgroundColor: "var(--color-surface)",
                    borderColor: "var(--color-border)",
                    color: "var(--color-text-primary)",
                    fontSize: "12px",
                  }}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="w-full space-y-3 text-xs sm:w-1/2">
            <ul className="space-y-1.5">
              {byMode.map((entry, idx) => (
                <li key={entry.mode}>
                  <button
                    type="button"
                    disabled={entry.mode === "Unknown"}
                    onClick={() => {
                      if (entry.mode !== "Unknown") {
                        router.push(`/competitions?mode=${encodeURIComponent(entry.mode)}`);
                      }
                    }}
                    className="flex min-h-9 w-full items-center justify-between gap-2 rounded-md border border-[var(--color-border)] px-2.5 py-1.5 text-left transition-colors hover:border-[var(--color-brand-primary)] disabled:cursor-default disabled:hover:border-[var(--color-border)]"
                  >
                    <span className="inline-flex items-center gap-2 font-medium text-[var(--color-text-primary)]">
                      <span
                        className="inline-block h-2.5 w-2.5 rounded-full"
                        style={{ backgroundColor: MODE_COLORS[idx % MODE_COLORS.length] }}
                        aria-hidden="true"
                      />
                      {entry.label}
                    </span>
                    <span className="font-mono font-semibold tabular-nums">{entry.count}</span>
                  </button>
                </li>
              ))}
            </ul>
            <div className="border-t border-[var(--color-border)] pt-2">
              <p className="mb-1.5 font-mono text-[11px] font-semibold uppercase text-[var(--color-text-muted)]">
                Quy mô đội thi
              </p>
              <ul className="space-y-1">
                {byTeam.map((t) => (
                  <li key={t.profile} className="flex items-center justify-between text-[11px] text-[var(--color-text-muted)]">
                    <span>{t.label}</span>
                    <span className="font-mono font-semibold text-[var(--color-text-primary)] tabular-nums">{t.count}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      ) : (
        <div className="h-full w-full animate-pulse rounded-lg bg-[var(--color-surface-subtle)]" />
      )}
    </ChartCard>
  );
}
