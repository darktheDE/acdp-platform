"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Filter, RotateCcw, Search, X } from "lucide-react";

const DOMAIN_OPTIONS = [
  { slug: "", label: "Tất cả lĩnh vực" },
  { slug: "ai-data-science", label: "AI & Data Science" },
  { slug: "software-web-mobile", label: "Software, Web & Mobile" },
  { slug: "web3-blockchain-fintech", label: "Web3, Blockchain & FinTech" },
  { slug: "security-iot-embedded", label: "Security, IoT & Embedded" },
  { slug: "startup-design-interdisciplinary", label: "Startup, Design & Interdisciplinary" },
];

const MODE_OPTIONS = [
  { value: "", label: "Tất cả hình thức" },
  { value: "Online", label: "Trực tuyến (Online)" },
  { value: "Offline", label: "Trực tiếp (Offline)" },
  { value: "Hybrid", label: "Kết hợp (Hybrid)" },
];

const STATUS_OPTIONS = [
  { value: "", label: "Tất cả trạng thái" },
  { value: "open", label: "Đang mở đăng ký" },
  { value: "upcoming", label: "Sắp diễn ra" },
  { value: "closed", label: "Đã đóng" },
];

const SORT_OPTIONS = [
  { value: "prize_desc", label: "Giải thưởng cao nhất" },
  { value: "deadline_asc", label: "Hạn đăng ký gần nhất" },
  { value: "name_asc", label: "Tên cuộc thi (A → Z)" },
  { value: "prize_asc", label: "Giải thưởng thấp đến cao" },
];

interface FilterState {
  q: string;
  domain: string;
  mode: string;
  status: string;
  sort: string;
  isFree: boolean;
  hideSimulated: boolean;
}

