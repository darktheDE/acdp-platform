"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import {
  Bookmark,
  Bot,
  ChevronDown,
  Compass,
  LayoutDashboard,
  LogIn,
  LogOut,
  Menu,
  ShieldCheck,
  UserCircle,
  Users,
  X,
} from "lucide-react";
import { LogoFull } from "@/components/brand/AcdpLogo";
import { CommandSearch } from "@/components/layout/CommandSearch";
import { ThemeToggle } from "@/components/layout/ThemeToggle";
import { useAuth } from "@/lib/auth-context";

const BASE_NAV_ITEMS = [
  { href: "/competitions", label: "Khám phá", icon: Compass },
  { href: "/dashboard", label: "Thống kê", icon: LayoutDashboard },
  { href: "/copilot", label: "Trợ lý Thể lệ", icon: Bot },
  { href: "/teams", label: "Đội thi", icon: Users },
];

export function TopNav() {
  const pathname = usePathname();
  const { user, logout, bookmarkedKeys } = useAuth();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const userMenuRef = useRef<HTMLDivElement>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);

  const navItems =
    user?.role === "admin"
      ? [...BASE_NAV_ITEMS, { href: "/admin", label: "Quản trị", icon: ShieldCheck }]
      : BASE_NAV_ITEMS;

  const mobileNavItems = user
    ? [
        ...navItems,
        { href: "/bookmarks", label: "Đã lưu", icon: Bookmark },
        { href: "/profile", label: "Hồ sơ Mini-CV", icon: UserCircle },
      ]
    : [...navItems, { href: "/bookmarks", label: "Đã lưu", icon: Bookmark }];

  useEffect(() => {
    setMenuOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!menuOpen) return;
    const onMouseDown = (e: MouseEvent) => {
      if (userMenuRef.current && !userMenuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMenuOpen(false);
    };
    document.addEventListener("mousedown", onMouseDown);
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onMouseDown);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [menuOpen]);

  const openDrawer = () => {
    dialogRef.current?.showModal();
    setDrawerOpen(true);
  };

  const closeDrawer = () => {
    dialogRef.current?.close();
    setDrawerOpen(false);
  };

  const savedCount = bookmarkedKeys.size;
  const loginHref =
    pathname && pathname.startsWith("/") && pathname !== "/login"
      ? `/login?next=${encodeURIComponent(pathname)}`
      : "/login";

  return (
    <header className="sticky top-0 z-30 h-16 border-b border-[var(--color-border)] bg-[var(--color-surface)]/85 backdrop-blur-md print:hidden">
      <div className="mx-auto flex h-full max-w-7xl items-center justify-between gap-2 px-4 sm:gap-4 sm:px-6 lg:px-8">
        <div className="flex min-w-0 items-center gap-2.5">
          <button
            type="button"
            onClick={openDrawer}
            aria-label="Mở menu điều hướng"
            aria-expanded={drawerOpen}
            aria-controls="mobile-nav-drawer"
            className="inline-flex min-h-9 min-w-9 shrink-0 cursor-pointer items-center justify-center rounded-lg border border-[var(--color-border)] text-[var(--color-text-primary)] md:hidden focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--color-brand-primary)]"
          >
            <Menu className="h-5 w-5" aria-hidden="true" />
          </button>
          <Link
            href="/"
            className="shrink-0 rounded-md focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[var(--color-brand-primary)]"
          >
            <LogoFull />
          </Link>
        </div>

        <nav aria-label="Chính" className="hidden items-center gap-1 md:flex">
          {navItems.map((item) => {
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={`relative inline-flex min-h-9 items-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-1.5 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--color-brand-primary)] ${
                  active
                    ? "bg-[var(--color-brand-primary)]/10 font-semibold text-[var(--color-brand-primary)]"
                    : "text-[var(--color-text-muted)] hover:bg-[var(--color-surface-subtle)] hover:text-[var(--color-text-primary)]"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
          <CommandSearch />

          <Link
            href="/bookmarks"
            aria-label={savedCount > 0 ? `Cuộc thi đã lưu (${savedCount})` : "Cuộc thi đã lưu"}
            title="Cuộc thi đã lưu"
            className={`relative hidden min-h-9 min-w-9 items-center justify-center rounded-lg border transition-colors sm:inline-flex focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--color-brand-primary)] ${
              pathname === "/bookmarks"
                ? "border-[var(--color-brand-primary)] bg-[var(--color-brand-primary)]/10 text-[var(--color-brand-primary)]"
                : "border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
            }`}
          >
            <Bookmark className="h-4 w-4" aria-hidden="true" />
            {savedCount > 0 && (
              <span className="absolute -right-1 -top-1 inline-flex h-4 min-w-4 items-center justify-center rounded-full bg-[var(--color-brand-accent)] px-1 font-mono text-[10px] font-bold leading-none text-white">
                {savedCount > 99 ? "99+" : savedCount}
              </span>
            )}
          </Link>

          <ThemeToggle />

          {user ? (
            <div ref={userMenuRef} className="relative">
              <button
                type="button"
                onClick={() => setMenuOpen((prev) => !prev)}
                aria-expanded={menuOpen}
                aria-haspopup="menu"
                aria-label="Mở menu tài khoản"
                className="inline-flex min-h-9 cursor-pointer items-center gap-1.5 whitespace-nowrap rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 py-1 text-xs font-semibold text-[var(--color-text-primary)] transition-colors hover:bg-[var(--color-surface-subtle)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--color-brand-primary)]"
              >
                <UserCircle className="h-4 w-4 shrink-0 text-[var(--color-brand-primary)]" aria-hidden="true" />
                <span className="hidden max-w-28 truncate sm:inline">{user.full_name}</span>
                <ChevronDown className="h-3.5 w-3.5 shrink-0 text-[var(--color-text-muted)]" aria-hidden="true" />
              </button>

              {menuOpen && (
                <div
                  role="menu"
                  className="absolute right-0 mt-2 w-60 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-1.5 shadow-lg"
                >
                  <div className="border-b border-[var(--color-border)] px-3 py-2">
                    <p className="truncate text-xs font-semibold text-[var(--color-text-primary)]">
                      {user.full_name}
                    </p>
                    <p className="truncate font-mono text-[11px] text-[var(--color-text-muted)]">{user.email}</p>
                  </div>
                  <div className="py-1">
                    <Link
                      href="/profile"
                      role="menuitem"
                      onClick={() => setMenuOpen(false)}
                      className="flex min-h-9 items-center gap-2 rounded-lg px-3 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
                    >
                      <UserCircle className="h-4 w-4 text-[var(--color-brand-primary)]" aria-hidden="true" />
                      <span>Hồ sơ Mini-CV</span>
                    </Link>
                    <Link
                      href="/bookmarks"
                      role="menuitem"
                      onClick={() => setMenuOpen(false)}
                      className="flex min-h-9 items-center justify-between rounded-lg px-3 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
                    >
                      <span className="inline-flex items-center gap-2">
                        <Bookmark className="h-4 w-4 text-[var(--color-brand-primary)]" aria-hidden="true" />
                        <span>Cuộc thi đã lưu</span>
                      </span>
                      {savedCount > 0 && (
                        <span className="rounded bg-[var(--color-surface-subtle)] px-1.5 py-0.5 font-mono text-[10px] font-semibold">
                          {savedCount}
                        </span>
                      )}
                    </Link>
                    <Link
                      href="/teams"
                      role="menuitem"
                      onClick={() => setMenuOpen(false)}
                      className="flex min-h-9 items-center gap-2 rounded-lg px-3 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
                    >
                      <Users className="h-4 w-4 text-[var(--color-brand-primary)]" aria-hidden="true" />
                      <span>Đội thi của tôi</span>
                    </Link>
                    {user.role === "admin" && (
                      <Link
                        href="/admin"
                        role="menuitem"
                        onClick={() => setMenuOpen(false)}
                        className="flex min-h-9 items-center gap-2 rounded-lg px-3 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
                      >
                        <ShieldCheck className="h-4 w-4 text-[var(--color-brand-accent)]" aria-hidden="true" />
                        <span>Quản trị hệ thống</span>
                      </Link>
                    )}
                  </div>
                  <div className="border-t border-[var(--color-border)] pt-1">
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        setMenuOpen(false);
                        void logout();
                      }}
                      className="flex min-h-9 w-full cursor-pointer items-center gap-2 rounded-lg px-3 text-xs font-medium text-[var(--color-brand-accent)] hover:bg-orange-50 dark:hover:bg-orange-950/30"
                    >
                      <LogOut className="h-4 w-4" aria-hidden="true" />
                      <span>Đăng xuất</span>
                    </button>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <Link
              href={loginHref}
              className="inline-flex min-h-9 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-lg bg-[var(--color-brand-primary)] px-3 py-1.5 text-sm font-semibold text-white transition-opacity hover:opacity-90 dark:text-slate-950 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--color-brand-primary)] sm:px-3.5"
            >
              <LogIn className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Đăng nhập</span>
            </Link>
          )}
        </div>
      </div>

      <dialog
        ref={dialogRef}
        id="mobile-nav-drawer"
        aria-label="Menu điều hướng di động"
        onCancel={() => setDrawerOpen(false)}
        onClick={(e) => {
          if (e.target === dialogRef.current) closeDrawer();
        }}
        className="m-0 h-dvh max-h-none w-72 max-w-[82vw] border-r border-[var(--color-border)] bg-[var(--color-surface)] p-0 text-[var(--color-text-primary)] backdrop:bg-black/50 overscroll-contain"
      >
        <div className="flex h-16 items-center justify-between border-b border-[var(--color-border)] px-4">
          <LogoFull />
          <button
            type="button"
            onClick={closeDrawer}
            aria-label="Đóng menu"
            className="inline-flex min-h-9 min-w-9 cursor-pointer items-center justify-center rounded-lg border border-[var(--color-border)]"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
        <nav aria-label="Di động" className="flex flex-col gap-1 p-3">
          {mobileNavItems.map((item) => {
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={closeDrawer}
                aria-current={active ? "page" : undefined}
                className={`inline-flex min-h-11 items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium ${
                  active
                    ? "bg-[var(--color-brand-primary)] text-white dark:text-slate-950"
                    : "text-[var(--color-text-primary)] hover:bg-[var(--color-surface-subtle)]"
                }`}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                <span>{item.label}</span>
                {item.href === "/bookmarks" && savedCount > 0 && (
                  <span className="ml-auto rounded-full bg-[var(--color-brand-accent)] px-2 py-0.5 font-mono text-[10px] font-bold text-white">
                    {savedCount}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>
      </dialog>
    </header>
  );
}
