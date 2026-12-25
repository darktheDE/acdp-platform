"use client";

import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartCard } from "@/components/charts/ChartCard";
import type { SeasonalityMetricDTO } from "@/lib/api-client";
import { formatVndCompact } from "@/lib/formatters";

export function SeasonalityChart({ data }: { data: SeasonalityMetricDTO[] }) {
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  const chartData = data
    .filter((s) => s.year !== null && s.month !== null)
    .map((s) => ({
      ...s,
      label: `${String(s.month).padStart(2, "0")}/${String(s.year).slice(-2)}`,
    }));

  return (
    <ChartCard
      title="Mùa cao điểm Cuộc thi theo Tháng"
      subtitle="Số lượng cuộc thi theo tháng giúp lập kế hoạch chuẩn bị đội sớm"
      ariaLabel="Biểu đồ số lượng cuộc thi theo tháng"
      tableContent={
        <table className="w-full text-left text-xs">
          <caption className="visually-hidden">Số liệu cuộc thi theo tháng</caption>
          <thead className="bg-[var(--color-surface-subtle)] text-[var(--color-text-primary)]">
            <tr>
              <th scope="col" className="px-3 py-2">Tháng / Năm</th>
              <th scope="col" className="px-3 py-2 text-right">Số cuộc thi</th>
              <th scope="col" className="px-3 py-2 text-right">Tổng giải</th>
            </tr>
          </thead>
          <tbody>
            {data.map((s, idx) => (
              <tr key={`${s.year}-${s.month}-${idx}`} className="border-t border-[var(--color-border)]">
                <td className="px-3 py-2 font-mono">{s.year && s.month ? `${String(s.month).padStart(2, "0")}/${s.year}` : "Chưa rõ"}</td>
                <td className="px-3 py-2 text-right font-mono tabular-nums">{s.competition_count}</td>
                <td className="px-3 py-2 text-right font-mono tabular-nums">{formatVndCompact(s.total_prize_vnd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      }
    >
      {mounted ? (
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={chartData} margin={{ top: 10, right: 16, left: 0, bottom: 16 }}>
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
                const payload = item?.payload as SeasonalityMetricDTO | undefined;
                const prizeText = payload && payload.total_prize_vnd > 0 ? ` (${formatVndCompact(payload.total_prize_vnd)})` : "";
                return [`${String(value)} cuộc thi${prizeText}`, "Số lượng"];
              }}
            />
            <Bar dataKey="competition_count" name="Số cuộc thi" fill="var(--color-chart-1)" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      ) : (
        <div className="h-full w-full animate-pulse rounded-lg bg-[var(--color-surface-subtle)]" />
      )}
    </ChartCard>
  );
}
