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
  ShieldCheck,
  Zap,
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
    title: "Total documents",
    description: "All uploaded documents",
    icon: FileText,
    iconColor: "text-blue-600",
    iconBg: "bg-blue-50",
    accent: "bg-blue-500",
  },
  {
    key: "valid",
    title: "Valid documents",
    description: "Successfully validated",
    icon: CheckCircle2,
    iconColor: "text-emerald-600",
    iconBg: "bg-emerald-50",
    accent: "bg-emerald-500",
  },
  {
    key: "needs_review",
    title: "Needs review",
    description: "Require your attention",
    icon: AlertCircle,
    iconColor: "text-amber-600",
    iconBg: "bg-amber-50",
    accent: "bg-amber-500",
  },
  {
    key: "failed",
    title: "Failed documents",
    description: "Processing unsuccessful",
    icon: XCircle,
    iconColor: "text-rose-600",
    iconBg: "bg-rose-50",
    accent: "bg-rose-500",
  },
  {
    key: "queued",
    title: "Queued",
    description: "Waiting for processing",
    icon: Clock3,
    iconColor: "text-violet-600",
    iconBg: "bg-violet-50",
    accent: "bg-violet-500",
  },
  {
    key: "processing",
    title: "Processing",
    description: "Currently processing",
    icon: Loader2,
    iconColor: "text-cyan-600",
    iconBg: "bg-cyan-50",
    accent: "bg-cyan-500",
  },
] as const;

