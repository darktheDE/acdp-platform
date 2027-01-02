"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  BarChart3,
  Bookmark,
  Bot,
  Compass,
  Search,
  Trophy,
  UserCircle,
  Users,
  X,
} from "lucide-react";
import {
  apiFetch,
  type CompetitionSummaryDTO,
  type PaginatedCompetitionsDTO,
} from "@/lib/api-client";
import { formatCompetitionPrizeLabel, formatStatusLabel } from "@/lib/formatters";

const QUICK_LINKS = [
  { href: "/competitions?status=open", label: "Cuộc thi đang mở đăng ký", icon: Compass },
  { href: "/dashboard", label: "Thống kê & Xu hướng", icon: BarChart3 },
  { href: "/copilot", label: "Trợ lý Hỏi đáp Thể lệ", icon: Bot },
  { href: "/teams", label: "Đội thi của tôi", icon: Users },
  { href: "/bookmarks", label: "Cuộc thi đã lưu", icon: Bookmark },
  { href: "/profile", label: "Hồ sơ Mini-CV", icon: UserCircle },
];

export function CommandSearch() {
  const router = useRouter();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<CompetitionSummaryDTO[]>([]);
  const [searching, setSearching] = useState(false);

  const openModal = () => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (!dlg.open) {
      dlg.showModal();
    }
    requestAnimationFrame(() => inputRef.current?.focus());
  };

  const closeModal = () => {
    const dlg = dialogRef.current;
    if (dlg?.open) dlg.close();
  };

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        const dlg = dialogRef.current;
        if (dlg?.open) {
          dlg.close();
        } else {
          openModal();
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      setResults([]);
      setSearching(false);
      return;
    }
    let active = true;
    const timer = setTimeout(async () => {
      setSearching(true);
      try {
        const res = await apiFetch<PaginatedCompetitionsDTO>(
          `/api/v1/competitions?q=${encodeURIComponent(trimmed)}&page_size=6`,
        );
        if (active) setResults(res.items);
      } catch {
        if (active) setResults([]);
      } finally {
        if (active) setSearching(false);
      }
    }, 250);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [query]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = query.trim();
    closeModal();
    router.push(trimmed ? `/competitions?q=${encodeURIComponent(trimmed)}` : "/competitions");
  };

  return (
    <>
      <button
        type="button"
        onClick={openModal}
        aria-label="Tìm kiếm nhanh cuộc thi (Ctrl+K)"
        className="inline-flex min-h-9 shrink-0 cursor-pointer items-center gap-2 rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] px-2.5 text-xs text-[var(--color-text-muted)] transition-colors hover:border-[var(--color-brand-primary)]/40 hover:text-[var(--color-text-primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--color-brand-primary)] lg:min-w-44 lg:justify-between lg:px-3"
      >
        <span className="inline-flex items-center gap-1.5">
          <Search className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span className="hidden lg:inline">Tìm nhanh...</span>
        </span>
        <kbd className="hidden rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-1.5 py-0.5 font-mono text-[10px] font-medium text-[var(--color-text-muted)] lg:inline">
          Ctrl K
        </kbd>
      </button>

      <dialog
        ref={dialogRef}
        aria-label="Tìm kiếm nhanh ACDP"
        onClick={(e) => {
          if (e.target === dialogRef.current) closeModal();
        }}
        className="mx-auto mt-20 w-[92vw] max-w-xl rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-0 text-[var(--color-text-primary)] shadow-2xl backdrop:bg-slate-950/50 backdrop:backdrop-blur-xs"
      >
        <form onSubmit={handleSubmit} className="flex items-center gap-2 border-b border-[var(--color-border)] px-4 py-3">
          <Search className="h-4 w-4 shrink-0 text-[var(--color-text-muted)]" aria-hidden="true" />
          <label htmlFor="cmd-search-input" className="visually-hidden">
            Tìm cuộc thi theo tên hoặc lĩnh vực
          </label>
          <input
            ref={inputRef}
            id="cmd-search-input"
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Gõ tên cuộc thi (VD: Hackathon, AI, Zalo, Security)..."
            className="min-h-9 flex-1 bg-transparent text-sm text-[var(--color-text-primary)] outline-none placeholder:text-[var(--color-text-muted)]"
          />
          <button
            type="button"
            onClick={closeModal}
            aria-label="Đóng tìm kiếm nhanh"
            className="inline-flex min-h-8 min-w-8 cursor-pointer items-center justify-center rounded-md border border-[var(--color-border)] text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)]"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </form>

        <div className="max-h-[60vh] overflow-y-auto p-3">
          {query.trim().length >= 2 && (
            <div className="mb-3">
              <p className="px-2 pb-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
                Kết quả cuộc thi
              </p>
              {searching ? (
                <p className="px-2 py-3 text-xs text-[var(--color-text-muted)]">Đang tìm kiếm...</p>
              ) : results.length === 0 ? (
                <p className="px-2 py-3 text-xs text-[var(--color-text-muted)]">
                  Không tìm thấy cuộc thi khớp với &ldquo;{query.trim()}&rdquo;.
                </p>
              ) : (
                <ul className="space-y-1">
                  {results.map((item) => {
                    const statusInfo = formatStatusLabel(item.registration_status);
                    return (
                      <li key={item.competition_key}>
                        <Link
                          href={`/competitions/${item.competition_key}`}
                          onClick={closeModal}
                          className="flex items-center justify-between gap-3 rounded-xl px-3 py-2.5 text-sm transition-colors hover:bg-[var(--color-surface-subtle)]"
                        >
                          <div className="min-w-0 flex-1">
                            <p className="truncate font-medium text-[var(--color-text-primary)]">{item.name}</p>
                            <p className="mt-0.5 flex items-center gap-2 text-[11px] text-[var(--color-text-muted)]">
                              <span>{statusInfo.label}</span>
                              <span>·</span>
                              <span className="inline-flex items-center gap-1 font-mono text-[var(--color-brand-accent)]">
                                <Trophy className="h-3 w-3" aria-hidden="true" />
                                {formatCompetitionPrizeLabel(item.total_prize_vnd, item.has_scholarship)}
                              </span>
                            </p>
                          </div>
                          <ArrowRight className="h-4 w-4 shrink-0 text-[var(--color-text-muted)]" aria-hidden="true" />
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              )}
              <div className="mt-2 border-t border-[var(--color-border)] pt-2">
                <button
                  type="button"
                  onClick={() => {
                    const trimmed = query.trim();
                    closeModal();
                    router.push(`/competitions?q=${encodeURIComponent(trimmed)}`);
                  }}
                  className="flex w-full cursor-pointer items-center justify-between rounded-lg px-3 py-2 text-xs font-semibold text-[var(--color-brand-primary)] hover:bg-[var(--color-surface-subtle)]"
                >
                  <span>Xem tất cả kết quả cho &ldquo;{query.trim()}&rdquo;</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            </div>
          )}

          <div>
            <p className="px-2 pb-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
              Điều hướng nhanh
            </p>
            <ul className="grid gap-1 sm:grid-cols-2">
              {QUICK_LINKS.map((item) => {
                const Icon = item.icon;
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      onClick={closeModal}
                      className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium text-[var(--color-text-primary)] transition-colors hover:bg-[var(--color-surface-subtle)]"
                    >
                      <Icon className="h-4 w-4 shrink-0 text-[var(--color-brand-primary)]" aria-hidden="true" />
                      <span className="truncate">{item.label}</span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        </div>
      </dialog>
    </>
  );
}
