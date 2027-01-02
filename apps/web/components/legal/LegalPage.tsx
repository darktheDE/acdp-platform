import Link from "next/link";
import type { ReactNode } from "react";

export const LEGAL_LAST_UPDATED = "02/01/2027";
export const CONTACT_EMAIL = "admin.acdplatform@gmail.com";
export const TEAM_MEMBERS = [
  { name: "Đỗ Kiến Hưng", github: "darktheDE" },
  { name: "Nguyễn Văn Quang Duy", github: "QuangDuyReal" },
] as const;

export const LEGAL_LINKS = [
  { href: "/legal", label: "Trung tâm pháp lý" },
  { href: "/legal/disclaimer", label: "Từ chối trách nhiệm" },
  { href: "/legal/security-warnings", label: "Cảnh báo an toàn" },
  { href: "/legal/terms", label: "Điều khoản sử dụng" },
  { href: "/legal/privacy", label: "Chính sách quyền riêng tư" },
] as const;

export function LegalPage({ title, intro, children }: { title: string; intro: string; children: ReactNode }) {
  return (
    <article className="mx-auto max-w-3xl space-y-6 py-4">
      <header className="space-y-2">
        <h1 className="text-2xl font-bold text-[var(--color-text-primary)]">{title}</h1>
        <p className="text-sm text-[var(--color-text-muted)]">Cập nhật lần cuối: {LEGAL_LAST_UPDATED}</p>
        <p className="text-sm leading-relaxed text-[var(--color-text-primary)]">{intro}</p>
      </header>
      <div className="space-y-6 text-sm leading-relaxed text-[var(--color-text-primary)]">{children}</div>
      <ContactBlock />
      <nav aria-label="Văn bản pháp lý khác" className="border-t border-[var(--color-border)] pt-4">
        <ul className="flex flex-wrap gap-x-4 gap-y-2 text-xs text-[var(--color-text-muted)]">
          {LEGAL_LINKS.map((l) => (
            <li key={l.href}>
              <Link href={l.href} className="underline hover:text-[var(--color-brand-primary)]">
                {l.label}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
    </article>
  );
}

export function ContactBlock() {
  return (
    <aside className="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] p-4 text-sm">
      <h2 className="text-base font-semibold text-[var(--color-text-primary)]">Liên hệ</h2>
      <p className="mt-1 text-[var(--color-text-muted)]">
        Báo lỗi thông tin, liên kết độc hại, yêu cầu gỡ nội dung hoặc thực hiện quyền dữ liệu cá nhân (truy cập, chỉnh sửa, xóa, rút lại đồng ý):
      </p>
      <p className="mt-2">
        Email:{" "}
        <a className="font-medium underline" href={`mailto:${CONTACT_EMAIL}`}>
          {CONTACT_EMAIL}
        </a>
      </p>
      <ul className="mt-2 space-y-1 text-[var(--color-text-muted)]">
        {TEAM_MEMBERS.map((m) => (
          <li key={m.github}>
            {m.name} —{" "}
            <a className="underline" href={`https://github.com/${m.github}`} target="_blank" rel="noopener noreferrer">
              github.com/{m.github}
            </a>
          </li>
        ))}
      </ul>
    </aside>
  );
}

export function LegalSection({ heading, children }: { heading: string; children: ReactNode }) {
  return (
    <section className="space-y-2">
      <h2 className="text-base font-semibold">{heading}</h2>
      {children}
    </section>
  );
}

export function BulletList({ items }: { items: ReactNode[] }) {
  return (
    <ul className="list-disc space-y-1.5 pl-5">
      {items.map((it, i) => (
        <li key={i}>{it}</li>
      ))}
    </ul>
  );
}
