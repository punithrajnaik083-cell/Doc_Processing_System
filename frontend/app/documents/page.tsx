"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { FileText, Upload, RefreshCw, AlertCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { apiFetch } from "@/lib/api";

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
  const { data, isLoading, isError, error, refetch, isFetching } = useQuery<DocumentListResponse>({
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

  const getStatusBadge = (status: string, failureReason?: string | null) => {
    switch (status) {
      case "queued":
        return (
          <Badge className="bg-blue-600 hover:bg-blue-700 text-white font-medium">
            Queued
          </Badge>
        );
      case "processing":
        return (
          <Badge className="bg-blue-500 hover:bg-blue-600 text-white font-medium animate-pulse">
            Processing
          </Badge>
        );
      case "valid":
        return (
          <Badge className="bg-emerald-600 hover:bg-emerald-700 text-white font-medium">
            Valid
          </Badge>
        );
      case "needs_review":
        return (
          <Badge className="bg-amber-500 hover:bg-amber-600 text-white font-medium">
            Needs review
          </Badge>
        );
      case "failed":
        return (
          <Badge variant="destructive" className="font-medium" title={failureReason || ""}>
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

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Documents</h1>
          <p className="text-sm text-muted-foreground mt-1">
            View, track, and inspect all processed and queued invoices and receipts.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Button
            variant="outline"
            size="sm"
            onClick={() => refetch()}
            disabled={isFetching}
            className="flex items-center gap-1.5"
          >
            <RefreshCw className={`h-4 w-4 ${isFetching ? "animate-spin" : ""}`} />
            Refresh
          </Button>
          <Button asChild size="sm">
            <Link href="/upload" className="flex items-center gap-1.5">
              <Upload className="h-4 w-4" />
              Upload Files
            </Link>
          </Button>
        </div>
      </div>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle>All Uploaded Documents</CardTitle>
          <CardDescription>
            Live list auto-refreshes every 3 seconds while jobs are in queue or processing.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <div className="py-16 text-center text-muted-foreground">
              <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-primary mb-3" />
              <p>Loading documents...</p>
            </div>
          ) : isError ? (
            <div className="py-12 text-center text-destructive flex flex-col items-center gap-2">
              <AlertCircle className="h-8 w-8" />
              <p className="font-semibold">Failed to load documents</p>
              <p className="text-xs text-muted-foreground max-w-md">
                {(error as Error)?.message || "Ensure your FastAPI backend is running on port 8000."}
              </p>
              <Button variant="outline" size="sm" onClick={() => refetch()} className="mt-2">
                Retry
              </Button>
            </div>
          ) : !data?.items.length ? (
            <div className="py-16 text-center text-muted-foreground">
              <FileText className="h-10 w-10 mx-auto text-slate-400 mb-3" />
              <p className="font-medium text-slate-800 dark:text-slate-200">No documents yet</p>
              <p className="text-sm mt-1 mb-4">Upload business documents to start processing.</p>
              <Button asChild>
                <Link href="/upload">Upload your first document</Link>
              </Button>
            </div>
          ) : (
            <div className="border rounded-lg overflow-hidden">
              <Table>
                <TableHeader>
                  <TableRow className="bg-slate-50/50 dark:bg-slate-900/50">
                    <TableHead>File Name</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Reason / Notes</TableHead>
                    <TableHead className="text-right">Created Time</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.items.map((doc) => (
                    <TableRow key={doc.id} className="hover:bg-slate-50 dark:hover:bg-slate-900/40">
                      <TableCell className="font-medium">
                        <div className="flex items-center gap-2.5">
                          <FileText className="h-4 w-4 text-muted-foreground shrink-0" />
                          <span className="truncate max-w-xs sm:max-w-md" title={doc.filename}>
                            {doc.filename}
                          </span>
                        </div>
                      </TableCell>
                      <TableCell>{getStatusBadge(doc.status, doc.failure_reason)}</TableCell>
                      <TableCell className="text-xs text-muted-foreground max-w-xs truncate">
                        {doc.failure_reason || "—"}
                      </TableCell>
                      <TableCell className="text-right text-xs text-muted-foreground">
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
    </div>
  );
}
