
"use client";

import { useState, useEffect, FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/auth-provider";
import {
    Sparkles,
    UserRound,
    Mail,
    LockKeyhole,
    ArrowRight,
    ShieldCheck,
    FileText,
    Loader2,
    CheckCircle2,
} from "lucide-react";

export default function RegisterPage() {
    const router = useRouter();
    const { register, user, loading } = useAuth();

    const [fullName, setFullName] = useState("");
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [confirmPassword, setConfirmPassword] = useState("");
    const [submitting, setSubmitting] = useState(false);
    const [error, setError] = useState("");
    const [successMessage, setSuccessMessage] = useState("");

    useEffect(() => {
        if (!loading && user) {
            router.replace("/");
        }
    }, [loading, user, router]);

    async function handleSubmit(e: FormEvent<HTMLFormElement>) {
        e.preventDefault();
        setError("");

        if (password.length < 8) {
            setError("Password must contain at least 8 characters.");
            return;
        }

        if (password !== confirmPassword) {
            setError("Passwords do not match.");
            return;
        }

        setSubmitting(true);

        try {
            const response = await register(
                email.trim(),
                password,
                fullName.trim()
            );

            setSuccessMessage(response.message);
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Registration failed. Please try again."
            );
        } finally {
            setSubmitting(false);
        }
    }
    if (successMessage) {
        return (
            <div className="flex min-h-[70vh] items-center justify-center px-4">
                <div className="w-full max-w-md rounded-2xl border border-emerald-200 bg-white p-8 text-center shadow-xl">
                    <CheckCircle2 className="mx-auto h-14 w-14 text-emerald-600" />

                    <h1 className="mt-5 text-2xl font-bold text-slate-900">
                        Check your email
                    </h1>

                    <p className="mt-3 text-sm leading-6 text-slate-600">
                        {successMessage}
                    </p>

                    <p className="mt-3 text-sm text-slate-500">
                        Verification link sent to: {email}
                    </p>

                    <Link
                        href="/login"
                        className="mt-6 inline-flex items-center justify-center rounded-xl bg-indigo-600 px-6 py-3 text-sm font-bold text-white hover:bg-indigo-700"
                    >
                        Go to Login
                    </Link>
                </div>
            </div>
        );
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
        <div className="relative flex min-h-[85vh] items-center justify-center overflow-hidden px-4 py-10">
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
                                Get started today
                            </span>

                            <h2 className="mt-7 text-4xl font-bold leading-tight">
                                Simplify your
                                <br />
                                document workflow.
                            </h2>

                            <p className="mt-5 max-w-sm text-sm leading-7 text-indigo-100">
                                Create your account and bring your business documents,
                                AI extraction, and validation into one workspace.
                            </p>
                        </div>
                    </div>

                    <div className="relative space-y-4 rounded-2xl border border-white/20 bg-white/10 p-5 backdrop-blur">
                        <div className="flex items-center gap-3">
                            <div className="rounded-xl bg-emerald-400/20 p-3">
                                <FileText className="h-6 w-6 text-emerald-200" />
                            </div>
                            <div>
                                <p className="text-sm font-semibold">
                                    Intelligent document processing
                                </p>
                                <p className="mt-1 text-xs text-indigo-100">
                                    Upload, extract, and validate
                                </p>
                            </div>
                        </div>

                        <div className="flex items-center gap-2 text-xs text-indigo-100">
                            <CheckCircle2 className="h-4 w-4 text-emerald-200" />
                            One workspace for your documents
                        </div>
                    </div>
                </div>

                <div className="p-7 sm:p-10 lg:p-12">
                    <div className="mb-7 md:hidden">
                        <div className="flex items-center gap-2 text-xl font-bold text-indigo-700">
                            <Sparkles className="h-6 w-6" />
                            QlamAI
                        </div>
                    </div>

                    <div className="mb-7">
                        <span className="text-xs font-bold uppercase tracking-[0.2em] text-indigo-600">
                            Create your account
                        </span>
                        <h1 className="mt-3 text-3xl font-bold tracking-tight text-slate-900">
                            Get started with QlamAI
                        </h1>
                        <p className="mt-3 text-sm leading-6 text-slate-500">
                            Enter your details to create your document processing workspace.
                        </p>
                    </div>

                    <form onSubmit={handleSubmit} className="space-y-4">
                        <div>
                            <label htmlFor="fullName" className="mb-2 block text-sm font-semibold text-slate-700">
                                Full name
                            </label>
                            <div className="relative">
                                <UserRound className="absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" />
                                <input
                                    id="fullName"
                                    type="text"
                                    value={fullName}
                                    onChange={(e) => setFullName(e.target.value)}
                                    placeholder="Your full name"
                                    autoComplete="name"
                                    maxLength={255}
                                    required
                                    className="w-full rounded-xl border border-slate-200 bg-slate-50 py-3 pl-11 pr-4 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-indigo-400 focus:bg-white focus:ring-4 focus:ring-indigo-100"
                                />
                            </div>
                        </div>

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
                                    maxLength={255}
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
                                    placeholder="At least 8 characters"
                                    autoComplete="new-password"
                                    minLength={8}
                                    maxLength={128}
                                    required
                                    className="w-full rounded-xl border border-slate-200 bg-slate-50 py-3 pl-11 pr-4 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-indigo-400 focus:bg-white focus:ring-4 focus:ring-indigo-100"
                                />
                            </div>
                            <p className="mt-1.5 text-xs text-slate-400">
                                Use at least 8 characters.
                            </p>
                        </div>

                        <div>
                            <label htmlFor="confirmPassword" className="mb-2 block text-sm font-semibold text-slate-700">
                                Confirm password
                            </label>
                            <div className="relative">
                                <LockKeyhole className="absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" />
                                <input
                                    id="confirmPassword"
                                    type="password"
                                    value={confirmPassword}
                                    onChange={(e) => setConfirmPassword(e.target.value)}
                                    placeholder="Re-enter your password"
                                    autoComplete="new-password"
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
                                    Creating Account...
                                </>
                            ) : (
                                <>
                                    Create Account
                                    <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" />
                                </>
                            )}
                        </button>
                    </form>

                    <p className="mt-7 text-center text-sm text-slate-500">
                        Already have an account?{" "}
                        <Link
                            href="/login"
                            className="font-bold text-indigo-600 transition hover:text-violet-700"
                        >
                            Sign In
                        </Link>
                    </p>

                    <div className="mt-7 flex items-center justify-center gap-2 text-xs text-slate-400">
                        <ShieldCheck className="h-4 w-4" />
                        Secure account registration
                    </div>
                </div>
            </div>
        </div>
    );
}
