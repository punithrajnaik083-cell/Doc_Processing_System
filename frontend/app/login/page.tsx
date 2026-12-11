
"use client";

import { useState, useEffect, FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/auth-provider";
import {
    Sparkles,
    Mail,
    LockKeyhole,
    ArrowRight,
    ShieldCheck,
    FileText,
    Loader2,
} from "lucide-react";

export default function LoginPage() {
    const router = useRouter();

    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [submitting, setSubmitting] = useState(false);
    const [error, setError] = useState("");

    const { login, loginWithGoogle, user, loading } = useAuth();

    useEffect(() => {
        if (!loading && user) {
            router.replace("/");
        }
    }, [loading, user, router]);

    async function handleSubmit(e: FormEvent<HTMLFormElement>) {
        e.preventDefault();
        setError("");
        setSubmitting(true);

        try {
            await login(email.trim(), password);
            router.replace("/");
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Login failed. Please try again."
            );
        } finally {
            setSubmitting(false);
        }
    }

    async function handleGoogleLogin() {
        setError("");
        setSubmitting(true);

        try {
            await loginWithGoogle();
            router.replace("/");
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Google sign-in failed. Please try again."
            );
        } finally {
            setSubmitting(false);
        }
    }

    if (loading || user) {
        return (
            <div className="flex min-h-[70vh] items-center justify-center">
                <div className="text-center">
                    <Loader2 className="mx-auto h-8 w-8 animate-spin text-indigo-600" />
                    <p className="mt-3 text-sm text-slate-500">
                        Checking authentication...
                    </p>
                </div>
            </div>
        );
    }

    return (
        <div className="relative flex min-h-[80vh] items-center justify-center overflow-hidden px-4 py-12">
            <div className="pointer-events-none absolute -left-32 -top-32 h-80 w-80 rounded-full bg-indigo-200/40 blur-3xl" />
            <div className="pointer-events-none absolute -bottom-32 -right-32 h-80 w-80 rounded-full bg-violet-200/40 blur-3xl" />

            <div className="relative grid w-full max-w-5xl overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-2xl shadow-indigo-100/50 md:grid-cols-2">
                <div className="relative hidden flex-col justify-between overflow-hidden bg-gradient-to-br from-indigo-700 via-violet-700 to-purple-800 p-10 text-white md:flex">
                    <div className="absolute -right-20 -top-20 h-72 w-72 rounded-full border-[35px] border-white/10" />
                    <div className="absolute -bottom-24 -left-20 h-72 w-72 rounded-full bg-white/10 blur-2xl" />

                    <div className="relative">
                        <div className="flex items-center gap-3">
                            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-white/15 backdrop-blur">
                                <Sparkles className="h-6 w-6" />
                            </div>
                            <span className="text-2xl font-bold tracking-tight">
                                QlamAI
                            </span>
                        </div>

                        <div className="mt-20">
                            <span className="rounded-full border border-white/20 bg-white/10 px-4 py-2 text-xs font-semibold uppercase tracking-widest">
                                Intelligent document processing
                            </span>

                            <h2 className="mt-7 text-4xl font-bold leading-tight">
                                Your documents.
                                <br />
                                Smarter workflows.
                            </h2>

                            <p className="mt-5 max-w-sm text-sm leading-7 text-indigo-100">
                                Extract information, validate business documents,
                                and manage your processing workflow in one place.
                            </p>
                        </div>
                    </div>

                    <div className="relative rounded-2xl border border-white/20 bg-white/10 p-5 backdrop-blur">
                        <div className="flex items-center gap-3">
                            <div className="rounded-xl bg-emerald-400/20 p-3">
                                <FileText className="h-6 w-6 text-emerald-200" />
                            </div>
                            <div>
                                <p className="text-sm font-semibold">
                                    AI-powered processing
                                </p>
                                <p className="mt-1 text-xs text-indigo-100">
                                    From upload to validation
                                </p>
                            </div>
                            <ShieldCheck className="ml-auto h-6 w-6 text-emerald-200" />
                        </div>
                    </div>
                </div>

                <div className="p-7 sm:p-10 lg:p-12">
                    <div className="mb-8 md:hidden">
                        <div className="flex items-center gap-2 text-xl font-bold text-indigo-700">
                            <Sparkles className="h-6 w-6" />
                            QlamAI
                        </div>
                    </div>

                    <div className="mb-8">
                        <span className="text-xs font-bold uppercase tracking-[0.2em] text-indigo-600">
                            Welcome back
                        </span>
                        <h1 className="mt-3 text-3xl font-bold tracking-tight text-slate-900">
                            Sign in to your account
                        </h1>
                        <p className="mt-3 text-sm leading-6 text-slate-500">
                            Access your document workspace and continue where you left off.
                        </p>
                    </div>

                    <button
                        type="button"
                        onClick={handleGoogleLogin}
                        disabled={submitting}
                        className="mb-6 flex w-full items-center justify-center gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm font-semibold text-slate-700 shadow-sm transition hover:border-indigo-200 hover:bg-indigo-50 disabled:cursor-not-allowed disabled:opacity-60"
                    >
                        <svg className="h-5 w-5" viewBox="0 0 48 48" aria-hidden="true">
                            <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5Z" />
                            <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.76 7.18l7.73 6C44.42 37.94 46.98 31.73 46.98 24.55Z" />
                            <path fill="#FBBC05" d="M10.53 28.59A14.4 14.4 0 0 1 9.75 24c0-1.59.27-3.12.76-4.59l-7.98-6.19A23.9 23.9 0 0 0 0 24c0 3.87.93 7.52 2.56 10.78l7.97-6.19Z" />
                            <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.91-5.8l-7.73-6c-2.14 1.44-4.89 2.3-8.18 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48Z" />
                        </svg>
                        Continue with Google
                    </button>

                    <div className="mb-6 flex items-center gap-3">
                        <div className="h-px flex-1 bg-slate-200" />
                        <span className="text-[10px] font-bold tracking-widest text-slate-400">
                            OR CONTINUE WITH EMAIL
                        </span>
                        <div className="h-px flex-1 bg-slate-200" />
                    </div>

                    <form onSubmit={handleSubmit} className="space-y-5">
                        <div>
                            <label htmlFor="email" className="mb-2 block text-sm font-semibold text-slate-700">
                                Email address
                            </label>
                            <div className="relative">
                                <Mail className="absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" />
                                <input
                                    id="email"
                                    type="email"
                                    value={email}
                                    onChange={(e) => setEmail(e.target.value)}
                                    placeholder="you@example.com"
                                    autoComplete="email"
                                    required
                                    className="w-full rounded-xl border border-slate-200 bg-slate-50 py-3 pl-11 pr-4 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-indigo-400 focus:bg-white focus:ring-4 focus:ring-indigo-100"
                                />
                            </div>
                        </div>

                        <div>
                            <label htmlFor="password" className="mb-2 block text-sm font-semibold text-slate-700">
                                Password
                            </label>
                            <div className="relative">
                                <LockKeyhole className="absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" />
                                <input
                                    id="password"
                                    type="password"
                                    value={password}
                                    onChange={(e) => setPassword(e.target.value)}
                                    placeholder="Enter your password"
                                    autoComplete="current-password"
                                    required
                                    className="w-full rounded-xl border border-slate-200 bg-slate-50 py-3 pl-11 pr-4 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-indigo-400 focus:bg-white focus:ring-4 focus:ring-indigo-100"
                                />
                            </div>
                        </div>

                        {error && (
                            <div
                                role="alert"
                                className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700"
                            >
                                {error}
                            </div>
                        )}

                        <button
                            type="submit"
                            disabled={submitting}
                            className="group flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 px-4 py-3.5 text-sm font-bold text-white shadow-lg shadow-indigo-200 transition hover:-translate-y-0.5 hover:from-indigo-700 hover:to-violet-700 hover:shadow-xl disabled:cursor-not-allowed disabled:opacity-60"
                        >
                            {submitting ? (
                                <>
                                    <Loader2 className="h-5 w-5 animate-spin" />
                                    Signing in...
                                </>
                            ) : (
                                <>
                                    Sign In
                                    <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" />
                                </>
                            )}
                        </button>
                    </form>

                    <p className="mt-8 text-center text-sm text-slate-500">
                        Don&apos;t have an account?{" "}
                        <Link
                            href="/register"
                            className="font-bold text-indigo-600 transition hover:text-violet-700"
                        >
                            Create Account
                        </Link>
                    </p>

                    <div className="mt-8 flex items-center justify-center gap-2 text-xs text-slate-400">
                        <ShieldCheck className="h-4 w-4" />
                        Secure authentication
                    </div>
                </div>
            </div>
        </div>
    );
}
