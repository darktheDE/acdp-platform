import Link from "next/link";
import { Compass, Home, SearchX } from "lucide-react";

export default function NotFound() {
  return (
    <div className="mx-auto my-12 max-w-lg rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-8 text-center shadow-xs sm:p-10">
      <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-[var(--color-surface-subtle)] text-[var(--color-brand-accent)]">
        <SearchX className="h-7 w-7" aria-hidden="true" />
      </div>
      <p className="mt-4 font-mono text-xs font-semibold uppercase tracking-widest text-[var(--color-brand-accent)]">
        Lỗi 404
      </p>
      <h1 className="mt-2 text-2xl font-bold tracking-tight text-[var(--color-text-primary)]">
        Không tìm thấy trang bạn yêu cầu
      </h1>
      <p className="mt-2 text-sm leading-relaxed text-[var(--color-text-muted)]">
        Đường dẫn có thể đã thay đổi, bị gỡ hoặc nhập sai địa chỉ. Hãy quay về trang chủ hoặc khám phá danh sách cuộc thi hiện có.
      </p>
      <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
        <Link
          href="/"
          className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-[var(--color-brand-primary)] px-4 py-2 text-sm font-semibold text-white transition-opacity hover:opacity-90 dark:text-slate-950"
        >
          <Home className="h-4 w-4" aria-hidden="true" />
          <span>Về trang chủ</span>
        </Link>
        <Link
          href="/competitions"
          className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-2 text-sm font-semibold text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
        >
          <Compass className="h-4 w-4" aria-hidden="true" />
          <span>Khám phá cuộc thi</span>
        </Link>
      </div>
    </div>
  );
}