export default function DashboardPage() {
  const {
    data: stats,
    isLoading: statsLoading,
    isError: statsError,
    error: statsErrorMessage,
    refetch: refetchStats,
    isFetching: statsFetching,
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

  const refreshing = statsFetching || healthFetching;

  const apiStatus = healthLoading
    ? "Connecting..."
    : healthError
      ? "API Offline"
      : "API Connected";

  return (
    <div className="space-y-7 pb-10">
      {/* Dashboard heading */}
      <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.16em] text-blue-600">
            <Activity className="h-4 w-4" />
            Workspace overview
          </div>

          <h1 className="text-3xl font-bold tracking-tight text-slate-900">
            Dashboard
          </h1>

          <p className="mt-2 text-sm text-slate-500">
            Monitor your documents and track processing activity.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 shadow-sm">
            <span
              className={`h-2 w-2 rounded-full ${
                healthLoading
                  ? "animate-pulse bg-amber-400"
                  : healthError
                    ? "bg-rose-500"
                    : "bg-emerald-500"
              }`}
            />
            <span className="text-xs font-semibold text-slate-700">
              {apiStatus}
            </span>
          </div>

          <button
            type="button"
            onClick={() => {
              void Promise.all([refetchStats(), refetchHealth()]);
            }}
            disabled={refreshing}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 shadow-sm hover:border-blue-200 hover:bg-blue-50 hover:text-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <RefreshCw
              className={`h-4 w-4 ${refreshing ? "animate-spin" : ""}`}
            />
            {refreshing ? "Refreshing..." : "Refresh"}
          </button>
        </div>
      </section>

      {/* Welcome banner */}
      <section className="relative overflow-hidden rounded-2xl bg-[#14294c] p-6 text-white shadow-sm sm:p-8">
        <div className="pointer-events-none absolute -right-16 -top-28 h-72 w-72 rounded-full bg-blue-500/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-32 right-1/3 h-64 w-64 rounded-full bg-cyan-400/10 blur-3xl" />

        <div className="relative flex flex-col justify-between gap-7 sm:flex-row sm:items-center">
          <div className="max-w-xl">
            <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-blue-300/20 bg-blue-400/10 px-3 py-1.5 text-xs font-semibold text-blue-200">
              <Zap className="h-3.5 w-3.5" />
              AI-powered document intelligence
            </div>

            <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">
              Your documents,{" "}
              <span className="text-blue-300">under control.</span>
            </h2>

            <p className="mt-3 max-w-lg text-sm leading-6 text-slate-300">
              Upload business documents and let QlamAI extract information,
              classify records and validate important details automatically.
            </p>

            <div className="mt-5 flex flex-wrap items-center gap-4 text-xs font-medium text-slate-300">
              <span className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                Smart extraction
              </span>
              <span className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-blue-300" />
                Document validation
              </span>
            </div>
          </div>

          <Link
            href="/upload"
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-blue-500 px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-blue-950/30 hover:-translate-y-0.5 hover:bg-blue-400"
          >
            <Upload className="h-4 w-4" />
            Upload documents
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </section>

      {/* Statistics */}
      <section>
        <div className="mb-4 flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
          <div>
            <h2 className="text-lg font-bold text-slate-900">
              Document overview
            </h2>
            <p className="mt-1 text-sm text-slate-500">
              A real-time summary of your document activity.
            </p>
          </div>

          <span className="text-xs text-slate-400">
            Auto-refreshes every 5 seconds
          </span>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {statCards.map((card) => {
            const Icon = card.icon;
            const value = stats?.[card.key] ?? 0;

            return (
              <div
                key={card.key}
                className="group relative overflow-hidden rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm transition-all hover:-translate-y-0.5 hover:border-blue-200 hover:shadow-md"
              >
                <div
                  className={`absolute bottom-0 left-0 top-0 w-1 ${card.accent}`}
                />

                <div className="flex items-start justify-between gap-3">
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
                    className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl ${card.iconBg} ${card.iconColor}`}
                  >
                    <Icon
                      className={`h-5 w-5 ${
                        card.key === "processing" && value > 0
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
      </section>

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
      <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm">
        <div className="flex flex-col justify-between gap-3 border-b border-slate-100 p-5 sm:flex-row sm:items-center">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-rose-50 text-rose-600">
              <AlertCircle className="h-5 w-5" />
            </div>

            <div>
              <h2 className="font-bold text-slate-900">
                Recent failed documents
              </h2>
              <p className="mt-1 text-xs text-slate-500">
                Documents that need processing attention.
              </p>
            </div>
          </div>

          <span className="w-fit rounded-full border border-rose-100 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700">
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
            <p className="py-5 text-center text-sm text-slate-500">
              Failed to load recent failures.
            </p>
          ) : !stats?.recent_failures?.length ? (
            <div className="py-10 text-center">
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
                <CheckCircle2 className="h-7 w-7" />
              </div>

              <h3 className="mt-4 font-semibold text-slate-900">
                All clear!
              </h3>

              <p className="mt-1 text-sm text-slate-500">
                No failed documents at the moment.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {stats.recent_failures.map((doc) => (
                <div
                  key={doc.id}
                  className="flex flex-col gap-3 rounded-xl border border-slate-100 p-4 transition hover:border-rose-200 hover:bg-rose-50/30 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="flex min-w-0 gap-3">
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-rose-50 text-rose-600">
                      <FileText className="h-5 w-5" />
                    </div>

                    <div className="min-w-0">
                      <p className="break-all text-sm font-semibold text-slate-800">
                        {doc.filename}
                      </p>

                      <p className="mt-1 text-sm leading-5 text-slate-500">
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

                  <span className="w-fit shrink-0 rounded-full bg-rose-100 px-3 py-1.5 text-xs font-semibold text-rose-700">
                    {doc.failure_stage || "Failed"}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* System status */}
      <section className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
        <div className="mb-5 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
            <Server className="h-5 w-5" />
          </div>

          <div>
            <h2 className="font-bold text-slate-900">System status</h2>
            <p className="mt-1 text-xs text-slate-500">
              Backend connectivity and service information.
            </p>
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-4">
            <p className="text-xs font-medium text-slate-500">
              Backend API
            </p>

            <div className="mt-2 flex items-center gap-2">
              <span
                className={`h-2.5 w-2.5 rounded-full ${
                  healthLoading
                    ? "animate-pulse bg-amber-400"
                    : healthError
                      ? "bg-rose-500"
                      : "bg-emerald-500"
                }`}
              />

              <span
                className={`text-sm font-semibold ${
                  healthLoading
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
                    : "Connected"}
              </span>
            </div>
          </div>

          <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-4">
            <p className="text-xs font-medium text-slate-500">
              API version
            </p>

            <p className="mt-2 text-sm font-semibold text-slate-800">
              {health?.version || "—"}
            </p>
          </div>
        </div>

        <p className="mt-4 break-all text-xs text-slate-400">
          Endpoint:{" "}
          {process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}
          /api/health
        </p>
      </section>
    </div>
  );
}
