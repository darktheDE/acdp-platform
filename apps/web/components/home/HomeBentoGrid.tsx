import Link from "next/link";
import { ArrowUpRight, BarChart3, Bot, CheckCircle2, ExternalLink, FileText, Printer, Sparkles, Users } from "lucide-react";

export function HomeBentoGrid() {
  return (
    <section aria-label="Năng lực nổi bật của ACDP" className="space-y-5">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-[var(--color-text-primary)]">
          Đầy đủ Công cụ cho Hành trình Thi đấu
        </h2>
        <p className="mt-1 text-sm text-[var(--color-text-muted)]">
          Từ khám phá đề bài, kiểm chứng thể lệ đến ghép đội theo kỹ năng và xuất hồ sơ đội thi PDF
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-6">
        {/* Tile 1: Rule Assistant (4 cols) */}
        <Link
          href="/copilot"
          className="group relative flex flex-col justify-between overflow-hidden rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 transition-all duration-200 hover:-translate-y-0.5 hover:border-[var(--color-brand-primary)]/40 hover:shadow-md md:col-span-4"
        >
          <div className="flex items-start justify-between gap-4">
            <div>
              <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--color-brand-primary)]/10 text-[var(--color-brand-primary)]">
                <Bot className="h-5 w-5" aria-hidden="true" />
              </span>
              <h3 className="mt-4 text-lg font-bold text-[var(--color-text-primary)]">
                Trợ lý Hỏi đáp Thể lệ kèm Trích dẫn Gốc
              </h3>
              <p className="mt-1.5 max-w-xl text-sm leading-relaxed text-[var(--color-text-muted)]">
                Đặt câu hỏi bằng tiếng Việt về đối tượng dự thi, quy mô đội, hạn nộp bài và cơ cấu giải thưởng.
                Mọi câu trả lời đều kèm liên kết nguồn chính thức để bạn tự kiểm chứng.
              </p>
            </div>
            <ArrowUpRight className="h-5 w-5 shrink-0 text-[var(--color-text-muted)] transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-[var(--color-brand-primary)]" aria-hidden="true" />
          </div>

          <div className="mt-5 space-y-2.5 rounded-xl border border-[var(--color-border)] bg-[var(--color-canvas)] p-4 text-xs">
            <div className="ml-auto max-w-sm rounded-lg bg-[var(--color-brand-primary)] px-3 py-2 text-white dark:text-slate-950">
              IT Consultant Challenge yêu cầu quy mô đội mấy người?
            </div>
            <div className="max-w-lg space-y-2 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] p-3 text-[var(--color-text-primary)]">
              <p className="leading-relaxed">
                Mỗi đội gồm <strong className="font-semibold">3–4 thành viên</strong>, miễn phí đăng ký và có thể ghép nhóm liên trường theo quy định của Ban tổ chức.
              </p>
              <div className="flex flex-wrap items-center gap-2 pt-0.5 text-[11px]">
                <span className="inline-flex items-center gap-1 rounded-md bg-emerald-50 px-2 py-0.5 font-medium text-[var(--color-status-success)] dark:bg-emerald-950/40">
                  <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                  <span>Có trích dẫn nguồn</span>
                </span>
                <span className="inline-flex items-center gap-1 rounded-md border border-[var(--color-border)] px-2 py-0.5 font-mono text-[var(--color-brand-primary)]">
                  <span>itconsultantchallenge.org</span>
                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                </span>
              </div>
            </div>
          </div>
        </Link>

        {/* Tile 2: Skill-based Team Matching (2 cols) */}
        <Link
          href="/teams"
          className="group flex flex-col justify-between rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 transition-all duration-200 hover:-translate-y-0.5 hover:border-[var(--color-brand-primary)]/40 hover:shadow-md md:col-span-2"
        >
          <div>
            <div className="flex items-start justify-between gap-2">
              <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-orange-50 text-[var(--color-brand-accent)] dark:bg-orange-950/40">
                <Users className="h-5 w-5" aria-hidden="true" />
              </span>
              <ArrowUpRight className="h-5 w-5 shrink-0 text-[var(--color-text-muted)] transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-[var(--color-brand-accent)]" aria-hidden="true" />
            </div>
            <h3 className="mt-4 text-lg font-bold text-[var(--color-text-primary)]">
              Ghép đội theo Kỹ năng
            </h3>
            <p className="mt-1.5 text-xs leading-relaxed text-[var(--color-text-muted)]">
              Tạo đội ngay trên trang chi tiết cuộc thi, đối chiếu mức độ phù hợp kỹ năng và duyệt đơn kèm Mini-CV.
            </p>
          </div>

          <div className="mt-5 space-y-2.5 rounded-xl border border-[var(--color-border)] bg-[var(--color-canvas)] p-3.5 text-xs">
            <div className="flex items-center justify-between font-semibold">
              <span className="text-[var(--color-text-primary)]">Mức độ phù hợp</span>
              <span className="font-mono text-[var(--color-brand-primary)]">88%</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-[var(--color-surface-subtle)]">
              <div className="h-full w-[88%] rounded-full bg-[var(--color-brand-primary)]" />
            </div>
            <div className="flex flex-wrap gap-1.5 pt-1">
              <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-[var(--color-status-success)] dark:bg-emerald-950/40">
                +Python
              </span>
              <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-[var(--color-status-success)] dark:bg-emerald-950/40">
                +UI/UX
              </span>
              <span className="rounded-full bg-[var(--color-surface-subtle)] px-2 py-0.5 text-[11px] text-[var(--color-text-muted)]">
                3/4 TV
              </span>
            </div>
          </div>
        </Link>

        {/* Tile 3: Seasonality Radar (2 cols) */}
        <Link
          href="/dashboard"
          className="group flex flex-col justify-between rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 transition-all duration-200 hover:-translate-y-0.5 hover:border-[var(--color-brand-primary)]/40 hover:shadow-md md:col-span-2"
        >
          <div>
            <div className="flex items-start justify-between gap-2">
              <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-[var(--color-status-success)] dark:bg-emerald-950/40">
                <BarChart3 className="h-5 w-5" aria-hidden="true" />
              </span>
              <ArrowUpRight className="h-5 w-5 shrink-0 text-[var(--color-text-muted)] transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-[var(--color-status-success)]" aria-hidden="true" />
            </div>
            <h3 className="mt-4 text-lg font-bold text-[var(--color-text-primary)]">
              Canh mùa thi theo Học kỳ
            </h3>
            <p className="mt-1.5 text-xs leading-relaxed text-[var(--color-text-muted)]">
              Quan sát phân bổ cuộc thi theo tháng và khung học kỳ HK1 · HK2 · Hè để chủ động chuẩn bị sớm.
            </p>
          </div>

          <div className="mt-5 flex items-end gap-2.5 rounded-xl border border-[var(--color-border)] bg-[var(--color-canvas)] px-4 pb-3 pt-5" aria-hidden="true">
            {[
              { label: "HK1", h: "h-12", color: "bg-[var(--color-chart-1)]" },
              { label: "HK2", h: "h-20", color: "bg-[var(--color-chart-2)]" },
              { label: "Hè", h: "h-9", color: "bg-[var(--color-chart-3)]" },
              { label: "T9–10", h: "h-14", color: "bg-[var(--color-chart-1)]" },
              { label: "T2–3", h: "h-16", color: "bg-[var(--color-chart-2)]" },
            ].map((bar) => (
              <div key={bar.label} className="flex flex-1 flex-col items-center gap-1.5">
                <div className={`w-full rounded-t-md ${bar.h} ${bar.color} opacity-90 transition-opacity group-hover:opacity-100`} />
                <span className="font-mono text-[10px] text-[var(--color-text-muted)]">{bar.label}</span>
              </div>
            ))}
          </div>
        </Link>

        {/* Tile 4: Mini-CV & Printable Team PDF (4 cols) */}
        <Link
          href="/profile"
          className="group flex flex-col justify-between rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 transition-all duration-200 hover:-translate-y-0.5 hover:border-[var(--color-brand-primary)]/40 hover:shadow-md md:col-span-4"
        >
          <div className="flex items-start justify-between gap-4">
            <div>
              <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-amber-50 text-[var(--color-status-warning)] dark:bg-amber-950/40">
                <FileText className="h-5 w-5" aria-hidden="true" />
              </span>
              <h3 className="mt-4 text-lg font-bold text-[var(--color-text-primary)]">
                Hồ sơ Mini-CV &amp; Phiếu Đội thi Xuất PDF
              </h3>
              <p className="mt-1.5 max-w-xl text-sm leading-relaxed text-[var(--color-text-muted)]">
                Quản lý chuyên ngành, thẻ kỹ năng, tệp CV PDF cá nhân và tạo trang tổng hợp đội thi chuẩn in A4
                để gửi cố vấn hoặc đăng ký nhanh với Ban tổ chức.
              </p>
            </div>
            <ArrowUpRight className="h-5 w-5 shrink-0 text-[var(--color-text-muted)] transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-[var(--color-status-warning)]" aria-hidden="true" />
          </div>

          <div className="mt-5 grid gap-2.5 sm:grid-cols-3">
            <div className="flex items-center gap-2.5 rounded-xl border border-[var(--color-border)] bg-[var(--color-canvas)] px-3.5 py-3 text-xs">
              <Sparkles className="h-4 w-4 shrink-0 text-[var(--color-brand-primary)]" aria-hidden="true" />
              <span className="font-medium text-[var(--color-text-primary)]">Thẻ kỹ năng &amp; vai trò</span>
            </div>
            <div className="flex items-center gap-2.5 rounded-xl border border-[var(--color-border)] bg-[var(--color-canvas)] px-3.5 py-3 text-xs">
              <FileText className="h-4 w-4 shrink-0 text-[var(--color-brand-accent)]" aria-hidden="true" />
              <span className="font-medium text-[var(--color-text-primary)]">Đính kèm CV PDF ≤ 2 MB</span>
            </div>
            <div className="flex items-center gap-2.5 rounded-xl border border-[var(--color-border)] bg-[var(--color-canvas)] px-3.5 py-3 text-xs">
              <Printer className="h-4 w-4 shrink-0 text-[var(--color-status-success)]" aria-hidden="true" />
              <span className="font-medium text-[var(--color-text-primary)]">In / Lưu PDF chuẩn A4</span>
            </div>
          </div>
        </Link>
      </div>
    </section>
  );
}
