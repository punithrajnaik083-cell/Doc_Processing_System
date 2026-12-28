"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { apiFetch } from "@/lib/api";
import {
  CheckCircle2,
  XCircle,
  Loader2,
  Sparkles,
  ShieldCheck,
  ArrowRight,
  Mail,
} from "lucide-react";

export default function VerifyEmailPage() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token");

  const [status, setStatus] = useState<
    "loading" | "success" | "error"
  >("loading");

  const [message, setMessage] = useState("");

  useEffect(() => {
    let active = true;

    async function verifyEmail() {
      if (!token) {
        setStatus("error");
        setMessage("Verification token is missing.");
        return;
      }

      try {
        const response = await apiFetch<{ message: string }>(
          "/api/auth/verify-email",
          {
            method: "POST",
            body: JSON.stringify({ token }),
          }
        );

        if (active) {
          setStatus("success");
          setMessage(response.message);
        }
      } catch (error) {
        if (active) {
          setStatus("error");
          setMessage(
            error instanceof Error
              ? error.message
              : "Email verification failed."
          );
        }
      }
    }

    verifyEmail();

    return () => {
      active = false;
    };
  }, [token]);

  return (
    <div className="relative flex min-h-[85vh] items-center justify-center overflow-hidden bg-slate-50 px-4 py-12">
      <div className="pointer-events-none absolute -left-32 -top-32 h-96 w-96 rounded-full bg-blue-200/30 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-32 -right-32 h-96 w-96 rounded-full bg-cyan-200/30 blur-3xl" />

      <div className="relative w-full max-w-lg overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-xl shadow-slate-200/60">
        <div className="bg-[#101b33] px-8 py-7 text-center sm:px-10">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-500 shadow-lg shadow-blue-900/30">
            <Sparkles className="h-6 w-6 text-white" />
          </div>

          <h2 className="mt-3 text-2xl font-bold tracking-tight text-white">
            QlamAI
          </h2>
          <p className="mt-1 text-xs font-semibold uppercase tracking-[0.2em] text-blue-200">
            Document Intelligence
          </p>
        </div>

        <div className="px-7 py-10 text-center sm:px-10 sm:py-12">
          {status === "loading" && (
            <>
              <div className="mx-auto flex h-20 w-20 items-center justify-center rounded-3xl bg-blue-50">
                <Loader2 className="h-10 w-10 animate-spin text-blue-600" />
              </div>

              <span className="mt-7 inline-block text-xs font-bold uppercase tracking-[0.2em] text-blue-600">
                Account verification
              </span>

              <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900">
                Verifying your email
              </h1>

              <p className="mt-3 text-sm leading-7 text-slate-500">
                Please wait while we securely verify your email address.
                This usually takes just a moment.
              </p>

              <div className="mt-8 flex items-center justify-center gap-2 text-xs text-slate-400">
                <ShieldCheck className="h-4 w-4 text-blue-500" />
                Secure email verification
              </div>
            </>
          )}

          {status === "success" && (
            <>
              <div className="mx-auto flex h-20 w-20 items-center justify-center rounded-3xl bg-emerald-50">
                <CheckCircle2 className="h-11 w-11 text-emerald-600" />
              </div>

              <span className="mt-7 inline-block text-xs font-bold uppercase tracking-[0.2em] text-emerald-600">
                Verification complete
              </span>

              <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900">
                Email verified!
              </h1>

              <p className="mt-3 text-sm leading-7 text-slate-500">
                {message}
              </p>

              <div className="mt-7 rounded-xl border border-emerald-100 bg-emerald-50/70 p-4">
                <div className="flex items-center justify-center gap-2 text-sm font-semibold text-emerald-700">
                  <Mail className="h-4 w-4" />
                  Your email address has been verified.
                </div>
              </div>

              <Link
                href="/login"
                className="mt-8 flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-6 py-3.5 text-sm font-bold text-white shadow-lg shadow-blue-600/20 transition hover:-translate-y-0.5 hover:bg-blue-700"
              >
                Continue to Login
                <ArrowRight className="h-4 w-4" />
              </Link>
            </>
          )}

          {status === "error" && (
            <>
              <div className="mx-auto flex h-20 w-20 items-center justify-center rounded-3xl bg-rose-50">
                <XCircle className="h-11 w-11 text-rose-600" />
              </div>

              <span className="mt-7 inline-block text-xs font-bold uppercase tracking-[0.2em] text-rose-600">
                Verification unsuccessful
              </span>

              <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900">
                Verification failed
              </h1>

              <p className="mt-3 text-sm leading-7 text-slate-500">
                {message}
              </p>

              <div className="mt-7 rounded-xl border border-rose-100 bg-rose-50 p-4 text-left">
                <p className="text-sm font-semibold text-rose-800">
                  What can you do?
                </p>
                <p className="mt-1 text-sm leading-6 text-rose-700">
                  Your verification link may be invalid or expired. You can
                  return to registration to try again.
                </p>
              </div>

              <Link
                href="/register"
                className="mt-8 flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-6 py-3.5 text-sm font-bold text-white shadow-lg shadow-blue-600/20 transition hover:-translate-y-0.5 hover:bg-blue-700"
              >
                Back to Registration
                <ArrowRight className="h-4 w-4" />
              </Link>
            </>
          )}
        </div>

        <div className="border-t border-slate-100 px-6 py-5">
          <div className="flex items-center justify-center gap-2 text-xs text-slate-400">
            <ShieldCheck className="h-4 w-4 text-emerald-600" />
            QlamAI secure account verification
          </div>
        </div>
      </div>
    </div>
  );
}
