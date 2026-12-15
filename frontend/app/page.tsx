
"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import {
  Activity,
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Clock3,
  FileText,
  Loader2,
  RefreshCw,
  Server,
  Upload,
  XCircle,
} from "lucide-react";

interface DashboardStats {
  total_documents: number;
  valid: number;
  needs_review: number;
  failed: number;
  queued: number;
  processing: number;
  recent_failures: {
    id: string;
    filename: string;
    failure_reason: string | null;
    failure_stage: string | null;
    created_at: string | null;
  }[];
}

interface HealthResponse {
  status: string;
  version: string;
}

const statCards = [
  {
    key: "total_documents",
    title: "Total Documents",
    description: "All uploaded documents",
    icon: FileText,
    color: "blue",
    gradient: "from-blue-500 to-indigo-500",
    background: "bg-blue-50",
    iconColor: "text-blue-600",
  },
  {
    key: "valid",
    title: "Valid Documents",
    description: "Successfully validated",
    icon: CheckCircle2,
    color: "emerald",
    gradient: "from-emerald-400 to-green-600",
    background: "bg-emerald-50",
    iconColor: "text-emerald-600",
  },
  {
    key: "needs_review",
    title: "Needs Review",
    description: "Require manual attention",
    icon: AlertCircle,
    color: "amber",
    gradient: "from-amber-400 to-orange-500",
    background: "bg-amber-50",
    iconColor: "text-amber-600",
  },
  {
    key: "failed",
    title: "Failed",
    description: "Processing unsuccessful",
    icon: XCircle,
    color: "rose",
    gradient: "from-rose-400 to-red-500",
    background: "bg-rose-50",
    iconColor: "text-rose-600",
  },
  {
    key: "queued",
    title: "Queued",
    description: "Waiting to process",
    icon: Clock3,
    color: "violet",
    gradient: "from-violet-400 to-purple-600",
    background: "bg-violet-50",
    iconColor: "text-violet-600",
  },
  {
    key: "processing",
    title: "Processing",
    description: "Currently processing",
    icon: Loader2,
    color: "cyan",
    gradient: "from-cyan-400 to-blue-500",
    background: "bg-cyan-50",
    iconColor: "text-cyan-600",
  },
] as const;

