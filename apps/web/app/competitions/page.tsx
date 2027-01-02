import type { Metadata } from "next";
import Link from "next/link";
import { SearchX, X } from "lucide-react";
import { CompetitionCard } from "@/components/competitions/CompetitionCard";
import { FilterSidebar } from "@/components/competitions/FilterSidebar";
import { apiFetch, type PaginatedCompetitionsDTO } from "@/lib/api-client";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Khám phá Cuộc thi",
};

const FILTER_LABELS: Record<string, string> = {
  q: "Từ khóa",
  domain: "Lĩnh vực",
  mode: "Hình thức",
  status: "Trạng thái",
  is_free: "Miễn phí",
  include_simulated: "Nguồn dữ liệu",
  sort: "Sắp xếp",
};

const VALUE_LABELS: Record<string, string> = {
  open: "Đang mở",
  upcoming: "Sắp diễn ra",
  closed: "Đã đóng",
  true: "Có",
  false: "Chỉ cuộc thi thực tế",
  prize_asc: "Giải thưởng tăng dần",
  deadline_asc: "Hạn ĐK gần nhất",
  name_asc: "Tên A → Z",
};

const PAGE_SIZE = 24;

export default async function CompetitionsPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const sp = await searchParams;
  const query = new URLSearchParams();
  const activePairs: Array<{ key: string; value: string }> = [];

  for (const key of ["q", "domain", "mode", "is_free", "status", "include_simulated", "sort"]) {
    const val = sp[key];
    if (typeof val === "string" && val.trim()) {
      const trimmed = val.trim();
      query.set(key, trimmed);
      if (!(key === "sort" && trimmed === "prize_desc") && !(key === "include_simulated" && trimmed === "true")) {
        activePairs.push({ key, value: trimmed });
      }
    }
  }
  const rawPage = Number.parseInt(typeof sp.page === "string" ? sp.page : "1", 10);
  const currentPage = Number.isFinite(rawPage) && rawPage >= 1 ? rawPage : 1;
  query.set("page", String(currentPage));
  query.set("page_size", String(PAGE_SIZE));

  const data = await apiFetch<PaginatedCompetitionsDTO>(`/api/v1/competitions?${query.toString()}`, {
    next: { revalidate: 120 },
  });
  const totalPages = Math.max(1, Math.ceil(data.total / data.page_size));
  const startIdx = data.total === 0 || data.items.length === 0 ? 0 : (data.page - 1) * data.page_size + 1;
  const endIdx = data.total === 0 || data.items.length === 0 ? 0 : Math.min(data.total, startIdx + data.items.length - 1);

  const buildWithoutParam = (removeKey: string): string => {
    const next = new URLSearchParams();
    for (const pair of activePairs) {
      if (pair.key !== removeKey) {
        next.set(pair.key, pair.value);
      }
    }
    const qs = next.toString();
    return qs ? `/competitions?${qs}` : "/competitions";
  };

  const buildPageHref = (targetPage: number): string => {
    const next = new URLSearchParams();
    for (const pair of activePairs) {
      next.set(pair.key, pair.value);
    }
    if (targetPage > 1) {
      next.set("page", String(targetPage));
    }
    const qs = next.toString();
    return qs ? `/competitions?${qs}` : "/competitions";
  };

  const pageNumbers = Array.from({ length: totalPages }, (_, idx) => idx + 1);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-1 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--color-text-primary)] sm:text-3xl">
            Khám phá Cuộc thi Học thuật
          </h1>
          <p className="mt-1 text-sm text-[var(--color-text-muted)]">
            Tổng hợp các cuộc thi IT, AI, Data &amp; Công nghệ dành cho sinh viên, đối chiếu từ trang chính thức Ban tổ chức
          </p>
        </div>
        <span className="font-mono text-xs text-[var(--color-text-muted)]">
          {data.total > 0 && data.items.length > 0
            ? `Hiển thị ${startIdx}–${endIdx} / ${data.total} cuộc thi${totalPages > 1 ? ` · Trang ${data.page}/${totalPages}` : ""}`
            : `Hiển thị 0 / ${data.total} cuộc thi`}
        </span>
      </div>

      {activePairs.length > 0 && (
        <div className="flex flex-wrap items-center gap-2" aria-label="Bộ lọc đang áp dụng">
          <span className="text-xs font-medium text-[var(--color-text-muted)]">Đang lọc:</span>
          {activePairs.map((pair) => (
            <Link
              key={pair.key}
              href={buildWithoutParam(pair.key)}
              aria-label={`Bỏ lọc ${FILTER_LABELS[pair.key] || pair.key}`}
              className="inline-flex items-center gap-1.5 rounded-full border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-1 text-xs font-medium text-[var(--color-text-primary)] hover:border-[var(--color-brand-accent)] hover:text-[var(--color-brand-accent)]"
            >
              <span>
                {FILTER_LABELS[pair.key] || pair.key}: {VALUE_LABELS[pair.value] || pair.value}
              </span>
              <X className="h-3 w-3" aria-hidden="true" />
            </Link>
          ))}
          <Link
            href="/competitions"
            className="text-xs font-medium text-[var(--color-brand-primary)] hover:underline"
          >
            Xóa tất cả
          </Link>
        </div>
      )}

      <div className="flex flex-col gap-6 lg:flex-row">
        <FilterSidebar />
        <div className="min-w-0 flex-1 space-y-6">
          {data.items.length === 0 ? (
            <div className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-10 text-center">
              <SearchX className="mx-auto h-10 w-10 text-[var(--color-text-muted)]" aria-hidden="true" />
              {data.total > 0 && currentPage > totalPages ? (
                <>
                  <h2 className="mt-3 text-base font-semibold text-[var(--color-text-primary)]">
                    Trang {currentPage} vượt quá số trang hiện có
                  </h2>
                  <p className="mt-1 text-sm text-[var(--color-text-muted)]">
                    Hiện chỉ có {totalPages} trang ({data.total} cuộc thi). Quay lại trang 1 để xem danh sách.
                  </p>
                  <Link
                    href={buildPageHref(1)}
                    className="mt-4 inline-flex min-h-10 items-center rounded-lg bg-[var(--color-brand-primary)] px-4 py-2 text-sm font-medium text-white dark:text-slate-950"
                  >
                    Quay về trang 1
                  </Link>
                </>
              ) : (
                <>
                  <h2 className="mt-3 text-base font-semibold text-[var(--color-text-primary)]">
                    Không tìm thấy cuộc thi phù hợp
                  </h2>
                  <p className="mt-1 text-sm text-[var(--color-text-muted)]">
                    Thử bỏ bớt điều kiện lọc hoặc quay lại toàn bộ danh sách gốc.
                  </p>
                  <Link
                    href="/competitions"
                    className="mt-4 inline-flex min-h-10 items-center rounded-lg bg-[var(--color-brand-primary)] px-4 py-2 text-sm font-medium text-white dark:text-slate-950"
                  >
                    Xóa toàn bộ bộ lọc
                  </Link>
                </>
              )}
            </div>
          ) : (
            <>
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {data.items.map((item) => (
                  <CompetitionCard key={item.competition_key} item={item} />
                ))}
              </div>

              {totalPages > 1 && (
                <nav
                  aria-label="Phân trang danh sách cuộc thi"
                  className="flex flex-wrap items-center justify-center gap-2 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-3"
                >
                  {data.page > 1 ? (
                    <Link
                      href={buildPageHref(data.page - 1)}
                      className="inline-flex min-h-9 items-center rounded-lg border border-[var(--color-border)] px-3 py-1.5 text-sm font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
                    >
                      Trang trước
                    </Link>
                  ) : (
                    <span
                      aria-disabled="true"
                      className="inline-flex min-h-9 items-center rounded-lg border border-[var(--color-border)] px-3 py-1.5 text-sm font-medium text-[var(--color-text-muted)] opacity-50"
                    >
                      Trang trước
                    </span>
                  )}

                  {pageNumbers.map((pageNum) =>
                    pageNum === data.page ? (
                      <span
                        key={pageNum}
                        aria-current="page"
                        className="inline-flex min-h-9 min-w-9 items-center justify-center rounded-lg bg-[var(--color-brand-primary)] px-3 py-1.5 font-mono text-sm font-semibold text-white dark:text-slate-950"
                      >
                        {pageNum}
                      </span>
                    ) : (
                      <Link
                        key={pageNum}
                        href={buildPageHref(pageNum)}
                        aria-label={`Đi tới trang ${pageNum}`}
                        className="inline-flex min-h-9 min-w-9 items-center justify-center rounded-lg border border-[var(--color-border)] px-3 py-1.5 font-mono text-sm font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
                      >
                        {pageNum}
                      </Link>
                    ),
                  )}

                  {data.page < totalPages ? (
                    <Link
                      href={buildPageHref(data.page + 1)}
                      className="inline-flex min-h-9 items-center rounded-lg border border-[var(--color-border)] px-3 py-1.5 text-sm font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
                    >
                      Trang sau
                    </Link>
                  ) : (
                    <span
                      aria-disabled="true"
                      className="inline-flex min-h-9 items-center rounded-lg border border-[var(--color-border)] px-3 py-1.5 text-sm font-medium text-[var(--color-text-muted)] opacity-50"
                    >
                      Trang sau
                    </span>
                  )}
                </nav>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
