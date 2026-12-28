"use client";

import React, { useRef, useState } from "react";
import Link from "next/link";
import {
  Upload,
  FileText,
  CheckCircle2,
  AlertCircle,
  ArrowRight,
  FileImage,
  File,
  X,
  RefreshCw,
  Sparkles,
  FolderOpen,
  ShieldCheck,
  CloudUpload,
  Files,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { apiFetch } from "@/lib/api";

interface FileUploadItem {
  id: string;
  file: File;
  name: string;
  size: number;
  status: "idle" | "uploading" | "queued" | "failed";
  progress: number;
  errorMessage?: string;
}

interface DocumentSummary {
  id: string;
  filename: string;
  status: string;
  failure_reason?: string | null;
}

const MAX_FILE_SIZE = 20 * 1024 * 1024;
const MAX_FILES = 50;

export default function UploadPage() {
  const [batchName, setBatchName] = useState("");
  const [items, setItems] = useState<FileUploadItem[]>([]);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [isCompleted, setIsCompleted] = useState(false);
  const [notice, setNotice] = useState("");
  const fileInputRef = useRef<HTMLInputElement>(null);

  const formatFileSize = (bytes: number): string => {
    if (bytes === 0) return "0 Bytes";
    const k = 1024;
    const sizes = ["Bytes", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
  };

  const handleFilesSelected = (newFiles: FileList | File[]) => {
    const fileArray = Array.from(newFiles);
    if (!fileArray.length) return;

    const availableSlots = MAX_FILES - items.length;

    if (availableSlots <= 0) {
      setNotice(`You can select a maximum of ${MAX_FILES} files per batch.`);
      return;
    }

    const accepted: FileUploadItem[] = [];
    const rejected: string[] = [];

    fileArray.forEach((file) => {
      const extension = file.name.split(".").pop()?.toLowerCase();
      const supported = ["pdf", "jpg", "jpeg", "png"].includes(extension || "");

      if (!supported) {
        rejected.push(`${file.name}: unsupported file type`);
        return;
      }

      if (file.size > MAX_FILE_SIZE) {
        rejected.push(`${file.name}: exceeds the 20 MB limit`);
        return;
      }

      if (accepted.length >= availableSlots) {
        rejected.push(`${file.name}: batch limit of ${MAX_FILES} files reached`);
        return;
      }

      accepted.push({
        id: `${file.name}-${file.size}-${Date.now()}-${Math.random()}`,
        file,
        name: file.name,
        size: file.size,
        status: "idle",
        progress: 0,
      });
    });

    if (accepted.length) {
      setItems((prev) => [...prev, ...accepted]);
      setIsCompleted(false);
    }

    setNotice(
      rejected.length
        ? rejected.slice(0, 3).join(". ") +
            (rejected.length > 3 ? ` And ${rejected.length - 3} more issue(s).` : "")
        : ""
    );
  };

  const onDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    if (!isUploading) setIsDragging(true);
  };

  const onDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);

    if (!isUploading && e.dataTransfer.files.length > 0) {
      handleFilesSelected(e.dataTransfer.files);
    }
  };

  const uploadSingle = async (item: FileUploadItem, currentBatch: string) => {
    setItems((prev) =>
      prev.map((it) =>
        it.id === item.id ? { ...it, status: "uploading", progress: 40 } : it
      )
    );

    const formData = new FormData();
    formData.append("files", item.file);

    if (currentBatch.trim()) {
      formData.append("batch_name", currentBatch.trim());
    }

    try {
      const res = await apiFetch<DocumentSummary[]>("/api/documents", {
        method: "POST",
        body: formData,
      });

      const doc = res[0];

      if (doc && doc.status === "failed") {
        setItems((prev) =>
          prev.map((it) =>
            it.id === item.id
              ? {
                  ...it,
                  status: "failed",
                  progress: 100,
                  errorMessage: doc.failure_reason || "Intake rejected",
                }
              : it
          )
        );
      } else {
        setItems((prev) =>
          prev.map((it) =>
            it.id === item.id
              ? { ...it, status: "queued", progress: 100, errorMessage: undefined }
              : it
          )
        );
      }
    } catch (err: unknown) {
      const message =
        err instanceof Error ? err.message : "Upload failed";

      setItems((prev) =>
        prev.map((it) =>
          it.id === item.id
            ? {
                ...it,
                status: "failed",
                progress: 100,
                errorMessage: message,
              }
            : it
        )
      );
    }
  };

  const retryUpload = async (item: FileUploadItem) => {
    setIsUploading(true);
    setIsCompleted(false);
    setNotice("");

    await uploadSingle(item, batchName);

    setIsUploading(false);
    setIsCompleted(true);
  };

  const startUpload = async () => {
    const pendingItems = items.filter((it) => it.status === "idle");
    if (!pendingItems.length) return;

    setIsUploading(true);
    setIsCompleted(false);
    setNotice("");

    const chunkSize = 3;

    for (let i = 0; i < pendingItems.length; i += chunkSize) {
      const chunk = pendingItems.slice(i, i + chunkSize);
      await Promise.all(chunk.map((item) => uploadSingle(item, batchName)));
    }

    setIsUploading(false);
    setIsCompleted(true);
  };

  const removeFile = (id: string) => {
    setItems((prev) => prev.filter((it) => it.id !== id));
    setIsCompleted(false);
  };

  const completedCount = items.filter((it) => it.status === "queued").length;
  const failedCount = items.filter((it) => it.status === "failed").length;
  const readyCount = items.filter((it) => it.status === "idle").length;
  const totalSize = items.reduce((sum, item) => sum + item.size, 0);

  const getFileIcon = (name: string) => {
    const extension = name.split(".").pop()?.toLowerCase();

    if (extension === "pdf") {
      return (
        <div className="rounded-xl bg-rose-50 p-3 text-rose-600">
          <FileText className="h-5 w-5" />
        </div>
      );
    }

    if (["jpg", "jpeg", "png"].includes(extension || "")) {
      return (
        <div className="rounded-xl bg-violet-50 p-3 text-violet-600">
          <FileImage className="h-5 w-5" />
        </div>
      );
    }

    return (
      <div className="rounded-xl bg-slate-100 p-3 text-slate-600">
        <File className="h-5 w-5" />
      </div>
    );
  };

  return (
    <div className="mx-auto max-w-5xl space-y-7">
      <div className="sr-only" role="status" aria-live="polite">
        {isUploading
          ? "Uploading documents. Please wait."
          : isCompleted
            ? "Upload process completed."
            : ""}
      </div>

      {/* Heading */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-blue-100 bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-700">
            <Sparkles className="h-3.5 w-3.5" />
            AI-POWERED DOCUMENT PROCESSING
          </div>

          <h1 className="text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">
            Upload Documents
          </h1>

          <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-500 sm:text-base">
            Upload invoices, receipts, and business documents. QlamAI will
            extract information and help validate your records.
          </p>
        </div>

        <Button asChild variant="outline" className="border-slate-200 bg-white">
          <Link href="/documents">
            <Files className="mr-2 h-4 w-4" />
            View Documents
          </Link>
        </Button>
      </div>

      {/* Batch settings */}
      <Card className="overflow-hidden border-slate-200 shadow-sm">
        <CardHeader className="border-b border-slate-100 bg-white px-5 py-5 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-blue-50 p-3 text-blue-600">
              <FolderOpen className="h-5 w-5" />
            </div>
            <div>
              <CardTitle className="text-base font-bold text-slate-900">
                Batch Settings
              </CardTitle>
              <CardDescription className="mt-1">
                Keep related documents organized under one batch.
              </CardDescription>
            </div>
          </div>
        </CardHeader>

        <CardContent className="p-5 sm:p-6">
          <div className="max-w-xl">
            <label
              htmlFor="batch-name"
              className="mb-2 block text-sm font-semibold text-slate-700"
            >
              Batch Name{" "}
              <span className="font-normal text-slate-400">(optional)</span>
            </label>

            <Input
              id="batch-name"
              placeholder="e.g. December Vendor Bills"
              value={batchName}
              onChange={(e) => setBatchName(e.target.value)}
              disabled={isUploading}
              className="h-11 border-slate-200 bg-slate-50 focus-visible:bg-white focus-visible:ring-blue-500"
            />

            <p className="mt-2 text-xs text-slate-400">
              Add a name to make this group of uploads easier to identify.
            </p>
          </div>
        </CardContent>
      </Card>

      {/* Drop zone */}
      <div
        role="button"
        tabIndex={0}
        aria-label="Choose documents to upload"
        aria-disabled={isUploading}
        onKeyDown={(e) => {
          if (!isUploading && (e.key === "Enter" || e.key === " ")) {
            e.preventDefault();
            fileInputRef.current?.click();
          }
        }}
        onDragOver={onDragOver}
        onDragLeave={onDragLeave}
        onDrop={onDrop}
        onClick={() => {
          if (!isUploading) fileInputRef.current?.click();
        }}
        className={`group relative flex flex-col items-center justify-center overflow-hidden rounded-2xl border-2 border-dashed px-6 py-12 text-center transition-all duration-200 sm:py-16 ${
          isUploading
            ? "cursor-not-allowed border-slate-200 bg-slate-50 opacity-70"
            : isDragging
              ? "scale-[1.01] border-blue-500 bg-blue-50"
              : "cursor-pointer border-blue-200 bg-gradient-to-br from-blue-50/80 via-white to-slate-50 hover:border-blue-400 hover:shadow-lg hover:shadow-blue-100/60"
        }`}
      >
        <div className="pointer-events-none absolute -right-16 -top-16 h-48 w-48 rounded-full bg-blue-100/60 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-20 -left-16 h-48 w-48 rounded-full bg-slate-200/50 blur-3xl" />

        <input
          type="file"
          aria-label="Select PDF, JPG, or PNG documents"
          ref={fileInputRef}
          className="hidden"
          multiple
          accept=".pdf,.jpg,.jpeg,.png"
          disabled={isUploading || items.length >= MAX_FILES}
          onChange={(e) => {
            if (e.target.files) handleFilesSelected(e.target.files);
            e.currentTarget.value = "";
          }}
        />

        <div className="relative mb-5 rounded-2xl bg-[#14213d] p-5 text-white shadow-lg shadow-slate-300/60 transition-transform duration-200 group-hover:-translate-y-1">
          <CloudUpload className="h-9 w-9" />
        </div>

        <h2 className="relative text-xl font-bold text-slate-900">
          {isDragging ? "Drop your files here" : "Drag and drop your files"}
        </h2>

        <p className="relative mt-2 text-sm text-slate-500">
          Or click here to browse files from your computer
        </p>

        <span className="relative mt-6 inline-flex items-center rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700">
          <Upload className="mr-2 h-4 w-4" />
          Choose Files
        </span>

        <div className="relative mt-7 flex flex-wrap items-center justify-center gap-2">
          {["PDF", "JPG", "PNG"].map((type) => (
            <span
              key={type}
              className="rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs font-bold text-slate-600"
            >
              {type}
            </span>
          ))}
        </div>

        <p className="relative mt-4 text-xs text-slate-400">
          Maximum 20 MB per file <span className="mx-1">·</span> Up to 50 files
        </p>

        {items.length >= MAX_FILES && (
          <p className="relative mt-2 text-xs font-semibold text-amber-700">
            Batch limit reached. Remove a file to add another.
          </p>
        )}
      </div>

      {/* Validation notice */}
      {notice && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <p>{notice}</p>
        </div>
      )}

      {/* Upload guidance */}
      <div className="grid gap-3 sm:grid-cols-3">
        <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="rounded-xl bg-emerald-50 p-2.5 text-emerald-600">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-semibold text-slate-800">Secure Intake</p>
            <p className="text-xs text-slate-400">Validated uploads</p>
          </div>
        </div>

        <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="rounded-xl bg-blue-50 p-2.5 text-blue-600">
            <Files className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-semibold text-slate-800">Batch Upload</p>
            <p className="text-xs text-slate-400">Up to 50 files</p>
          </div>
        </div>

        <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="rounded-xl bg-violet-50 p-2.5 text-violet-600">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-semibold text-slate-800">AI Processing</p>
            <p className="text-xs text-slate-400">Extract and validate</p>
          </div>
        </div>
      </div>

      {/* Selected files */}
      {items.length > 0 && (
        <Card className="overflow-hidden border-slate-200 shadow-sm">
          <CardHeader className="border-b border-slate-100 bg-white px-5 py-5 sm:px-6">
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <CardTitle className="text-lg font-bold text-slate-900">
                  Selected Files ({items.length})
                </CardTitle>
                <CardDescription className="mt-1">
                  Review your files before sending them for processing.
                </CardDescription>

                <div className="mt-3 flex flex-wrap gap-2">
                  <Badge className="border border-blue-100 bg-blue-50 text-blue-700 hover:bg-blue-50">
                    {readyCount} Ready
                  </Badge>
                  <Badge className="border border-emerald-100 bg-emerald-50 text-emerald-700 hover:bg-emerald-50">
                    {completedCount} Queued
                  </Badge>
                  <Badge className="border border-rose-100 bg-rose-50 text-rose-700 hover:bg-rose-50">
                    {failedCount} Failed
                  </Badge>
                </div>

                <p className="mt-2 text-xs text-slate-400">
                  Total selected size: {formatFileSize(totalSize)}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {isCompleted && (
                  <Button
                    asChild
                    variant="outline"
                    className="border-blue-200 text-blue-700"
                  >
                    <Link href="/documents">
                      View Documents
                      <ArrowRight className="ml-2 h-4 w-4" />
                    </Link>
                  </Button>
                )}

                <Button
                  onClick={startUpload}
                  disabled={isUploading || readyCount === 0}
                  className="bg-blue-600 text-white shadow-sm hover:bg-blue-700"
                >
                  {isUploading ? (
                    <>
                      <RefreshCw className="mr-2 h-4 w-4 animate-spin" />
                      Uploading...
                    </>
                  ) : (
                    <>
                      <Upload className="mr-2 h-4 w-4" />
                      Start Upload ({readyCount})
                    </>
                  )}
                </Button>
              </div>
            </div>
          </CardHeader>

          <CardContent className="space-y-3 p-4 sm:p-5">
            {items.map((item) => (
              <div
                key={item.id}
                className="flex flex-col gap-4 rounded-xl border border-slate-100 bg-white p-4 transition-colors hover:border-blue-100 hover:bg-blue-50/20 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex min-w-0 items-center gap-3">
                  {getFileIcon(item.name)}

                  <div className="min-w-0">
                    <p
                      className="truncate text-sm font-semibold text-slate-800"
                      title={item.name}
                    >
                      {item.name}
                    </p>
                    <p className="mt-1 text-xs text-slate-400">
                      {formatFileSize(item.size)}
                    </p>
                    {item.status === "failed" && item.errorMessage && (
                      <p className="mt-1 max-w-md text-xs text-rose-600">
                        {item.errorMessage}
                      </p>
                    )}
                  </div>
                </div>

                <div className="flex shrink-0 flex-wrap items-center gap-3">
                  {item.status === "uploading" && (
                    <div className="h-2 w-24 overflow-hidden rounded-full bg-slate-100 sm:w-32">
                      <div
                        className="h-full rounded-full bg-blue-600 transition-all duration-300"
                        style={{ width: `${item.progress}%` }}
                      />
                    </div>
                  )}

                  {item.status === "idle" && (
                    <Badge className="border border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-50">
                      Ready
                    </Badge>
                  )}

                  {item.status === "uploading" && (
                    <Badge className="border border-blue-100 bg-blue-50 text-blue-700 hover:bg-blue-50">
                      Uploading...
                    </Badge>
                  )}

                  {item.status === "queued" && (
                    <Badge className="border border-emerald-100 bg-emerald-50 text-emerald-700 hover:bg-emerald-50">
                      <CheckCircle2 className="mr-1 h-3 w-3" />
                      Queued
                    </Badge>
                  )}

                  {item.status === "failed" && (
                    <Badge className="border border-rose-100 bg-rose-50 text-rose-700 hover:bg-rose-50">
                      <AlertCircle className="mr-1 h-3 w-3" />
                      Failed
                    </Badge>
                  )}

                  {item.status === "failed" && !isUploading && (
                    <Button
                      variant="outline"
                      size="sm"
                      aria-label={`Retry upload for ${item.name}`}
                      onClick={() => retryUpload(item)}
                    >
                      <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
                      Retry
                    </Button>
                  )}

                  {item.status === "idle" && !isUploading && (
                    <Button
                      variant="ghost"
                      size="sm"
                      aria-label={`Remove ${item.name}`}
                      onClick={() => removeFile(item.id)}
                      className="text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                    >
                      <X className="mr-1 h-4 w-4" />
                      Remove
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* Completion message */}
      {isCompleted && (
        <div className="flex items-start gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-5">
          <div className="rounded-xl bg-white p-2 text-emerald-600 shadow-sm">
            <CheckCircle2 className="h-5 w-5" />
          </div>
          <div>
            <p className="font-semibold text-emerald-800">
              Upload process completed
            </p>
            <p className="mt-1 text-sm text-emerald-700">
              {completedCount} file(s) queued successfully and {failedCount} file(s)
              failed. You can retry failed files or view your documents.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