function FilterForm({ onDone, autoApply = true }: { onDone?: () => void; autoApply?: boolean }) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [q, setQ] = useState(searchParams.get("q") || "");
  const [domain, setDomain] = useState(searchParams.get("domain") || "");
  const [mode, setMode] = useState(searchParams.get("mode") || "");
  const [status, setStatus] = useState(searchParams.get("status") || "");
  const [sort, setSort] = useState(searchParams.get("sort") || "prize_desc");
  const [isFree, setIsFree] = useState(searchParams.get("is_free") === "true");
  const [hideSimulated, setHideSimulated] = useState(searchParams.get("include_simulated") === "false");

  useEffect(() => {
    setQ(searchParams.get("q") || "");
    setDomain(searchParams.get("domain") || "");
    setMode(searchParams.get("mode") || "");
    setStatus(searchParams.get("status") || "");
    setSort(searchParams.get("sort") || "prize_desc");
    setIsFree(searchParams.get("is_free") === "true");
    setHideSimulated(searchParams.get("include_simulated") === "false");
  }, [searchParams]);

  const pushFilters = (next: FilterState, closeAfter = false) => {
    const params = new URLSearchParams();
    if (next.q.trim()) params.set("q", next.q.trim());
    if (next.domain) params.set("domain", next.domain);
    if (next.mode) params.set("mode", next.mode);
    if (next.status) params.set("status", next.status);
    if (next.sort && next.sort !== "prize_desc") params.set("sort", next.sort);
    if (next.isFree) params.set("is_free", "true");
    if (next.hideSimulated) params.set("include_simulated", "false");
    const qs = params.toString();
    router.push(qs ? `/competitions?${qs}` : "/competitions");
    if (closeAfter) onDone?.();
  };

  const applyFilters = (e: React.FormEvent) => {
    e.preventDefault();
    pushFilters({ q, domain, mode, status, sort, isFree, hideSimulated }, true);
  };

  const resetFilters = () => {
    setQ("");
    setDomain("");
    setMode("");
    setStatus("");
    setSort("prize_desc");
    setIsFree(false);
    setHideSimulated(false);
    router.push("/competitions");
    onDone?.();
  };

  return (
    <search>
      <form onSubmit={applyFilters} className="space-y-4">
        <div>
          <label htmlFor="filter-q" className="block text-xs font-semibold text-[var(--color-text-primary)]">
            Tìm kiếm cuộc thi
          </label>
          <div className="relative mt-1.5">
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[var(--color-text-muted)]" aria-hidden="true" />
            <input
              id="filter-q"
              name="q"
              type="search"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Tên cuộc thi, từ khóa..."
              className="min-h-10 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] pl-9 pr-3 text-sm text-[var(--color-text-primary)]"
            />
          </div>
        </div>

        <div>
          <label htmlFor="filter-status" className="block text-xs font-semibold text-[var(--color-text-primary)]">
            Trạng thái đăng ký
          </label>
          <select
            id="filter-status"
            name="status"
            value={status}
            onChange={(e) => {
              const val = e.target.value;
              setStatus(val);
              if (autoApply) pushFilters({ q, domain, mode, status: val, sort, isFree, hideSimulated });
            }}
            className="mt-1.5 min-h-10 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] px-3 text-sm text-[var(--color-text-primary)]"
          >
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt.value || "all"} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="filter-domain" className="block text-xs font-semibold text-[var(--color-text-primary)]">
            Nhóm lĩnh vực
          </label>
          <select
            id="filter-domain"
            name="domain"
            value={domain}
            onChange={(e) => {
              const val = e.target.value;
              setDomain(val);
              if (autoApply) pushFilters({ q, domain: val, mode, status, sort, isFree, hideSimulated });
            }}
            className="mt-1.5 min-h-10 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] px-3 text-sm text-[var(--color-text-primary)]"
          >
            {DOMAIN_OPTIONS.map((opt) => (
              <option key={opt.slug || "all"} value={opt.slug}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="filter-mode" className="block text-xs font-semibold text-[var(--color-text-primary)]">
            Hình thức tổ chức
          </label>
          <select
            id="filter-mode"
            name="mode"
            value={mode}
            onChange={(e) => {
              const val = e.target.value;
              setMode(val);
              if (autoApply) pushFilters({ q, domain, mode: val, status, sort, isFree, hideSimulated });
            }}
            className="mt-1.5 min-h-10 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] px-3 text-sm text-[var(--color-text-primary)]"
          >
            {MODE_OPTIONS.map((opt) => (
              <option key={opt.value || "all"} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="filter-sort" className="block text-xs font-semibold text-[var(--color-text-primary)]">
            Sắp xếp theo
          </label>
          <select
            id="filter-sort"
            name="sort"
            value={sort}
            onChange={(e) => {
              const val = e.target.value;
              setSort(val);
              if (autoApply) pushFilters({ q, domain, mode, status, sort: val, isFree, hideSimulated });
            }}
            className="mt-1.5 min-h-10 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] px-3 text-sm text-[var(--color-text-primary)]"
          >
            {SORT_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-2.5 pt-1">
          <div className="flex items-center gap-2">
            <input
              id="filter-free"
              name="is_free"
              type="checkbox"
              checked={isFree}
              onChange={(e) => {
                const checked = e.target.checked;
                setIsFree(checked);
                if (autoApply) pushFilters({ q, domain, mode, status, sort, isFree: checked, hideSimulated });
              }}
              className="h-4 w-4 accent-[var(--color-brand-primary)]"
            />
            <label htmlFor="filter-free" className="text-sm text-[var(--color-text-primary)]">
              Chỉ hiện cuộc thi miễn phí
            </label>
          </div>
          <div className="flex items-center gap-2">
            <input
              id="filter-hide-simulated"
              name="include_simulated"
              type="checkbox"
              checked={hideSimulated}
              onChange={(e) => {
                const checked = e.target.checked;
                setHideSimulated(checked);
                if (autoApply) pushFilters({ q, domain, mode, status, sort, isFree, hideSimulated: checked });
              }}
              className="h-4 w-4 accent-[var(--color-brand-primary)]"
            />
            <label htmlFor="filter-hide-simulated" className="text-sm text-[var(--color-text-primary)]">
              Ẩn bản mô phỏng 2027
            </label>
          </div>
        </div>

        <div className="flex gap-2 pt-2">
          <button
            type="submit"
            className="min-h-10 flex-1 cursor-pointer rounded-lg bg-[var(--color-brand-primary)] px-3 py-2 text-sm font-semibold text-white dark:text-slate-950"
          >
            Áp dụng
          </button>
          <button
            type="button"
            onClick={resetFilters}
            aria-label="Xóa toàn bộ bộ lọc"
            className="inline-flex min-h-10 cursor-pointer items-center justify-center rounded-lg border border-[var(--color-border)] px-3 text-sm text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
          >
            <RotateCcw className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      </form>
    </search>
  );
}

export function FilterSidebar() {
  const searchParams = useSearchParams();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);

  const activeFilterCount =
    ["q", "domain", "mode", "status", "is_free"].filter((k) => {
      const v = searchParams.get(k);
      return v && v.trim() !== "";
    }).length +
    (searchParams.get("sort") && searchParams.get("sort") !== "prize_desc" ? 1 : 0) +
    (searchParams.get("include_simulated") === "false" ? 1 : 0);

  const openModal = () => {
    dialogRef.current?.showModal();
    setOpen(true);
  };

  const closeModal = () => {
    dialogRef.current?.close();
    setOpen(false);
  };

  return (
    <>
      <div className="lg:hidden">
        <button
          type="button"
          onClick={openModal}
          aria-expanded={open}
          aria-controls="mobile-filter-drawer"
          className="inline-flex min-h-10 cursor-pointer items-center gap-2 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-2 text-sm font-medium text-[var(--color-text-primary)]"
        >
          <Filter className="h-4 w-4" aria-hidden="true" />
          <span>Bộ lọc &amp; Sắp xếp</span>
          {activeFilterCount > 0 && (
            <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-[var(--color-brand-primary)] px-1.5 font-mono text-[11px] font-bold text-white dark:text-slate-950">
              {activeFilterCount}
            </span>
          )}
        </button>
      </div>

      <aside
        aria-label="Bộ lọc cuộc thi"
        className="hidden w-72 shrink-0 self-start rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-5 lg:block"
      >
        <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
          Bộ lọc cuộc thi
        </h2>
        <FilterForm autoApply />
      </aside>

      <dialog
        ref={dialogRef}
        id="mobile-filter-drawer"
        aria-label="Bộ lọc cuộc thi di động"
        onCancel={() => setOpen(false)}
        onClick={(e) => {
          if (e.target === dialogRef.current) closeModal();
        }}
        className="m-0 h-dvh max-h-none w-80 max-w-[85vw] border-r border-[var(--color-border)] bg-[var(--color-surface)] p-5 text-[var(--color-text-primary)] backdrop:bg-black/50 overscroll-contain"
      >
        <div className="mb-4 flex items-center justify-between border-b border-[var(--color-border)] pb-3">
          <p className="text-base font-semibold">Bộ lọc cuộc thi</p>
          <button
            type="button"
            onClick={closeModal}
            aria-label="Đóng bộ lọc"
            className="inline-flex min-h-9 min-w-9 cursor-pointer items-center justify-center rounded-lg border border-[var(--color-border)]"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
        <FilterForm autoApply={false} onDone={closeModal} />
      </dialog>
    </>
  );
}
