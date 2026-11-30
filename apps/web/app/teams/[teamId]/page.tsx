"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { AlertTriangle, Users } from "lucide-react";
import { TeamSummarySheet } from "@/components/teams/TeamSummarySheet";
import { apiFetch, ApiError, type TeamSummaryResponse } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";

export default function TeamSummaryPage() {
  const params = useParams<{ teamId: string }>();
  const teamId = params?.teamId;
  const { accessToken, loading: authLoading } = useAuth();

  const [data, setData] = useState<TeamSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFoundErr, setNotFoundErr] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (authLoading || !teamId) return;
    let active = true;
    setLoading(true);
    setNotFoundErr(false);
    setErrorMsg(null);

    (async () => {
      try {
        const res = await apiFetch<TeamSummaryResponse>(`/api/v1/teams/${teamId}/summary`, {
          token: accessToken,
        });
        if (active) setData(res);
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && (err.status === 404 || err.status === 422)) {
          setNotFoundErr(true);
        } else {
          setErrorMsg(err instanceof ApiError ? err.detail : "Không thể tải thông tin tổng hợp đội thi.");
        }
      } finally {
        if (active) setLoading(false);
      }
    })();

    return () => {
      active = false;
    };
  }, [teamId, accessToken, authLoading]);

  if (authLoading || loading) {
    return (
      <div className="space-y-4">
        <div className="h-9 w-48 animate-pulse rounded-lg bg-[var(--color-surface)]" />
        <div className="h-44 animate-pulse rounded-2xl bg-[var(--color-surface)]" />
        <div className="h-56 animate-pulse rounded-2xl bg-[var(--color-surface)]" />
      </div>
    );
  }

  if (notFoundErr) {
    return (
      <div className="mx-auto my-10 max-w-lg rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-8 text-center">
        <Users className="mx-auto h-10 w-10 text-[var(--color-text-muted)]" aria-hidden="true" />
        <h1 className="mt-3 text-xl font-bold text-[var(--color-text-primary)]">
          Không tìm thấy đội thi
        </h1>
        <p className="mt-2 text-sm text-[var(--color-text-muted)]">
          Đội thi này không tồn tại hoặc đã được đội trưởng giải tán.
        </p>
        <div className="mt-5 flex flex-wrap justify-center gap-3">
          <Link
            href="/teams"
            className="inline-flex min-h-10 items-center rounded-lg border border-[var(--color-border)] px-4 py-2 text-sm font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
          >
            Đội thi của tôi
          </Link>
          <Link
            href="/competitions"
            className="inline-flex min-h-10 items-center rounded-lg bg-[var(--color-brand-primary)] px-4 py-2 text-sm font-semibold text-white dark:text-slate-950"
          >
            Khám phá cuộc thi
          </Link>
        </div>
      </div>
    );
  }

  if (errorMsg || !data) {
    return (
      <div className="mx-auto my-10 max-w-lg rounded-2xl border border-rose-200 bg-rose-50/70 p-6 text-center dark:border-rose-900/50 dark:bg-rose-950/20">
        <AlertTriangle className="mx-auto h-8 w-8 text-rose-600 dark:text-rose-300" aria-hidden="true" />
        <p className="mt-2 text-sm font-medium text-rose-700 dark:text-rose-300">
          {errorMsg || "Đã xảy ra lỗi khi tải thông tin đội thi."}
        </p>
        <Link
          href="/teams"
          className="mt-4 inline-flex min-h-9 items-center rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-1.5 text-xs font-medium text-[var(--color-text-primary)]"
        >
          Quay lại danh sách đội
        </Link>
      </div>
    );
  }

  return <TeamSummarySheet data={data} />;
}
