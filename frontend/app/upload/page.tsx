"use client";

import React, { useState, useRef } from "react";
import Link from "next/link";
import { Upload, FileText, CheckCircle2, AlertCircle, ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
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

export default function UploadPage() {
  const [batchName, setBatchName] = useState("");
  const [items, setItems] = useState<FileUploadItem[]>([]);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [isCompleted, setIsCompleted] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const formatFileSize = (bytes: number): string => {
    if (bytes === 0) return "0 Bytes";
    const k = 1024;
    const sizes = ["Bytes", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + " " + sizes[i];
  };

  const handleFilesSelected = (newFiles: FileList | File[]) => {
    const fileArray = Array.from(newFiles);
    if (!fileArray.length) return;

    const newItems: FileUploadItem[] = fileArray.map((file) => ({
      id: `${file.name}-${file.size}-${Date.now()}-${Math.random()}`,
      file,
      name: file.name,
      size: file.size,
      status: "idle",
      progress: 0,
    }));

    setItems((prev) => [...prev, ...newItems]);
    setIsCompleted(false);
  };

  const onDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const onDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFilesSelected(e.dataTransfer.files);
    }
  };

  const uploadSingle = async (item: FileUploadItem, currentBatch: string) => {
    setItems((prev) =>
      prev.map((it) => (it.id === item.id ? { ...it, status: "uploading", progress: 40 } : it))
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
            it.id === item.id ? { ...it, status: "queued", progress: 100 } : it
          )
        );
      }
    } catch (err: any) {
      setItems((prev) =>
        prev.map((it) =>
          it.id === item.id
            ? {
              ...it,
              status: "failed",
              progress: 100,
              errorMessage: err.message || "Upload failed",
            }
            : it
        )
      );
    }
  };

  const retryUpload = async (item: FileUploadItem) => {
    setIsUploading(true);
    setIsCompleted(false);

    await uploadSingle(item, batchName);

    setIsUploading(false);
    setIsCompleted(true);
  };

  const startUpload = async () => {
    const pendingItems = items.filter((it) => it.status === "idle");
    if (!pendingItems.length) return;

    setIsUploading(true);

    // Upload 3 files at a time concurrently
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
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="sr-only" role="status" aria-live="polite">
        {isUploading
          ? "Uploading documents. Please wait."
          : isCompleted
            ? "Upload process completed."
            : ""}
      </div>
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Upload Documents</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Upload PDF, JPG, or PNG business invoices and receipts.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Batch Settings</CardTitle>
          <CardDescription>
            Optionally group these files into a named batch.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="max-w-md">
            <label
              htmlFor="batch-name"
              className="text-sm font-medium mb-1.5 block"
            >
              Batch Name (optional)
            </label>
            <Input
              id="batch-name"
              placeholder="e.g. November Vendor Bills"
              value={batchName}
              onChange={(e) => setBatchName(e.target.value)}
              disabled={isUploading}
            />
          </div>
        </CardContent>
      </Card>

      {/* Drag & Drop Zone */}
      <div

        role="button"
        tabIndex={0}
        aria-label="Choose documents to upload"
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            fileInputRef.current?.click();
          }
        }}
        onDragOver={onDragOver}
        onDragLeave={onDragLeave}
        onDrop={onDrop}
        onClick={() => fileInputRef.current?.click()}
        className={`border-2 border-dashed rounded-xl p-10 text-center cursor-pointer transition-colors duration-200 flex flex-col items-center justify-center gap-3 ${isDragging
          ? "border-primary bg-primary/5"
          : "border-slate-300 dark:border-slate-700 hover:border-slate-400 bg-slate-50/50 dark:bg-slate-900/30"
          }`}
      >
        <input
          type="file"
          aria-label="Select PDF, JPG, or PNG documents"
          ref={fileInputRef}
          className="hidden"
          multiple
          accept=".pdf,.jpg,.jpeg,.png"
          onChange={(e) => {
            if (e.target.files) handleFilesSelected(e.target.files);
          }}
        />
        <div className="p-3 bg-white dark:bg-slate-800 rounded-full shadow-sm border">
          <Upload className="h-6 w-6 text-primary" />
        </div>
        <div>
          <p className="font-semibold text-base">Click to upload or drag and drop</p>
          <p className="text-xs text-muted-foreground mt-1">
            Accepts PDF, JPG, and PNG files up to 20 MB each (up to 50 files)
          </p>
        </div>
      </div>

      {/* Selected Files List */}
      {items.length > 0 && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-4">
            <div>
              <CardTitle>Selected Files ({items.length})</CardTitle>
              <CardDescription>
                Files to be uploaded and validated by intake rules
              </CardDescription>
            </div>
            <div className="flex items-center gap-3">
              {isCompleted && (
                <Button asChild variant="outline">
                  <Link href="/documents" className="flex items-center gap-2">
                    View documents <ArrowRight className="h-4 w-4" />
                  </Link>
                </Button>
              )}
              <Button
                onClick={startUpload}
                disabled={isUploading || !items.some((it) => it.status === "idle")}
              >
                {isUploading ? "Uploading 3 at a time..." : "Start Upload"}
              </Button>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            {items.map((item) => (
              <div
                key={item.id}
                className="flex flex-col sm:flex-row sm:items-center justify-between p-3.5 rounded-lg border bg-card text-card-foreground gap-3"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <FileText className="h-5 w-5 text-muted-foreground shrink-0" />
                  <div className="min-w-0">
                    <p className="text-sm font-medium truncate">{item.name}</p>
                    <p className="text-xs text-muted-foreground">
                      {formatFileSize(item.size)}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-3 shrink-0">
                  {/* Progress bar when uploading */}
                  {item.status === "uploading" && (
                    <div className="w-24 sm:w-32 bg-slate-200 dark:bg-slate-700 rounded-full h-2 overflow-hidden">
                      <div
                        className="bg-primary h-2 rounded-full transition-all duration-300"
                        style={{ width: `${item.progress}%` }}
                      />
                    </div>
                  )}

                  {/* Status Badges */}
                  {item.status === "idle" && (
                    <Badge variant="outline" className="text-slate-500">
                      Ready
                    </Badge>
                  )}
                  {item.status === "uploading" && (
                    <Badge className="bg-blue-600 text-white">
                      Uploading...
                    </Badge>
                  )}
                  {item.status === "queued" && (
                    <Badge className="bg-blue-500 hover:bg-blue-600 text-white flex items-center gap-1">
                      <CheckCircle2 className="h-3 w-3" /> Queued
                    </Badge>
                  )}
                  {item.status === "failed" && (
                    <Badge variant="destructive" className="flex items-center gap-1">
                      <AlertCircle className="h-3 w-3" /> Failed: {item.errorMessage}
                    </Badge>
                  )}
                  {item.status === "failed" && !isUploading && (
                    <Button
                      variant="outline"
                      size="sm"
                      aria-label={`Retry upload for ${item.name}`}
                      onClick={() => retryUpload(item)}
                    >
                      Retry
                    </Button>
                  )}

                  {item.status === "idle" && !isUploading && (
                    <button
                      onClick={() => removeFile(item.id)}
                      className="text-xs text-muted-foreground hover:text-destructive px-1"
                    >
                      Remove
                    </button>
                  )}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
