
"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  FileText,
  Upload,
  RefreshCw,
  AlertCircle,
  Download,
  CheckCircle2,
  Clock3,
  AlertTriangle,
  XCircle,
  ArrowUpRight,
  Search,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { apiFetch, getAccessToken } from "@/lib/api";

interface DocumentSummary {
  id: string;
  filename: string;
  status: "queued" | "processing" | "valid" | "needs_review" | "failed";
  doc_type?: string | null;
  vendor_name?: string | null;
  doc_no?: string | null;
  doc_date?: string | null;
  total?: string | null;
  error_count: number;
  warning_count: number;
  created_at: string;
  failure_reason?: string | null;
}

interface DocumentListResponse {
  items: DocumentSummary[];
  total: number;
}

export default function DocumentsPage() {
  const { data, isLoading, isError, error, refetch, isFetching } =
    useQuery<DocumentListResponse>({
      queryKey: ["documents"],
      queryFn: () => apiFetch<DocumentListResponse>("/api/documents?limit=50&offset=0"),
      refetchInterval: (query) => {
        const docs = query.state.data?.items;
        const hasActive = docs?.some(
          (d) => d.status === "queued" || d.status === "processing"
        );
        return hasActive ? 3000 : 30000;
      },
    });

  const documents = data?.items ?? [];
  const [exporting, setExporting] = React.useState<"csv" | "excel" | null>(null);

  const handleExport = async (format: "csv" | "excel") => {
    try {
      setExporting(format);

      const token = getAccessToken();

      if (!token) {
        throw new Error("Please log in again to export documents.");
      }

      const API_BASE_URL =
        process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

      const response = await fetch(
        `${API_BASE_URL}/api/export/${format}`,
        {
          method: "GET",
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      );

      if (!response.ok) {
        let message = `Export failed (${response.status})`;

        try {
          const errorData = await response.json();
          if (typeof errorData?.detail === "string") {
            message = errorData.detail;
          }
        } catch {
          // Keep the default error message.
        }

        throw new Error(message);
      }

      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");

      link.href = url;
      link.download =
        format === "csv"
          ? "qlamai_documents.csv"
          : "qlamai_documents.xlsx";

      document.body.appendChild(link);
      link.click();
      link.remove();

      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      alert(
        error instanceof Error
          ? error.message
          : "Unable to export documents."
      );
    } finally {
      setExporting(null);
    }
  };

  const counts = {
    total: data?.total ?? 0,
    valid: documents.filter((d) => d.status === "valid").length,
    processing: documents.filter(
      (d) => d.status === "queued" || d.status === "processing"
    ).length,
    review: documents.filter((d) => d.status === "needs_review").length,
    failed: documents.filter((d) => d.status === "failed").length,
  };

  const getStatusBadge = (status: string, failureReason?: string | null) => {
    switch (status) {
      case "queued":
        return (
          <Badge className="border border-blue-200 bg-blue-50 text-blue-700 hover:bg-blue-100">
            <Clock3 className="mr-1 h-3 w-3" />
            Queued
          </Badge>
        );
      case "processing":
        return (
          <Badge className="border border-violet-200 bg-violet-50 text-violet-700 hover:bg-violet-100">
            <RefreshCw className="mr-1 h-3 w-3 animate-spin" />
            Processing
          </Badge>
        );
      case "valid":
        return (
          <Badge className="border border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100">
            <CheckCircle2 className="mr-1 h-3 w-3" />
            Valid
          </Badge>
        );
      case "needs_review":
        return (
          <Badge className="border border-amber-200 bg-amber-50 text-amber-700 hover:bg-amber-100">
            <AlertTriangle className="mr-1 h-3 w-3" />
            Needs review
          </Badge>
        );
      case "failed":
        return (
          <Badge
            variant="destructive"
            title={failureReason || ""}
            className="border border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-100"
          >
            <XCircle className="mr-1 h-3 w-3" />
            Failed
          </Badge>
        );
      default:
        return <Badge variant="secondary">{status}</Badge>;
    }
  };

  const formatDate = (isoString: string) => {
    try {
      const d = new Date(isoString);
      return d.toLocaleString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return isoString;
    }
  };

  const formatAmount = (value?: string | null) => {
    if (value == null || value === "") return "—";

    const amount = Number(value);
    if (!Number.isFinite(amount)) return value;

    return amount.toLocaleString("en-IN", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  };

  return (
    <div className="space-y-8">
      {/* Page heading */}
      <div className="flex flex-col gap-5 xl:flex-row xl:items-center xl:justify-between">
        <div>
          <div className="mb-2 flex items-center gap-2 text-sm font-medium text-indigo-600">
            <FileText className="h-4 w-4" />
            Document Management
          </div>

          <h1 className="text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">
            All Documents
          </h1>

          <p className="mt-2 text-sm text-slate-500 sm:text-base">
            Manage, monitor, and review your processed business documents.
          </p>
        </div>

        <Button
          variant="outline"
          size="sm"
          className="bg-white"
          onClick={() => handleExport("csv")}
          disabled={exporting !== null}
        >
          <Download className="mr-2 h-4 w-4" />
          {exporting === "csv" ? "Exporting..." : "Export CSV"}
        </Button>

        <Button
          variant="outline"
          size="sm"
          className="bg-white"
          onClick={() => handleExport("excel")}
          disabled={exporting !== null}
        >
          <Download className="mr-2 h-4 w-4" />
          {exporting === "excel" ? "Exporting..." : "Export Excel"}
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={() => refetch()}
          disabled={isFetching}
          className="bg-white"
          aria-label="Refresh documents"
        >
          <RefreshCw className={`mr-2 h-4 w-4 ${isFetching ? "animate-spin" : ""}`} />
          Refresh
        </Button>

        <Button
          asChild
          size="sm"
          className="bg-gradient-to-r from-indigo-600 to-violet-600 text-white shadow-md shadow-indigo-200 hover:from-indigo-700 hover:to-violet-700"
        >
          <Link href="/upload">
            <Upload className="mr-2 h-4 w-4" />
            Upload Files
          </Link>
        </Button>
      </div>


      {/* Statistics */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <Card className="overflow-hidden border-0 bg-gradient-to-br from-indigo-500 to-violet-600 text-white shadow-lg shadow-indigo-200/50">
          <CardContent className="flex items-center justify-between p-5">
            <div>
              <p className="text-sm font-medium text-indigo-100">Total Documents</p>
              <p className="mt-2 text-3xl font-bold">{counts.total}</p>
              <p className="mt-1 text-xs text-indigo-100">Uploaded documents</p>
            </div>
            <div className="rounded-2xl bg-white/15 p-3">
              <FileText className="h-7 w-7" />
            </div>
          </CardContent>
        </Card>

        <Card className="border-emerald-100 bg-gradient-to-br from-white to-emerald-50 shadow-sm">
          <CardContent className="flex items-center justify-between p-5">
            <div>
              <p className="text-sm font-medium text-emerald-700">Valid</p>
              <p className="mt-2 text-3xl font-bold text-slate-900">{counts.valid}</p>
              <p className="mt-1 text-xs text-slate-500">Successfully processed</p>
            </div>
            <div className="rounded-2xl bg-emerald-100 p-3 text-emerald-600">
              <CheckCircle2 className="h-7 w-7" />
            </div>
          </CardContent>
        </Card>

        <Card className="border-blue-100 bg-gradient-to-br from-white to-blue-50 shadow-sm">
          <CardContent className="flex items-center justify-between p-5">
            <div>
              <p className="text-sm font-medium text-blue-700">In Progress</p>
              <p className="mt-2 text-3xl font-bold text-slate-900">{counts.processing}</p>
              <p className="mt-1 text-xs text-slate-500">Queued or processing</p>
            </div>
            <div className="rounded-2xl bg-blue-100 p-3 text-blue-600">
              <Clock3 className="h-7 w-7" />
            </div>
          </CardContent>
        </Card>

        <Card className="border-amber-100 bg-gradient-to-br from-white to-amber-50 shadow-sm">
          <CardContent className="flex items-center justify-between p-5">
            <div>
              <p className="text-sm font-medium text-amber-700">Needs Review</p>
              <p className="mt-2 text-3xl font-bold text-slate-900">{counts.review}</p>
              <p className="mt-1 text-xs text-slate-500">Requires attention</p>
            </div>
            <div className="rounded-2xl bg-amber-100 p-3 text-amber-600">
              <AlertTriangle className="h-7 w-7" />
            </div>
          </CardContent>
        </Card>

        <Card className="border-rose-100 bg-gradient-to-br from-white to-rose-50 shadow-sm">
          <CardContent className="flex items-center justify-between p-5">
            <div>
              <p className="text-sm font-medium text-rose-700">Failed</p>
              <p className="mt-2 text-3xl font-bold text-slate-900">{counts.failed}</p>
              <p className="mt-1 text-xs text-slate-500">Processing failures</p>
            </div>
            <div className="rounded-2xl bg-rose-100 p-3 text-rose-600">
              <XCircle className="h-7 w-7" />
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Documents table */}
      <Card className="overflow-hidden border-slate-200 shadow-sm">
        <CardHeader className="border-b border-slate-100 bg-white px-6 py-5">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="text-lg font-bold text-slate-900">
                Document Library
              </CardTitle>
              <CardDescription className="mt-1">
                {data?.total ?? 0} documents · Automatically refreshes while processing.
              </CardDescription>
            </div>

            <div className="flex items-center gap-2 text-xs text-slate-500">
              <span className={`h-2 w-2 rounded-full ${isFetching ? "animate-pulse bg-indigo-500" : "bg-emerald-500"}`} />
              {isFetching ? "Updating..." : "Live updates enabled"}
            </div>
          </div>
        </CardHeader>

        <CardContent className="p-0">
          {isLoading ? (
            <div className="space-y-3 p-6" role="status" aria-label="Loading documents">
              <p className="text-sm text-slate-500">Loading your documents...</p>
              {Array.from({ length: 5 }).map((_, i) => (
                <div key={i} className="flex animate-pulse items-center gap-4 rounded-xl border border-slate-100 p-4">
                  <div className="h-10 w-10 shrink-0 rounded-xl bg-slate-200" />
                  <div className="flex-1 space-y-2">
                    <div className="h-4 w-3/4 rounded bg-slate-200" />
                    <div className="h-3 w-1/2 rounded bg-slate-100" />
                  </div>
                  <div className="hidden h-6 w-20 rounded-full bg-slate-200 sm:block" />
                </div>
              ))}
              <span className="sr-only">Please wait while documents load.</span>
            </div>
          ) : isError ? (
            <div className="flex flex-col items-center gap-3 px-6 py-16 text-center">
              <div className="rounded-2xl bg-rose-50 p-4 text-rose-600">
                <AlertCircle className="h-8 w-8" />
              </div>
              <p className="font-semibold text-slate-900">Failed to load documents</p>
              <p className="max-w-md text-sm text-slate-500">
                {(error as Error)?.message || "Ensure your FastAPI backend is running on port 8000."}
              </p>
              <Button variant="outline" size="sm" onClick={() => refetch()}>
                Try Again
              </Button>
            </div>
          ) : !documents.length ? (
            <div className="flex flex-col items-center px-6 py-16 text-center">
              <div className="mb-4 rounded-2xl bg-indigo-50 p-5 text-indigo-600">
                <FileText className="h-10 w-10" />
              </div>
              <p className="font-semibold text-slate-900">No documents yet</p>
              <p className="mt-1 mb-5 text-sm text-slate-500">
                Upload your first business document to start processing.
              </p>
              <Button asChild className="bg-indigo-600 hover:bg-indigo-700">
                <Link href="/upload">
                  <Upload className="mr-2 h-4 w-4" />
                  Upload your first document
                </Link>
              </Button>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow className="border-slate-100 bg-slate-50/80 hover:bg-slate-50/80">
                    <TableHead className="px-6 py-4 font-semibold text-slate-600">File Name</TableHead>
                    <TableHead className="font-semibold text-slate-600">Status</TableHead>
                    <TableHead className="font-semibold text-slate-600">Vendor</TableHead>
                    <TableHead className="font-semibold text-slate-600">Document No.</TableHead>
                    <TableHead className="text-right font-semibold text-slate-600">Total</TableHead>
                    <TableHead className="font-semibold text-slate-600">Reason / Notes</TableHead>
                    <TableHead className="whitespace-nowrap text-right font-semibold text-slate-600">Created Time</TableHead>
                  </TableRow>
                </TableHeader>

                <TableBody>
                  {documents.map((doc) => (
                    <TableRow key={doc.id} className="border-slate-100 transition-colors hover:bg-indigo-50/40">
                      <TableCell className="px-6 py-4">
                        <div className="flex min-w-[190px] items-center gap-3">
                          <div className="rounded-xl bg-indigo-50 p-2 text-indigo-600">
                            <FileText className="h-4 w-4" />
                          </div>
                          <div className="min-w-0">
                            <Link
                              href={`/documents/${doc.id}`}
                              className="block max-w-xs truncate font-semibold text-slate-800 transition-colors hover:text-indigo-600"
                              title={doc.filename}
                            >
                              {doc.filename}
                            </Link>
                            <p className="mt-1 text-xs text-slate-400">
                              {doc.doc_type || "Business document"}
                            </p>
                          </div>
                          <ArrowUpRight className="h-4 w-4 shrink-0 text-slate-300" />
                        </div>
                      </TableCell>

                      <TableCell>{getStatusBadge(doc.status, doc.failure_reason)}</TableCell>

                      <TableCell className="max-w-[180px] truncate text-sm text-slate-600">
                        {doc.vendor_name || "—"}
                      </TableCell>

                      <TableCell className="text-sm text-slate-600">
                        {doc.doc_no || "—"}
                      </TableCell>

                      <TableCell className="whitespace-nowrap text-right font-semibold tabular-nums text-slate-800">
                        {formatAmount(doc.total)}
                      </TableCell>

                      <TableCell className="max-w-[220px] truncate text-xs text-slate-500" title={doc.failure_reason || ""}>
                        {doc.failure_reason || "—"}
                      </TableCell>

                      <TableCell className="whitespace-nowrap px-6 text-right text-xs text-slate-500">
                        {formatDate(doc.created_at)}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          )}
        </CardContent>
      </Card>
    </div >
  );
}
