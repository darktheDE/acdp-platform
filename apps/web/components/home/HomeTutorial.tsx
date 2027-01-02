"use client";

import { CirclePlay, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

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

export function HomeTutorial() {
  const dialog = useRef<HTMLDialogElement>(null);
  const player = useRef<HTMLVideoElement>(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (open) dialog.current?.showModal();
  }, [open]);

  return (
    <>
      <button
        type="button"
        aria-haspopup="dialog"
        className="mt-4 inline-flex min-h-11 items-center gap-2 rounded-lg px-1 text-sm font-semibold text-[var(--color-brand-primary)] hover:underline focus-visible:outline-2 focus-visible:outline-offset-4"
        onClick={() => setOpen(true)}
      >
        <CirclePlay aria-hidden="true" className="size-5" />
        Xem hướng dẫn
        <span className="text-xs font-medium text-[var(--color-text-muted)]">· 2:08</span>
      </button>
      <dialog
        ref={dialog}
        aria-labelledby="tutorial-title"
        className="fixed inset-0 m-auto h-dvh max-h-none w-screen max-w-none overflow-y-auto overscroll-contain bg-[var(--color-surface)] text-[var(--color-text-primary)] backdrop:bg-black"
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
                      const video = player.current;
                      if (!video) return;
                      video.currentTime = seconds;
                      video.scrollIntoView({ block: "center" });
                      video.focus({ preventScroll: true });
                      void video.play().catch(() => video.focus());
                    }}
                  >
                    <span className="mr-2 font-mono text-[var(--color-brand-primary)]">
                      {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, "0")}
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
