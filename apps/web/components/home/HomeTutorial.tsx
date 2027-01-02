"use client";

import { ArrowUpRight, Film, Play, X } from "lucide-react";
import { useRef, useState } from "react";
import { flushSync } from "react-dom";

const chapters = [
  [0, "Giới thiệu"],
  [4, "Tài khoản và Mini-CV"],
  [24, "Tìm và lưu cuộc thi"],
  [52, "Trợ lý Thể lệ"],
  [68, "Thống kê"],
  [80, "Xin tham gia đội"],
  [92, "Lập và quản lý đội"],
  [112, "Đội của tôi và xuất PDF"],
] as const;

function timestamp(seconds: number) {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

export function HomeTutorial() {
  const dialog = useRef<HTMLDialogElement>(null);
  const player = useRef<HTMLVideoElement>(null);
  const [open, setOpen] = useState(false);

  function playChapter(seconds: number) {
    if (!open) {
      // Mount and play within the original user gesture, including on mobile Safari.
      flushSync(() => setOpen(true));
      dialog.current?.showModal();
    }
    const video = player.current;
    if (!video) return;
    dialog.current?.scrollTo(0, 0);
    video.currentTime = seconds;
    void video.play().catch(() => {
      if (video.isConnected) video.focus({ preventScroll: true });
    });
  }

  return (
    <>
      <section
        id="huong-dan"
        aria-labelledby="tutorial-heading"
        className="tutorial-panel grid scroll-mt-24 items-center gap-5 overflow-hidden rounded-3xl border border-blue-900 p-5 text-white sm:p-8 lg:grid-cols-[5fr_7fr] lg:gap-x-10 lg:p-10"
      >
        <div className="lg:self-end">
          <p className="flex items-center gap-2 text-xs font-bold uppercase tracking-widest text-blue-200">
            <Film className="size-4" aria-hidden="true" />
            Video hướng dẫn
          </p>
          <h2 id="tutorial-heading" className="mt-3 text-balance text-2xl font-bold leading-tight tracking-tight sm:text-3xl lg:text-4xl">
            Từ tìm cuộc thi đến lập đội
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-blue-100">
            Xem cách dùng ACDP trong 2 phút 08 giây hoặc chọn một chương để bắt đầu.
          </p>
        </div>
        <button
          type="button"
          aria-haspopup="dialog"
          aria-label="Phát video hướng dẫn ACDP từ đầu, 2 phút 08 giây"
          onClick={() => playChapter(0)}
          className="group relative isolate flex aspect-video w-full items-center justify-center overflow-hidden rounded-2xl bg-slate-950 shadow-xl ring-1 ring-white/25 focus-visible:outline-2 focus-visible:outline-offset-4 lg:col-start-2 lg:row-span-2 lg:row-start-1"
        >
          <span aria-hidden="true" className="absolute inset-0 -z-10 bg-[url('/tutorial/acdp-v2.webp')] bg-cover bg-center" />
          <span aria-hidden="true" className="absolute inset-0 -z-10 bg-gradient-to-t from-slate-950/80 via-slate-950/25 to-slate-950/10" />
          <span className="grid size-14 place-items-center rounded-full bg-white text-blue-900 shadow-lg ring-8 ring-white/20 motion-safe:transition-transform motion-safe:group-hover:scale-110 sm:size-20">
            <Play className="ml-1 size-6 fill-current sm:size-8" aria-hidden="true" />
          </span>
          <span className="absolute inset-x-4 bottom-3 flex items-center justify-between text-sm font-semibold sm:inset-x-6 sm:bottom-5">
            Xem từ đầu
            <span className="rounded bg-black/70 px-2 py-1 font-mono text-xs">2:08</span>
          </span>
        </button>
        <nav aria-label="Chọn nhanh chương hướng dẫn" className="divide-y divide-white/15 lg:self-start">
          {chapters.map(([seconds, label]) => [4, 24, 52, 80].includes(seconds) && (
            <button
              key={seconds}
              type="button"
              aria-haspopup="dialog"
              onClick={() => playChapter(seconds)}
              className="group flex min-h-11 w-full items-center gap-3 rounded-sm text-left text-sm font-medium hover:text-blue-200 focus-visible:outline-2 focus-visible:outline-offset-2"
            >
              <span className="font-mono text-xs text-blue-200">{timestamp(seconds)}</span>
              {label}
              <ArrowUpRight aria-hidden="true" className="ml-auto size-4 text-blue-200 motion-safe:transition-transform motion-safe:group-hover:translate-x-0.5" />
            </button>
          ))}
        </nav>
      </section>
      <dialog
        ref={dialog}
        aria-labelledby="tutorial-title"
        className="tutorial-dialog fixed inset-0 m-auto h-dvh max-h-none w-screen max-w-none overflow-y-auto overscroll-contain bg-[var(--color-surface)] text-[var(--color-text-primary)] backdrop:bg-black"
        onClose={() => setOpen(false)}
        onClick={(event) => {
          if (event.target === event.currentTarget) dialog.current?.close();
        }}
      >
        {open && (
          <div>
            <div className="flex items-center justify-between gap-2 py-2 pl-4 pr-2">
              <h2 id="tutorial-title" className="font-semibold">Từ tìm cuộc thi đến lập đội</h2>
              <button
                type="button"
                aria-label="Đóng hướng dẫn"
                onClick={() => dialog.current?.close()}
                className="grid size-11 shrink-0 place-items-center rounded-full hover:bg-[var(--color-surface-subtle)] focus-visible:outline-2"
              >
                <X aria-hidden="true" className="size-5" />
              </button>
            </div>
            <video
              ref={player}
              className="aspect-video max-h-[calc(100dvh-3.75rem)] w-full bg-black"
              aria-label="Hướng dẫn sử dụng ACDP, thuyết minh và phụ đề tiếng Việt"
              controls
              playsInline
              preload="none"
              poster="/tutorial/acdp-v2.webp"
              src="/tutorial/acdp-v2.mp4"
            >
              <track default kind="captions" srcLang="vi" label="Tiếng Việt" src="/tutorial/acdp-v2.vi.vtt" />
            </video>
            <div className="mx-auto max-w-5xl px-4 pt-4">
              <p className="mb-3 text-sm text-[var(--color-text-muted)]">
                Giọng đọc do AI tạo. Hồ sơ, hội thoại và đội thi trong video là ví dụ minh họa.
              </p>
              <nav aria-label="Chương video" className="flex flex-wrap gap-2">
                {chapters.map(([seconds, label]) => (
                  <button
                    key={seconds}
                    type="button"
                    className="min-h-11 rounded-lg border border-[var(--color-border)] px-3 py-2 text-left text-sm hover:bg-[var(--color-surface-subtle)]"
                    onClick={() => {
                      playChapter(seconds);
                      player.current?.focus({ preventScroll: true });
                    }}
                  >
                    <span className="mr-2 font-mono text-[var(--color-brand-primary)]">
                      {timestamp(seconds)}
                    </span>
                    {label}
                  </button>
                ))}
              </nav>
            </div>
            <details className="mx-auto max-w-5xl p-4 text-sm leading-relaxed">
              <summary className="cursor-pointer font-semibold">Đọc hướng dẫn từng bước</summary>
              <ol className="mt-3 list-decimal space-y-2 pl-5">
                <li>Đăng nhập, mở Hồ sơ Mini-CV, thêm kỹ năng và bật trạng thái sẵn sàng ghép đội.</li>
                <li>Nhấn Ctrl+K để tìm nhanh, hoặc mở Khám phá để lọc theo lĩnh vực và hình thức thi.</li>
                <li>Kiểm tra hạn đăng ký và quy mô đội. Thêm ghi chú rồi lưu cuộc thi để theo dõi.</li>
                <li>Hỏi Trợ lý Thể lệ từ trang chi tiết và đối chiếu câu trả lời với nguồn của ban tổ chức.</li>
                <li>Mở Thống kê để so sánh mùa thi theo tháng hoặc học kỳ và xem số liệu dạng bảng.</li>
                <li>Trong Tìm &amp; Lập đội thi, chọn đội đang tuyển, điền vị trí và gửi lời giới thiệu kèm Mini-CV.</li>
                <li>Nếu lập đội, nhập nhu cầu tuyển thành viên, xem hồ sơ ứng viên và duyệt yêu cầu.</li>
                <li>Mở Đội thi, chọn Xem trang đội &amp; In để sao chép thông tin hoặc lưu PDF.</li>
              </ol>
              <div className="mt-3 flex flex-wrap gap-4">
                <a className="underline" href="/tutorial/acdp-v2.mp4" download>Tải video hướng dẫn</a>
                <a className="underline" href="/tutorial/acdp-v2.vi.vtt" download>Tải phụ đề tiếng Việt</a>
              </div>
            </details>
          </div>
        )}
      </dialog>
    </>
  );
}
