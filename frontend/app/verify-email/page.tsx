"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { apiFetch } from "@/lib/api";
import { CheckCircle2, XCircle, Loader2 } from "lucide-react";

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
        <div className="flex min-h-[75vh] items-center justify-center px-4">
            <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-xl">

                {status === "loading" && (
                    <>
                        <Loader2 className="mx-auto h-14 w-14 animate-spin text-indigo-600" />
                        <h1 className="mt-5 text-2xl font-bold text-slate-900">
                            Verifying your email
                        </h1>
                        <p className="mt-3 text-sm text-slate-500">
                            Please wait while we verify your email address.
                        </p>
                    </>
                )}

                {status === "success" && (
                    <>
                        <CheckCircle2 className="mx-auto h-14 w-14 text-emerald-600" />
                        <h1 className="mt-5 text-2xl font-bold text-slate-900">
                            Email verified!
                        </h1>
                        <p className="mt-3 text-sm text-slate-600">
                            {message}
                        </p>
                        <Link
                            href="/login"
                            className="mt-6 inline-flex rounded-xl bg-indigo-600 px-6 py-3 text-sm font-bold text-white hover:bg-indigo-700"
                        >
                            Go to Login
                        </Link>
                    </>
                )}

                {status === "error" && (
                    <>
                        <XCircle className="mx-auto h-14 w-14 text-rose-600" />
                        <h1 className="mt-5 text-2xl font-bold text-slate-900">
                            Verification failed
                        </h1>
                        <p className="mt-3 text-sm text-slate-600">
                            {message}
                        </p>
                        <Link
                            href="/register"
                            className="mt-6 inline-flex rounded-xl bg-indigo-600 px-6 py-3 text-sm font-bold text-white hover:bg-indigo-700"
                        >
                            Back to Registration
                        </Link>
                    </>
                )}
            </div>
        </div>
    );
}