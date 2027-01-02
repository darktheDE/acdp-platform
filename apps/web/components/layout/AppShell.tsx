import Link from "next/link";
import type { ReactNode } from "react";
import { ShieldAlert, ShieldCheck } from "lucide-react";
import { LogoFull } from "@/components/brand/AcdpLogo";
import { CONTACT_EMAIL, LEGAL_LINKS, TEAM_MEMBERS } from "@/components/legal/LegalPage";
import { TopNav } from "@/components/layout/TopNav";

export function AppShell({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col">
      <a
        href="#main-content"
        className="visually-hidden fixed left-4 top-4 z-50 rounded-md bg-[var(--color-brand-primary)] px-4 py-2 text-sm font-semibold text-white dark:text-slate-950 print:hidden"
      >
        Chuyển tới nội dung chính
      </a>
      <TopNav />
      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8 print:max-w-none print:p-0"
      >
        {children}
      </main>
      <footer className="mt-8 border-t border-[var(--color-border)] bg-[var(--color-surface)] print:hidden">
        <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
          <div className="grid gap-8 sm:grid-cols-2 lg:grid-cols-5">
            <div className="space-y-4 lg:col-span-2">
              <LogoFull />
              <p className="max-w-sm text-xs leading-relaxed text-[var(--color-text-muted)]">
                Nền tảng khám phá cuộc thi học thuật &amp; công nghệ, theo dõi xu hướng giải thưởng theo tháng
                và tra cứu thể lệ kèm liên kết nguồn chính thức từ Ban tổ chức.
              </p>
              <div className="inline-flex items-center gap-2 rounded-full border border-[var(--color-border)] bg-[var(--color-canvas)] px-3 py-1.5 text-xs font-medium text-[var(--color-text-primary)]">
                <span className="relative flex h-2 w-2" aria-hidden="true">
                  <span className="absolute inline-flex h-full w-full rounded-full bg-[var(--color-status-success)] opacity-60 motion-safe:animate-ping" />
                  <span className="relative inline-flex h-2 w-2 rounded-full bg-[var(--color-status-success)]" />
                </span>
                <span>Hệ thống dữ liệu hoạt động</span>
              </div>
            </div>

            <div>
              <h2 className="text-xs font-semibold uppercase tracking-wider text-[var(--color-text-primary)]">
                Khám phá
              </h2>
              <ul className="mt-3 space-y-2 text-xs text-[var(--color-text-muted)]">
                <li>
                  <Link href="/competitions" className="inline-flex py-1 transition-colors hover:text-[var(--color-brand-primary)]">
                    Tất cả cuộc thi
                  </Link>
                </li>
                <li>
                  <Link href="/competitions?status=open" className="inline-flex py-1 transition-colors hover:text-[var(--color-brand-primary)]">
                    Đang mở đăng ký
                  </Link>
                </li>
                <li>
                  <Link href="/competitions?domain=ai-data-science" className="inline-flex py-1 transition-colors hover:text-[var(--color-brand-primary)]">
                    AI &amp; Data Science
                  </Link>
                </li>
                <li>
                  <Link href="/competitions?domain=software-web-mobile" className="inline-flex py-1 transition-colors hover:text-[var(--color-brand-primary)]">
                    Software, Web &amp; Mobile
                  </Link>
                </li>
                <li>
                  <Link href="/competitions?domain=security-iot-embedded" className="inline-flex py-1 transition-colors hover:text-[var(--color-brand-primary)]">
                    Security, IoT &amp; Embedded
                  </Link>
                </li>
              </ul>
            </div>

            <div>
              <h2 className="text-xs font-semibold uppercase tracking-wider text-[var(--color-text-primary)]">
                Tính năng
              </h2>
              <ul className="mt-3 space-y-2 text-xs text-[var(--color-text-muted)]">
                <li>
                  <Link href="/dashboard" className="inline-flex py-1 transition-colors hover:text-[var(--color-brand-primary)]">
                    Thống kê &amp; Xu hướng
                  </Link>
                </li>
                <li>
                  <Link href="/copilot" className="inline-flex py-1 transition-colors hover:text-[var(--color-brand-primary)]">
                    Trợ lý Hỏi đáp Thể lệ
                  </Link>
                </li>
                <li>
                  <Link href="/teams" className="inline-flex py-1 transition-colors hover:text-[var(--color-brand-primary)]">
                    Tìm &amp; Lập đội thi
                  </Link>
                </li>
                <li>
                  <Link href="/bookmarks" className="inline-flex py-1 transition-colors hover:text-[var(--color-brand-primary)]">
                    Cuộc thi đã lưu
                  </Link>
                </li>
                <li>
                  <Link href="/profile" className="inline-flex py-1 transition-colors hover:text-[var(--color-brand-primary)]">
                    Hồ sơ Mini-CV
                  </Link>
                </li>
              </ul>
            </div>

            <div>
              <h2 className="text-xs font-semibold uppercase tracking-wider text-[var(--color-text-primary)]">
                Minh bạch dữ liệu
              </h2>
              <ul className="mt-3 space-y-2 text-xs text-[var(--color-text-muted)]">
                <li className="flex items-start gap-2 py-1">
                  <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--color-status-success)]" aria-hidden="true" />
                  <span>Mỗi cuộc thi đều dẫn về nguồn chính thức của Ban tổ chức.</span>
                </li>
                <li className="py-1">Câu trả lời của Trợ lý AI kèm trích dẫn nguồn để tự đối chiếu.</li>
                <li>
                  <Link href="/login" className="inline-flex py-1 font-medium text-[var(--color-brand-primary)] hover:underline">
                    Đăng nhập / Tạo tài khoản
                  </Link>
                </li>
              </ul>
            </div>
          </div>

          <div
            role="note"
            className="mt-8 flex items-start gap-3 rounded-lg border border-[var(--color-status-warning)] bg-[var(--color-canvas)] p-4 text-xs leading-relaxed text-[var(--color-text-primary)]"
          >
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[var(--color-status-warning)]" aria-hidden="true" />
            <div className="space-y-1.5">
              <p>
                <strong>Lưu ý quan trọng:</strong> ACDP chỉ là trang tổng hợp, không phải Ban tổ chức. Thông tin có thể sai hoặc đã thay đổi, và trang bên
                thứ ba có thể bị chuyển hướng sai hoặc bị chèn nội dung độc hại. Hãy tự kiểm tra kỹ nguồn chính thức trước khi đăng ký hoặc thanh toán.
              </p>
              <p>
                <strong>Cảnh báo:</strong> Không bao giờ chạy lệnh, mở Win+R/PowerShell hoặc dán mã theo yêu cầu của bất kỳ trang &quot;xác minh Cloudflare/CAPTCHA&quot;
                nào. Đó là chiêu lừa đảo. Đóng tab ngay.
              </p>
            </div>
          </div>

          <nav aria-label="Chính sách và pháp lý" className="mt-4">
            <ul className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-[var(--color-text-muted)]">
              {LEGAL_LINKS.map((l) => (
                <li key={l.href}>
                  <Link href={l.href} className="inline-flex py-1 underline transition-colors hover:text-[var(--color-brand-primary)]">
                    {l.label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>

          <div className="mt-4 flex flex-col gap-2 text-xs text-[var(--color-text-muted)] sm:flex-row sm:flex-wrap sm:items-center sm:gap-x-6">
            <p>
              Liên hệ:{" "}
              <a className="font-medium underline hover:text-[var(--color-brand-primary)]" href={`mailto:${CONTACT_EMAIL}`}>
                {CONTACT_EMAIL}
              </a>
            </p>
            <p className="flex flex-wrap items-center gap-x-2">
              <span>Thực hiện bởi</span>
              {TEAM_MEMBERS.map((m, i) => (
                <span key={m.github}>
                  {m.name} (
                  <a
                    className="underline hover:text-[var(--color-brand-primary)]"
                    href={`https://github.com/${m.github}`}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    @{m.github}
                  </a>
                  ){i < TEAM_MEMBERS.length - 1 ? "," : ""}
                </span>
              ))}
            </p>
          </div>

          <div className="mt-4 flex flex-col items-start justify-between gap-2 border-t border-[var(--color-border)] pt-5 text-xs text-[var(--color-text-muted)] sm:flex-row sm:items-center">
            <p>&copy; 2026–2027 ACDP — Nền tảng Khám phá Cuộc thi Học thuật &amp; Công nghệ.</p>
            <p>Dữ liệu tham khảo tổng hợp từ các cổng thông tin chính thức của BTC.</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
