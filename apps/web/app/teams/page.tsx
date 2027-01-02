"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Crown, ExternalLink, Printer, Users } from "lucide-react";
import { apiFetch, ApiError, type MyTeamSummaryDTO } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { formatTeamStatusText } from "@/lib/team-summary";

function getMyStatusBadge(item: MyTeamSummaryDTO): { label: string; className: string } {
  if (item.my_role === "leader") {
    return {
      label: "Đội trưởng",
      className: "bg-[var(--color-brand-primary)]/10 text-[var(--color-brand-primary)]",
    };
  }
  if (item.my_status === "approved") {
    return {
      label: "Thành viên chính thức",
      className: "bg-emerald-50 text-[var(--color-status-success)] dark:bg-emerald-950/40",
    };
  }
  return {
    label: "Đang chờ duyệt",
    className: "bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300",
  };
}

export default function MyTeamsPage() {
  const { user, accessToken, loading: authLoading } = useAuth();
  const [items, setItems] = useState<MyTeamSummaryDTO[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (authLoading) return;
    if (!accessToken) {
      setLoading(false);
      return;
    }
    let active = true;
    (async () => {
      try {
        const data = await apiFetch<MyTeamSummaryDTO[]>("/api/v1/teams/my", { token: accessToken });
        if (active) setItems(data);
      } catch (err) {
        if (active) {
          setError(err instanceof ApiError ? err.detail : "Không thể tải danh sách đội thi của bạn.");
        }
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [accessToken, authLoading]);

  if (authLoading || loading) {
    return <div className="h-48 animate-pulse rounded-xl bg-[var(--color-surface)]" />;
  }

  if (!user) {
    return (
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="space-y-4 rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 lg:col-span-7">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[var(--color-brand-primary)]/10 px-3 py-1 text-xs font-semibold text-[var(--color-brand-primary)]">
            <Users className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Quy trình Lập &amp; Quản lý Đội thi</span>
          </span>
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="rounded-xl border border-[var(--color-border)] bg-[var(--color-canvas)] p-4">
              <p className="font-mono text-xs font-bold text-[var(--color-brand-primary)]">01</p>
              <p className="mt-1.5 text-sm font-semibold text-[var(--color-text-primary)]">Chọn cuộc thi</p>
              <p className="mt-1 text-xs leading-relaxed text-[var(--color-text-muted)]">
                Mở trang chi tiết cuộc thi để xem quy mô đội hợp lệ và các nhóm đang tuyển.
              </p>
            </div>
            <div className="rounded-xl border border-[var(--color-border)] bg-[var(--color-canvas)] p-4">
              <p className="font-mono text-xs font-bold text-[var(--color-brand-accent)]">02</p>
              <p className="mt-1.5 text-sm font-semibold text-[var(--color-text-primary)]">Ghép kỹ năng</p>
              <p className="mt-1 text-xs leading-relaxed text-[var(--color-text-muted)]">
                Xem tỷ lệ phù hợp kỹ năng, gửi đơn kèm Mini-CV và duyệt thành viên nhanh chóng.
              </p>
            </div>
            <div className="rounded-xl border border-[var(--color-border)] bg-[var(--color-canvas)] p-4">
              <p className="font-mono text-xs font-bold text-[var(--color-status-success)]">03</p>
              <p className="mt-1.5 text-sm font-semibold text-[var(--color-text-primary)]">Xuất PDF đội</p>
              <p className="mt-1 text-xs leading-relaxed text-[var(--color-text-muted)]">
                In hoặc lưu PDF chuẩn A4 gồm thông tin cuộc thi, thành viên và đường dẫn nguồn.
              </p>
            </div>
          </div>
          <p className="text-xs text-[var(--color-text-muted)]">
            Gợi ý: Bạn vẫn có thể xem danh sách các đội đang tuyển công khai trực tiếp tại mục &ldquo;Tìm &amp; Lập đội thi&rdquo; trong từng trang chi tiết cuộc thi mà không cần đăng nhập.
          </p>
        </div>

        <div className="flex flex-col justify-center rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 text-center lg:col-span-5">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-[var(--color-surface-subtle)] text-[var(--color-brand-primary)]">
            <Users className="h-6 w-6" aria-hidden="true" />
          </div>
          <h1 className="mt-4 text-xl font-bold text-[var(--color-text-primary)]">
            Quản lý &amp; In Thông tin Đội thi
          </h1>
          <p className="mt-2 text-sm leading-relaxed text-[var(--color-text-muted)]">
            Đăng nhập tài khoản để xem các đội bạn đã tạo hoặc tham gia, và xuất bản tóm tắt thông tin đội thi.
          </p>
          <div className="mt-5 flex flex-wrap justify-center gap-2.5">
            <Link
              href="/login?next=%2Fteams"
              className="inline-flex min-h-11 items-center rounded-lg bg-[var(--color-brand-primary)] px-5 py-2 text-sm font-semibold text-white transition-opacity hover:opacity-90 dark:text-slate-950"
            >
              Đăng nhập ngay
            </Link>
            <Link
              href="/competitions"
              className="inline-flex min-h-11 items-center rounded-lg border border-[var(--color-border)] px-4 py-2 text-sm font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
            >
              Khám phá cuộc thi
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--color-text-primary)] sm:text-3xl">
            Đội thi của tôi ({items.length})
          </h1>
          <p className="mt-1 text-sm text-[var(--color-text-muted)]">
            Xem trang tổng hợp thông tin cuộc thi, danh sách thành viên và in PDF hồ sơ đội thi
          </p>
        </div>
        <Link
          href="/competitions"
          className="inline-flex min-h-9 items-center rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3.5 py-1.5 text-xs font-semibold text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
        >
          Tìm cuộc thi để lập đội
        </Link>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700 dark:border-rose-900/50 dark:bg-rose-950/30 dark:text-rose-300">
          {error}
        </div>
      )}

      {items.length === 0 ? (
        <div className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-8 text-center">
          <p className="text-sm text-[var(--color-text-muted)]">
            Bạn chưa tham gia hoặc tạo đội thi nào.
          </p>
          <Link
            href="/competitions"
            className="mt-3 inline-flex min-h-10 items-center rounded-lg bg-[var(--color-brand-primary)] px-4 py-2 text-sm font-medium text-white dark:text-slate-950"
          >
            Khám phá cuộc thi ngay
          </Link>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {items.map((item) => {
            const roleBadge = getMyStatusBadge(item);
            return (
              <article
                key={item.team_id}
                className="flex flex-col justify-between rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
              >
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-semibold ${roleBadge.className}`}>
                      {item.my_role === "leader" && <Crown className="h-3 w-3" aria-hidden="true" />}
                      <span>{roleBadge.label}</span>
                    </span>
                    <span className="rounded-md bg-[var(--color-surface-subtle)] px-2 py-0.5 text-xs text-[var(--color-text-muted)]">
                      {formatTeamStatusText(item.team_status)}
                    </span>
                    {item.my_role === "leader" && item.pending_count > 0 && (
                      <span className="rounded-md bg-amber-50 px-2 py-0.5 text-xs font-semibold text-amber-700 dark:bg-amber-950/40 dark:text-amber-300">
                        {item.pending_count} đơn chờ duyệt
                      </span>
                    )}
                  </div>

                  <h2 className="text-lg font-bold text-[var(--color-text-primary)]">
                    <Link href={`/teams/${item.team_id}`} className="hover:text-[var(--color-brand-primary)] hover:underline">
                      {item.team_name}
                    </Link>
                  </h2>

                  <p className="text-xs text-[var(--color-text-muted)]">
                    Cuộc thi:{" "}
                    <Link
                      href={`/competitions/${item.competition_key}`}
                      className="font-medium text-[var(--color-text-primary)] hover:underline"
                    >
                      {item.competition_name}
                    </Link>
                  </p>
                </div>

                <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--color-border)] pt-3">
                  <span className="font-mono text-xs text-[var(--color-text-muted)]">
                    {item.approved_count}/{item.max_members} thành viên
                  </span>
                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      href={`/competitions/${item.competition_key}#competition-teams`}
                      className="inline-flex min-h-8 items-center gap-1 rounded-lg border border-[var(--color-border)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
                    >
                      <span>Chi tiết cuộc thi</span>
                      <ExternalLink className="h-3 w-3" aria-hidden="true" />
                    </Link>
                    <Link
                      href={`/teams/${item.team_id}`}
                      className="inline-flex min-h-8 items-center gap-1.5 rounded-lg bg-[var(--color-brand-primary)] px-3 py-1 text-xs font-semibold text-white dark:text-slate-950"
                    >
                      <Printer className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Xem trang đội &amp; In</span>
                    </Link>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
