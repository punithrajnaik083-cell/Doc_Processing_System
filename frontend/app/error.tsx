"use client";

import { useEffect } from "react";

export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("Application error:", error);
  }, [error]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-6">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-sm">
        <div className="mb-4 text-4xl" aria-hidden="true">
          &#9888;
        </div>

        <h2 className="mb-3 text-2xl font-bold text-slate-900">
          Something went wrong
        </h2>

        <p className="mb-6 text-sm leading-6 text-slate-600">
          An unexpected error occurred while loading this page.
          Please try again.
        </p>

        <button
          onClick={() => reset()}
          className="rounded-lg bg-blue-600 px-5 py-2.5 font-medium text-white transition hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
        >
          Try again
        </button>
      </div>
    </div>
  );
}
