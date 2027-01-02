"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { apiFetch, ApiError, type TokenResponse, type UserProfileDTO } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";

function resolveSafeNextPath(raw: string | null): string | null {
  if (!raw) return null;
  const trimmed = raw.trim();
  if (!trimmed.startsWith("/") || trimmed.startsWith("//") || trimmed.startsWith("/\\")) {
    return null;
  }
  if (trimmed === "/login") return null;
  return trimmed;
}

function LoginFormContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const nextPath = resolveSafeNextPath(searchParams.get("next"));
  const { setSession } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [studentId, setStudentId] = useState("");
  const [password, setPassword] = useState("");
  const [showPwd, setShowPwd] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [acceptedLegal, setAcceptedLegal] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setErrorMsg(null);
    try {
      if (mode === "register") {
        await apiFetch<UserProfileDTO>("/api/v1/auth/register", {
          method: "POST",
          body: JSON.stringify({
            email: email.trim(),
            full_name: fullName.trim(),
            password,
            student_or_staff_id: studentId.trim() || null,
          }),
        });
      }
      const token = await apiFetch<TokenResponse>("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({ email: email.trim(), password }),
      });
      setSession(token);
      if (nextPath) {
        router.push(nextPath);
      } else {
        router.push(mode === "register" ? "/profile?welcome=1" : "/competitions");
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(err.detail);
      } else {
        setErrorMsg("Không thể kết nối máy chủ xác thực.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto my-8 max-w-md rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-xs sm:p-8">
      <div className="flex gap-2 rounded-xl bg-[var(--color-canvas)] p-1" role="tablist" aria-label="Chế độ tài khoản">
        <button
          type="button"
          role="tab"
          aria-selected={mode === "login"}
          onClick={() => {
            setMode("login");
            setAcceptedLegal(false);
            setErrorMsg(null);
          }}
          className={`min-h-10 flex-1 cursor-pointer rounded-lg text-sm font-semibold transition-colors ${
            mode === "login"
              ? "bg-[var(--color-brand-primary)] text-white dark:text-slate-950"
              : "text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)]"
          }`}
        >
          Đăng nhập
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={mode === "register"}
          onClick={() => {
            setMode("register");
            setErrorMsg(null);
          }}
          className={`min-h-10 flex-1 cursor-pointer rounded-lg text-sm font-semibold transition-colors ${
            mode === "register"
              ? "bg-[var(--color-brand-primary)] text-white dark:text-slate-950"
              : "text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)]"
          }`}
        >
          Đăng ký
        </button>
      </div>

      <h1 className="mt-5 text-xl font-bold text-[var(--color-text-primary)]">
        {mode === "login" ? "Đăng nhập ACDP Portal" : "Tạo tài khoản mới"}
      </h1>
      <p className="mt-1 text-xs leading-relaxed text-[var(--color-text-muted)]">
        Lưu danh sách cuộc thi theo dõi, lập đội thi theo kỹ năng và lịch sử hỏi đáp thể lệ cá nhân
      </p>

      <form onSubmit={(e) => void handleSubmit(e)} className="mt-5 space-y-4">
        {mode === "register" && (
          <>
            <div>
              <label htmlFor="auth-fullname" className="block text-xs font-semibold text-[var(--color-text-primary)]">
                Họ và tên <span aria-hidden="true">*</span>
              </label>
              <input
                id="auth-fullname"
                name="name"
                type="text"
                required
                minLength={2}
                autoComplete="name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="mt-1.5 min-h-12 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] px-3 text-sm"
              />
            </div>
            <div>
              <label htmlFor="auth-mssv" className="block text-xs font-semibold text-[var(--color-text-primary)]">
                Mã định danh (tùy chọn)
              </label>
              <input
                id="auth-mssv"
                name="student_id"
                type="text"
                value={studentId}
                onChange={(e) => setStudentId(e.target.value)}
                placeholder="Ví dụ: 23133030"
                className="mt-1.5 min-h-12 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] px-3 text-sm"
              />
            </div>
          </>
        )}

        <div>
          <label htmlFor="auth-email" className="block text-xs font-semibold text-[var(--color-text-primary)]">
            Email <span aria-hidden="true">*</span>
          </label>
          <input
            id="auth-email"
            name="email"
            type="email"
            required
            autoComplete="email"
            autoCapitalize="none"
            spellCheck={false}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="mt-1.5 min-h-12 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] px-3 text-sm"
          />
        </div>

        <div>
          <label htmlFor="auth-password" className="block text-xs font-semibold text-[var(--color-text-primary)]">
            Mật khẩu <span aria-hidden="true">*</span>
          </label>
          <p id="pwd-hint" className="mt-0.5 text-[11px] text-[var(--color-text-muted)]">
            Tối thiểu 8 ký tự.
          </p>
          <div className="relative mt-1">
            <input
              id="auth-password"
              name="password"
              type={showPwd ? "text" : "password"}
              required
              minLength={8}
              aria-describedby="pwd-hint"
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="min-h-12 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] pl-3 pr-11 text-sm"
            />
            <button
              type="button"
              onClick={() => setShowPwd((p) => !p)}
              aria-pressed={showPwd}
              aria-label={showPwd ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
              className="absolute right-2 top-2 inline-flex min-h-8 min-w-8 cursor-pointer items-center justify-center rounded-md text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)]"
            >
              {showPwd ? <EyeOff className="h-4 w-4" aria-hidden="true" /> : <Eye className="h-4 w-4" aria-hidden="true" />}
            </button>
          </div>
        </div>

        {mode === "register" && (
          <div className="flex items-start gap-2">
            <input
              id="auth-legal"
              name="accept_legal"
              type="checkbox"
              required
              checked={acceptedLegal}
              onChange={(e) => setAcceptedLegal(e.target.checked)}
              className="mt-0.5 h-4 w-4 shrink-0 cursor-pointer"
            />
            <label htmlFor="auth-legal" className="text-xs leading-relaxed text-[var(--color-text-muted)]">
              Tôi đã đọc và đồng ý với{" "}
              <a href="/legal/terms" target="_blank" rel="noopener noreferrer" className="underline">
                Điều khoản sử dụng
              </a>{" "}
              và{" "}
              <a href="/legal/privacy" target="_blank" rel="noopener noreferrer" className="underline">
                Chính sách quyền riêng tư
              </a>
              , đồng thời hiểu ACDP chỉ là trang tổng hợp và cần tự kiểm tra nguồn.
            </label>
          </div>
        )}

        {errorMsg && (
          <div
            role="alert"
            className="rounded-lg border border-[var(--color-brand-accent)]/40 bg-orange-50 px-3 py-2 text-xs text-[var(--color-brand-accent)] dark:bg-orange-950/30"
          >
            {errorMsg}
          </div>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="min-h-12 w-full cursor-pointer rounded-lg bg-[var(--color-brand-primary)] px-4 py-2.5 text-sm font-semibold text-white transition-opacity hover:opacity-90 disabled:opacity-60 dark:text-slate-950"
        >
          {submitting ? "Đang xử lý..." : mode === "login" ? "Đăng nhập" : "Đăng ký & Đăng nhập"}
        </button>
      </form>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="mx-auto my-8 h-96 max-w-md animate-pulse rounded-2xl bg-[var(--color-surface)]" />}>
      <LoginFormContent />
    </Suspense>
  );
}