export default function DashboardPage() {
  const {
    data: stats,
    isLoading: statsLoading,
    isError: statsError,
    error: statsErrorMessage,
    refetch: refetchStats,
    isFetching: statsFetching
  } = useQuery<DashboardStats>({
    queryKey: ["dashboard-stats"],
    queryFn: () => apiFetch<DashboardStats>("/api/dashboard/stats"),
    refetchInterval: 5000,
  });

  const {
    data: health,
    isError: healthError,
    isLoading: healthLoading,
    refetch: refetchHealth,
    isFetching: healthFetching,
  } = useQuery<HealthResponse>({
    queryKey: ["health"],
    queryFn: () => apiFetch<HealthResponse>("/api/health"),
    refetchInterval: 5000,
  });
  return (
    <div className="min-h-full space-y-8 pb-8">
      {/* Page heading */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="mb-2 flex items-center gap-2 text-sm font-medium text-indigo-600">
            <Activity className="h-4 w-4" />
            Workspace Overview
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900">
            Dashboard
          </h1>
          <p className="mt-2 text-sm text-slate-500">
            Monitor, manage and validate your business documents.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2 rounded-full border border-slate-200 bg-white px-4 py-2 text-sm shadow-sm">
            <span
              className={`h-2.5 w-2.5 rounded-full ${healthLoading
                ? "animate-pulse bg-amber-400"
                : healthError
                  ? "bg-rose-500"
                  : "bg-emerald-500"
                }`}
            />
            <span className="font-medium text-slate-700">
              {healthLoading
                ? "Connecting..."
                : healthError
                  ? "API Offline"
                  : "API Connected"}
            </span>
          </div>

          <button
            type="button"
            onClick={() => {
              void Promise.all([
                refetchStats(),
                refetchHealth(),
              ]);
            }}
            disabled={statsFetching || healthFetching}
            className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <RefreshCw
              className={`h-4 w-4 ${statsFetching || healthFetching ? "animate-spin" : ""
                }`}
            />
            {statsFetching || healthFetching ? "Refreshing..." : "Refresh"}

          </button>
        </div>
      </div>

      {/* Welcome banner */}

      {/* Welcome banner */}
      <section className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-indigo-700 via-violet-700 to-purple-600 p-6 text-white shadow-lg shadow-indigo-200 sm:p-8">
        <div className="pointer-events-none absolute -right-12 -top-24 h-64 w-64 rounded-full bg-white/10 blur-2xl" />
        <div className="pointer-events-none absolute -bottom-28 right-1/3 h-56 w-56 rounded-full bg-cyan-300/20 blur-3xl" />

        <div className="relative z-10 flex flex-col justify-between gap-6 sm:flex-row sm:items-center">
          <div className="max-w-xl">
            <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-3 py-1 text-xs font-semibold text-indigo-100">
              <Activity className="h-3.5 w-3.5" />
              AI-powered document workspace
            </div>

            <h2 className="text-2xl font-bold sm:text-3xl">
              Welcome to QlamAI
            </h2>

            <p className="mt-2 max-w-lg text-sm leading-6 text-indigo-100">
              Simplify document processing with intelligent extraction,
              classification and automated validation.
            </p>
          </div>

          <Link
            href="/upload"
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-white px-5 py-3 text-sm font-bold text-indigo-700 shadow-md transition hover:-translate-y-0.5 hover:bg-indigo-50"
          >
            <Upload className="h-4 w-4" />
            Upload Documents
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </section>

      {/* Statistics heading */}
      <div className="flex items-end justify-between">
        <div>
          <h2 className="text-lg font-bold text-slate-900">
            Document Statistics
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Overview of your document processing activity.
          </p>
        </div>
        <span className="hidden text-xs text-slate-400 sm:block">
          Automatically updates every 5 seconds
        </span>
      </div>

      {/* Statistics cards */}
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
        {statCards.map((card) => {
          const Icon = card.icon;
          const value = stats?.[card.key] ?? 0;

          return (
            <div
              key={card.key}
              className="group relative overflow-hidden rounded-2xl border border-slate-100 bg-white p-5 shadow-sm transition duration-200 hover:-translate-y-1 hover:shadow-lg"
            >
              <div
                className={`absolute left-0 top-0 h-1 w-full bg-gradient-to-r ${card.gradient}`}
              />

              <div className="flex items-start justify-between">
                <div>
                  <p className="text-sm font-medium text-slate-500">
                    {card.title}
                  </p>
                  <div className="mt-3 text-3xl font-bold tracking-tight text-slate-900">
                    {statsLoading ? (
                      <span className="inline-block h-9 w-16 animate-pulse rounded-lg bg-slate-100" />
                    ) : statsError ? (
                      "—"
                    ) : (
                      value.toLocaleString()
                    )}
                  </div>
                  <p className="mt-2 text-xs text-slate-400">
                    {card.description}
                  </p>
                </div>

                <div
                  className={`flex h-12 w-12 items-center justify-center rounded-xl ${card.background} ${card.iconColor}`}
                >
                  <Icon
                    className={`h-6 w-6 ${card.key === "processing" && value > 0
                      ? "animate-spin"
                      : ""
                      }`}
                  />
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Statistics error */}
      {statsError && (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700"
        >
          Failed to load dashboard statistics:{" "}
          {statsErrorMessage?.message || "Unknown error"}
        </div>
      )}

      {/* Recent failures */}
      <section className="overflow-hidden rounded-2xl border border-slate-100 bg-white shadow-sm">
        <div className="flex flex-col justify-between gap-3 border-b border-slate-100 p-5 sm:flex-row sm:items-center">
          <div>
            <div className="flex items-center gap-2">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-rose-50 text-rose-600">
                <AlertCircle className="h-5 w-5" />
              </div>
              <h2 className="font-bold text-slate-900">
                Recent Failed Documents
              </h2>
            </div>
            <p className="mt-2 text-sm text-slate-500">
              Review documents that encountered processing errors.
            </p>
          </div>

          <span className="w-fit rounded-full bg-rose-50 px-3 py-1 text-xs font-semibold text-rose-600">
            {stats?.failed ?? 0} failed
          </span>
        </div>

        <div className="p-5">
          {statsLoading ? (
            <div
              className="space-y-4"
              role="status"
              aria-label="Loading failed documents"
            >
              {[1, 2, 3].map((item) => (
                <div
                  key={item}
                  className="animate-pulse space-y-3 border-b border-slate-100 pb-4"
                >
                  <div className="h-4 w-2/3 rounded bg-slate-100" />
                  <div className="h-3 w-full rounded bg-slate-100" />
                </div>
              ))}
              <span className="sr-only">Loading failed documents...</span>
            </div>
          ) : statsError ? (
            <p className="text-sm text-slate-500">
              Failed to load recent failures.
            </p>
          ) : stats?.recent_failures.length === 0 ? (
            <div className="py-10 text-center">
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-emerald-50 text-emerald-600">
                <CheckCircle2 className="h-7 w-7" />
              </div>
              <h3 className="mt-4 font-semibold text-slate-900">
                All clear!
              </h3>
              <p className="mt-1 text-sm text-slate-500">
                No failed documents. Great job!
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              {stats?.recent_failures.map((doc) => (
                <div
                  key={doc.id}
                  className="flex flex-col gap-3 rounded-xl border border-slate-100 p-4 transition hover:border-rose-200 hover:bg-rose-50/30 sm:flex-row sm:items-start sm:justify-between"
                >
                  <div className="flex min-w-0 gap-3">
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-rose-50 text-rose-600">
                      <FileText className="h-5 w-5" />
                    </div>

                    <div className="min-w-0">
                      <p className="break-all font-semibold text-slate-800">
                        {doc.filename}
                      </p>
                      <p className="mt-1 text-sm text-slate-500">
                        {doc.failure_reason ||
                          "No failure details available."}
                      </p>
                      {doc.created_at && (
                        <p className="mt-2 text-xs text-slate-400">
                          {new Date(doc.created_at).toLocaleString()}
                        </p>
                      )}
                    </div>
                  </div>

                  <span className="w-fit shrink-0 rounded-full bg-rose-100 px-3 py-1 text-xs font-semibold text-rose-700">
                    {doc.failure_stage || "Failed"}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* System status */}
      <section className="rounded-2xl border border-slate-100 bg-white p-5 shadow-sm">
        <div className="mb-4 flex items-center gap-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
            <Server className="h-5 w-5" />
          </div>
          <div>
            <h2 className="font-bold text-slate-900">System Status</h2>
            <p className="text-xs text-slate-500">
              Backend connectivity information
            </p>
          </div>
        </div>

        <div className="flex flex-col gap-3 rounded-xl bg-slate-50 p-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-3">
            <span
              className={`h-2.5 w-2.5 rounded-full ${healthLoading
                ? "animate-pulse bg-amber-400"
                : healthError
                  ? "bg-rose-500"
                  : "bg-emerald-500"
                }`}
            />
            <span className="text-sm font-semibold text-slate-700">
              Backend API
            </span>
          </div>

          <span
            className={`text-sm font-semibold ${healthLoading
              ? "text-amber-600"
              : healthError
                ? "text-rose-600"
                : "text-emerald-600"
              }`}
          >
            {healthLoading
              ? "Connecting..."
              : healthError
                ? "Unreachable"
                : `Connected · v${health?.version || "0.1.0"}`}
          </span>
        </div>

        <p className="mt-3 break-all text-xs text-slate-400">
          Endpoint:{" "}
          {process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}
          /api/health
        </p>
      </section>
    </div>
  );
}
