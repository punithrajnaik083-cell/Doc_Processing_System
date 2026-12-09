"use client";

import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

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

export default function DashboardPage() {
  const {
    data: stats,
    isLoading: statsLoading,
    isError: statsError,
    error: statsErrorMessage,
  } = useQuery<DashboardStats>({
    queryKey: ["dashboard-stats"],
    queryFn: () => apiFetch<DashboardStats>("/api/dashboard/stats"),
    refetchInterval: 5000,
  });

  const {
    data: health,
    isError: healthError,
    isLoading: healthLoading,
  } = useQuery<HealthResponse>({
    queryKey: ["health"],
    queryFn: () => apiFetch<HealthResponse>("/api/health"),
    refetchInterval: 5000,
  });

  const cards = [
    {
      title: "Total Documents",
      value: stats?.total_documents,
      description: "All uploaded documents",
    },
    {
      title: "Valid",
      value: stats?.valid,
      description: "Successfully validated",
    },
    {
      title: "Needs Review",
      value: stats?.needs_review,
      description: "Require manual attention",
    },
    {
      title: "Failed",
      value: stats?.failed,
      description: "Processing failed",
    },
    {
      title: "Queued",
      value: stats?.queued,
      description: "Waiting to process",
    },
    {
      title: "Processing",
      value: stats?.processing,
      description: "Currently processing",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Dashboard</h1>
          <p className="text-sm text-muted-foreground mt-1">
            Monitor and process documents with automatic validation.
          </p>
        </div>

        <div>
          {healthLoading ? (
            <Badge variant="outline">Checking API...</Badge>
          ) : healthError ? (
            <Badge variant="destructive">API not reachable</Badge>
          ) : (
            <Badge className="bg-emerald-600 text-white">
              API connected
            </Badge>
          )}
        </div>
      </div>


      {/* Statistics */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {statsLoading ? (
          Array.from({ length: 6 }).map((_, i) => (
            <Card key={i} className="animate-pulse">
              <CardHeader className="pb-2">
                <div className="h-4 w-28 rounded bg-slate-200 dark:bg-slate-700" />
              </CardHeader>
              <CardContent>
                <div className="h-9 w-20 rounded bg-slate-200 dark:bg-slate-700" />
                <div className="h-3 w-36 rounded bg-slate-200 dark:bg-slate-700 mt-2" />
              </CardContent>
            </Card>
          ))
        ) : (
          cards.map((card) => (
            <Card key={card.title}>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-medium text-muted-foreground">
                  {card.title}
                </CardTitle>
              </CardHeader>

              <CardContent>
                <div className="text-3xl font-bold">
                  {statsError ? "—" : card.value ?? 0}
                </div>

                <p className="text-xs text-muted-foreground mt-1">
                  {card.description}
                </p>
              </CardContent>
            </Card>
          ))
        )}
      </div>


      {/* Statistics error */}
      {statsError && (
        <Card>
          <CardContent className="pt-6">
            <p className="text-sm text-red-600" role="alert">
              Failed to load dashboard statistics:{" "}
              {statsErrorMessage?.message || "Unknown error"}
            </p>
          </CardContent>
        </Card>
      )}

      {/* Recent failures */}
      <Card>
        <CardHeader>
          <CardTitle>Recent Failed Documents</CardTitle>
          <p className="text-sm text-muted-foreground">
            Documents that encountered processing errors.
          </p>
        </CardHeader>

        <CardContent>
          {statsLoading ? (
            <div className="space-y-4 animate-pulse" role="status" aria-label="Loading failed documents">
              {Array.from({ length: 3 }).map((_, i) => (
                <div key={i} className="space-y-3 border-b pb-4">
                  <div className="h-4 w-2/3 rounded bg-slate-200 dark:bg-slate-700" />
                  <div className="h-3 w-full rounded bg-slate-200 dark:bg-slate-700" />
                  <div className="h-3 w-1/3 rounded bg-slate-200 dark:bg-slate-700" />
                </div>
              ))}
              <span className="sr-only">Loading failed documents...</span>
            </div>
          ) : statsError ? (
            <p className="text-sm text-muted-foreground">
              Failed to load recent failures.
            </p>
          ) : stats?.recent_failures.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No failed documents. Great job!
            </p>
          ) : (
            <div className="space-y-4">
              {stats?.recent_failures.map((doc) => (
                <div
                  key={doc.id}
                  className="border-b last:border-b-0 pb-4 last:pb-0 space-y-2"
                >
                  <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                    <p className="font-medium break-all">
                      {doc.filename}
                    </p>

                    <Badge variant="destructive">
                      {doc.failure_stage || "Failed"}
                    </Badge>
                  </div>

                  <p className="text-sm text-muted-foreground">
                    {doc.failure_reason || "No failure details available."}
                  </p>

                  {doc.created_at && (
                    <p className="text-xs text-muted-foreground">
                      {new Date(doc.created_at).toLocaleString()}
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* System status */}
      <Card>
        <CardHeader>
          <CardTitle>System Status</CardTitle>
        </CardHeader>

        <CardContent>
          <div className="space-y-2 text-sm">
            <div className="flex items-center gap-2">
              <span className="font-medium">Backend API:</span>

              {healthLoading ? (
                <span className="text-muted-foreground">
                  Connecting...
                </span>
              ) : healthError ? (
                <span className="font-semibold text-red-600">
                  Unreachable
                </span>
              ) : (
                <span className="font-semibold text-emerald-700">
                  Connected (v{health?.version || "0.1.0"})
                </span>
              )}
            </div>

            <p className="text-xs text-muted-foreground">
              Connected endpoint:{" "}
              {process.env.NEXT_PUBLIC_API_URL ||
                "http://localhost:8000"}
              /api/health
            </p>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}