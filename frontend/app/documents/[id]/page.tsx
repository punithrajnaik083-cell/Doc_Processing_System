
"use client";

import { useParams, useRouter } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { useState, useEffect } from "react";
import {
    ArrowLeft,
    FileText,
    RefreshCw,
    Trash2,
    AlertCircle,
    AlertTriangle,
    CheckCircle2,
    Clock3,
    Sparkles,
    Save,
    RotateCcw,
    History,
    Eye,
    FileImage,
    Loader2,
    ShieldCheck,
    CalendarDays,
    Activity,
} from "lucide-react";

type ExtractedFields = {
    doc_no: string | null;
    doc_date: string | null;
    vendor_name: string | null;
    vendor_gstin: string | null;
    buyer_name: string | null;
    buyer_gstin: string | null;
    place_of_supply: string | null;
    subtotal: string | null;
    cgst: string | null;
    sgst: string | null;
    igst: string | null;
    round_off: string | null;
    total: string | null;
    currency: string | null;
    financial_year: string | null;
    sources?: Record<string, string>;
    ai_note?: string | null;
};

type ValidationFlag = {
    id: string;
    level: string;
    code: string;
    field: string | null;
    message: string;
    created_at: string;
};

type DocumentDetail = {
    id: string;
    filename: string;
    preview_url: string | null;
    status: string;
    doc_type: string | null;
    failure_reason: string | null;
    failure_stage: string | null;
    attempts: number;
    processing_ms: number | null;
    created_at: string;
    fields: ExtractedFields | null;
    flags: ValidationFlag[];
};

type EditRecord = {
    id: string;
    field: string;
    old_value: string | null;
    new_value: string | null;
    edited_by: string | null;
    edited_at: string | null;
};

type EditHistoryResponse = {
    document_id: string;
    total_edits: number;
    edits: EditRecord[];
};

const editableFields: (keyof ExtractedFields)[] = [
    "doc_no",
    "doc_date",
    "vendor_name",
    "vendor_gstin",
    "buyer_name",
    "buyer_gstin",
    "place_of_supply",
    "subtotal",
    "cgst",
    "sgst",
    "igst",
    "round_off",
    "total",
    "currency",
];

const fieldLabels: Record<string, string> = {
    doc_no: "Document Number",
    doc_date: "Document Date",
    vendor_name: "Vendor Name",
    vendor_gstin: "Vendor GSTIN",
    buyer_name: "Buyer Name",
    buyer_gstin: "Buyer GSTIN",
    place_of_supply: "Place of Supply",
    subtotal: "Subtotal",
    cgst: "CGST",
    sgst: "SGST",
    igst: "IGST",
    round_off: "Round Off",
    total: "Total Amount",
    currency: "Currency",
    financial_year: "Financial Year",
};

export default function DocumentReviewPage() {
    const params = useParams();
    const router = useRouter();
    const queryClient = useQueryClient();

    const id = String(params.id);

    const [formData, setFormData] = useState<Record<string, string>>({});
    const [message, setMessage] = useState("");

    const documentQuery = useQuery({
        queryKey: ["document", id],
        queryFn: () => apiFetch<DocumentDetail>(`/api/documents/${id}`),
    });

    const historyQuery = useQuery<EditHistoryResponse>({
        queryKey: ["document-edits", id],
        queryFn: () => apiFetch<EditHistoryResponse>(`/api/documents/${id}/edits`),
    });

    const document = documentQuery.data;

    useEffect(() => {
        if (document?.fields) {
            const values: Record<string, string> = {};

            editableFields.forEach((field) => {
                const value = document.fields?.[field];
                values[field] = value == null ? "" : String(value);
            });

            setFormData(values);
        }
    }, [document]);

    const saveMutation = useMutation({
        mutationFn: (data: Record<string, string>) =>
            apiFetch<DocumentDetail>(`/api/documents/${id}/fields`, {
                method: "PATCH",
                body: JSON.stringify(data),
            }),
        onSuccess: async () => {
            setMessage("Fields saved and revalidated successfully.");

            await queryClient.invalidateQueries({
                queryKey: ["document", id],
            });

            await queryClient.invalidateQueries({
                queryKey: ["document-edits", id],
            });

            await queryClient.invalidateQueries({
                queryKey: ["documents"],
            });
        },
        onError: (error: Error) => {
            setMessage(`Save failed: ${error.message}`);
        },
    });

    const retryMutation = useMutation({
        mutationFn: () =>
            apiFetch<DocumentDetail>(`/api/documents/${id}/retry`, {
                method: "POST",
            }),
        onSuccess: async () => {
            setMessage("Document processing retry requested.");

            await queryClient.invalidateQueries({
                queryKey: ["document", id],
            });

            await queryClient.invalidateQueries({
                queryKey: ["documents"],
            });
        },
        onError: (error: Error) => {
            setMessage(`Retry failed: ${error.message}`);
        },
    });

    const deleteMutation = useMutation({
        mutationFn: () =>
            apiFetch(`/api/documents/${id}`, {
                method: "DELETE",
            }),
        onSuccess: () => {
            queryClient.invalidateQueries({
                queryKey: ["documents"],
            });

            router.push("/documents");
        },
        onError: (error: Error) => {
            setMessage(`Delete failed: ${error.message}`);
        },
    });

    if (documentQuery.isLoading) {
        return (
            <div className="space-y-6 animate-pulse">
                <div className="h-8 w-48 rounded-lg bg-slate-200" />

                <div className="rounded-2xl border bg-white p-6 space-y-4">
                    <div className="h-8 w-2/3 rounded-lg bg-slate-200" />
                    <div className="h-4 w-1/3 rounded-lg bg-slate-200" />

                    <div className="grid grid-cols-1 gap-4 pt-4 md:grid-cols-2">
                        {Array.from({ length: 8 }).map((_, i) => (
                            <div key={i} className="space-y-2">
                                <div className="h-4 w-1/3 rounded bg-slate-200" />
                                <div className="h-11 rounded-lg bg-slate-200" />
                            </div>
                        ))}
                    </div>
                </div>

                <span className="sr-only">Loading document details...</span>
            </div>
        );
    }

    if (documentQuery.isError || !document) {
        return (
            <div className="rounded-2xl border border-red-200 bg-red-50 p-8">
                <div className="flex items-center gap-3">
                    <div className="rounded-xl bg-red-100 p-3 text-red-600">
                        <AlertCircle className="h-6 w-6" />
                    </div>

                    <div>
                        <h1 className="text-lg font-bold text-red-800">
                            Unable to load document
                        </h1>
                        <p className="mt-1 text-sm text-red-700">
                            {documentQuery.error instanceof Error
                                ? documentQuery.error.message
                                : "An unexpected error occurred."}
                        </p>
                    </div>
                </div>

                <button
                    onClick={() => router.push("/documents")}
                    className="mt-6 rounded-xl bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800"
                >
                    Back to Documents
                </button>
            </div>
        );
    }

    const flags = document.flags || [];
    const errors = flags.filter((f) => f.level === "error");
    const warnings = flags.filter((f) => f.level === "warning");

    const handleChange = (field: string, value: string) => {
        setFormData((prev) => ({
            ...prev,
            [field]: value,
        }));

        setMessage("");
    };

    const handleSave = () => {
        setMessage("");
        saveMutation.mutate(formData);
    };

    const handleReset = () => {
        if (document.fields) {
            const values: Record<string, string> = {};

            editableFields.forEach((field) => {
                const value = document.fields?.[field];
                values[field] = value == null ? "" : String(value);
            });

            setFormData(values);
            setMessage("Changes reset to the latest saved values.");
        }
    };

    const statusStyles: Record<string, string> = {
        valid: "bg-emerald-100 text-emerald-700 ring-emerald-200",
        failed: "bg-rose-100 text-rose-700 ring-rose-200",
        needs_review: "bg-amber-100 text-amber-700 ring-amber-200",
        queued: "bg-blue-100 text-blue-700 ring-blue-200",
        processing: "bg-violet-100 text-violet-700 ring-violet-200",
    };

    const statusIcons: Record<string, typeof CheckCircle2> = {
        valid: CheckCircle2,
        failed: AlertCircle,
        needs_review: AlertTriangle,
        queued: Clock3,
        processing: Activity,
    };

    const StatusIcon = statusIcons[document.status] || Clock3;

    return (
        <div className="space-y-7 pb-10">

            {/* Page heading */}
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                    <button
                        onClick={() => router.push("/documents")}
                        className="mb-4 inline-flex items-center gap-2 text-sm font-semibold text-indigo-600 transition hover:text-violet-700"
                    >
                        <ArrowLeft className="h-4 w-4" />
                        Back to Documents
                    </button>

                    <div className="flex items-center gap-3">
                        <div className="rounded-2xl bg-gradient-to-br from-indigo-500 to-violet-600 p-3 text-white shadow-lg shadow-indigo-200">
                            <FileText className="h-7 w-7" />
                        </div>

                        <div className="min-w-0">
                            <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
                                Document Details
                            </h1>
                            <p className="mt-1 max-w-xl truncate text-sm text-slate-500">
                                {document.filename}
                            </p>
                        </div>
                    </div>
                </div>

                <div className="flex flex-wrap gap-2">
                    {document.status === "failed" && (
                        <button
                            onClick={() => retryMutation.mutate()}
                            disabled={retryMutation.isPending}
                            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 px-4 py-2.5 text-sm font-semibold text-white shadow-md shadow-indigo-200 transition hover:from-indigo-700 hover:to-violet-700 disabled:opacity-50"
                        >
                            <RefreshCw className={`h-4 w-4 ${retryMutation.isPending ? "animate-spin" : ""}`} />
                            {retryMutation.isPending ? "Retrying..." : "Retry Processing"}
                        </button>
                    )}

                    <button
                        onClick={() => {
                            if (window.confirm("Are you sure you want to delete this document? This action cannot be undone.")) {
                                deleteMutation.mutate();
                            }
                        }}
                        disabled={deleteMutation.isPending}
                        className="inline-flex items-center gap-2 rounded-xl border border-rose-200 bg-white px-4 py-2.5 text-sm font-semibold text-rose-600 transition hover:bg-rose-50 disabled:opacity-50"
                    >
                        <Trash2 className="h-4 w-4" />
                        {deleteMutation.isPending ? "Deleting..." : "Delete"}
                    </button>
                </div>
            </div>

            {/* Processing status banner */}
            <section className="overflow-hidden rounded-2xl border border-indigo-100 bg-white shadow-sm">
                <div className="bg-gradient-to-r from-indigo-600 via-violet-600 to-purple-600 px-6 py-5 text-white">
                    <div className="flex flex-wrap items-center justify-between gap-4">
                        <div>
                            <p className="text-sm font-medium text-indigo-100">
                                Document Processing Status
                            </p>

                            <div className="mt-2 flex items-center gap-3">
                                <StatusIcon className="h-7 w-7" />

                                <h2 className="text-2xl font-bold capitalize">
                                    {document.status.replace("_", " ")}
                                </h2>
                            </div>
                        </div>

                        <div className="rounded-2xl bg-white/15 p-4 backdrop-blur-sm">
                            <Sparkles className="h-8 w-8 text-yellow-200" />
                        </div>
                    </div>
                </div>

                <div className="grid grid-cols-1 divide-y sm:grid-cols-3 sm:divide-x sm:divide-y-0">
                    <div className="flex items-center gap-3 p-5">
                        <div className="rounded-xl bg-blue-100 p-3 text-blue-600">
                            <FileText className="h-5 w-5" />
                        </div>

                        <div className="min-w-0">
                            <p className="text-xs font-medium text-slate-500">Document Type</p>
                            <p className="mt-1 truncate font-semibold text-slate-800">
                                {document.doc_type || "Unknown"}
                            </p>
                        </div>
                    </div>

                    <div className="flex items-center gap-3 p-5">
                        <div className="rounded-xl bg-violet-100 p-3 text-violet-600">
                            <RefreshCw className="h-5 w-5" />
                        </div>

                        <div>
                            <p className="text-xs font-medium text-slate-500">Processing Attempts</p>
                            <p className="mt-1 font-semibold text-slate-800">
                                {document.attempts ?? 0}
                            </p>
                        </div>
                    </div>

                    <div className="flex items-center gap-3 p-5">
                        <div className="rounded-xl bg-cyan-100 p-3 text-cyan-600">
                            <Clock3 className="h-5 w-5" />
                        </div>

                        <div>
                            <p className="text-xs font-medium text-slate-500">Processing Time</p>
                            <p className="mt-1 font-semibold text-slate-800">
                                {document.processing_ms != null
                                    ? `${document.processing_ms} ms`
                                    : "N/A"}
                            </p>
                        </div>
                    </div>
                </div>

                {document.failure_reason && (
                    <div className="border-t border-rose-100 bg-rose-50 px-6 py-4">
                        <div className="flex items-start gap-3">
                            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />

                            <div>
                                <p className="font-semibold text-rose-800">Processing Failure</p>
                                <p className="mt-1 text-sm text-rose-700">
                                    {document.failure_reason}
                                </p>

                                {document.failure_stage && (
                                    <p className="mt-1 text-xs font-medium text-rose-600">
                                        Stage: {document.failure_stage}
                                    </p>
                                )}
                            </div>
                        </div>
                    </div>
                )}
            </section>

            {/* Validation summary */}
            <section>
                <div className="mb-4 flex items-center gap-2">
                    <ShieldCheck className="h-5 w-5 text-indigo-600" />
                    <h2 className="text-lg font-bold text-slate-900">
                        Validation Overview
                    </h2>
                </div>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                    <div className="rounded-2xl border border-rose-100 bg-gradient-to-br from-rose-50 to-white p-5 shadow-sm">
                        <div className="flex items-center justify-between">
                            <div className="rounded-xl bg-rose-100 p-3 text-rose-600">
                                <AlertCircle className="h-6 w-6" />
                            </div>
                            <span className="text-xs font-semibold text-rose-600">ERRORS</span>
                        </div>

                        <p className="mt-4 text-3xl font-bold text-rose-700">
                            {errors.length}
                        </p>
                        <p className="mt-1 text-sm text-rose-600">Validation errors</p>
                    </div>

                    <div className="rounded-2xl border border-amber-100 bg-gradient-to-br from-amber-50 to-white p-5 shadow-sm">
                        <div className="flex items-center justify-between">
                            <div className="rounded-xl bg-amber-100 p-3 text-amber-600">
                                <AlertTriangle className="h-6 w-6" />
                            </div>
                            <span className="text-xs font-semibold text-amber-600">WARNINGS</span>
                        </div>

                        <p className="mt-4 text-3xl font-bold text-amber-700">
                            {warnings.length}
                        </p>
                        <p className="mt-1 text-sm text-amber-600">Validation warnings</p>
                    </div>

                    <div className="rounded-2xl border border-emerald-100 bg-gradient-to-br from-emerald-50 to-white p-5 shadow-sm">
                        <div className="flex items-center justify-between">
                            <div className="rounded-xl bg-emerald-100 p-3 text-emerald-600">
                                <CheckCircle2 className="h-6 w-6" />
                            </div>
                            <span className="text-xs font-semibold text-emerald-600">CHECKS</span>
                        </div>

                        <p className="mt-4 text-3xl font-bold text-emerald-700">
                            {flags.length === 0 ? "Clear" : flags.length}
                        </p>
                        <p className="mt-1 text-sm text-emerald-600">
                            {flags.length === 0 ? "No validation issues" : "Total validation flags"}
                        </p>
                    </div>
                </div>
            </section>

            {/* Validation details */}
            {flags.length > 0 && (
                <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
                    <div className="mb-5 flex items-center gap-3">
                        <div className="rounded-xl bg-amber-100 p-3 text-amber-600">
                            <ShieldCheck className="h-5 w-5" />
                        </div>

                        <div>
                            <h2 className="text-lg font-bold text-slate-900">
                                Validation Details
                            </h2>
                            <p className="text-sm text-slate-500">
                                Review the issues detected during document validation.
                            </p>
                        </div>
                    </div>

                    <div className="space-y-3">
                        {flags.map((flag) => (
                            <div
                                key={flag.id}
                                className={`rounded-xl border p-4 ${flag.level === "error"
                                        ? "border-rose-200 bg-rose-50/70"
                                        : "border-amber-200 bg-amber-50/70"
                                    }`}
                            >
                                <div className="flex items-start gap-3">
                                    {flag.level === "error" ? (
                                        <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
                                    ) : (
                                        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
                                    )}

                                    <div className="min-w-0 flex-1">
                                        <div className="flex flex-wrap items-center gap-2">
                                            <span className={`rounded-full px-2.5 py-1 text-xs font-bold uppercase ${flag.level === "error"
                                                    ? "bg-rose-100 text-rose-700"
                                                    : "bg-amber-100 text-amber-700"
                                                }`}>
                                                {flag.level}
                                            </span>

                                            <span className="text-sm font-bold text-slate-800">
                                                {flag.code}
                                            </span>

                                            {flag.field && (
                                                <span className="rounded-md bg-white px-2 py-1 text-xs text-slate-500">
                                                    Field: {flag.field}
                                                </span>
                                            )}
                                        </div>

                                        <p className="mt-2 text-sm leading-relaxed text-slate-700">
                                            {flag.message}
                                        </p>
                                    </div>
                                </div>
                            </div>
                        ))}
                    </div>
                </section>
            )}

            {/* Preview and extracted fields */}
            <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-2">

                {/* Document preview */}
                <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
                    <div className="flex items-center gap-3 border-b border-slate-100 px-5 py-4">
                        <div className="rounded-xl bg-cyan-100 p-2.5 text-cyan-700">
                            <Eye className="h-5 w-5" />
                        </div>

                        <div>
                            <h2 className="font-bold text-slate-900">Document Preview</h2>
                            <p className="text-xs text-slate-500">
                                Original uploaded document
                            </p>
                        </div>
                    </div>

                    <div className="bg-slate-100 p-3 sm:p-4">
                        {document.preview_url ? (
                            <iframe
                                src={document.preview_url}
                                title={`Preview of ${document.filename}`}
                                className="h-[700px] w-full rounded-xl border border-slate-200 bg-white shadow-inner"
                            />
                        ) : (
                            <div className="flex min-h-[300px] flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-white p-8 text-center">
                                <div className="rounded-2xl bg-slate-100 p-4 text-slate-400">
                                    <FileImage className="h-10 w-10" />
                                </div>

                                <p className="mt-4 font-semibold text-slate-700">
                                    Preview unavailable
                                </p>

                                <p className="mt-1 text-sm text-slate-500">
                                    There is no preview available for this document.
                                </p>
                            </div>
                        )}
                    </div>
                </section>

                {/* Extracted fields */}
                <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
                    <div className="mb-6 flex items-center gap-3">
                        <div className="rounded-xl bg-violet-100 p-3 text-violet-700">
                            <Sparkles className="h-5 w-5" />
                        </div>

                        <div>
                            <h2 className="font-bold text-slate-900">Extracted Fields</h2>
                            <p className="text-xs text-slate-500">
                                Review and correct AI-extracted information.
                            </p>
                        </div>
                    </div>

                    {!document.fields ? (
                        <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-8 text-center">
                            <FileText className="mx-auto h-9 w-9 text-slate-400" />

                            <p className="mt-3 font-semibold text-slate-700">
                                No extracted fields available
                            </p>

                            <p className="mt-1 text-sm text-slate-500">
                                Fields will appear here after document processing.
                            </p>
                        </div>
                    ) : (
                        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                            {editableFields.map((field) => (
                                <div key={field} className="space-y-1.5">
                                    <label
                                        htmlFor={field}
                                        className="block text-xs font-semibold text-slate-600"
                                    >
                                        {fieldLabels[field] || field}
                                    </label>

                                    <input
                                        id={field}
                                        type="text"
                                        value={formData[field] ?? ""}
                                        onChange={(e) =>
                                            handleChange(field, e.target.value)
                                        }
                                        className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-3 text-sm text-slate-800 outline-none transition placeholder:text-slate-400 hover:border-indigo-300 focus:border-indigo-500 focus:bg-white focus:ring-4 focus:ring-indigo-100"
                                    />
                                </div>
                            ))}
                        </div>
                    )}

                    <div className="mt-7 flex flex-wrap gap-3 border-t border-slate-100 pt-5">
                        <button
                            onClick={handleSave}
                            disabled={saveMutation.isPending || !document.fields}
                            className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 px-5 py-3 text-sm font-semibold text-white shadow-md shadow-indigo-200 transition hover:from-indigo-700 hover:to-violet-700 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                            {saveMutation.isPending ? (
                                <Loader2 className="h-4 w-4 animate-spin" />
                            ) : (
                                <Save className="h-4 w-4" />
                            )}

                            {saveMutation.isPending ? "Saving..." : "Save & Revalidate"}
                        </button>

                        <button
                            onClick={handleReset}
                            className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-5 py-3 text-sm font-semibold text-slate-700 transition hover:border-slate-300 hover:bg-slate-50"
                        >
                            <RotateCcw className="h-4 w-4" />
                            Reset
                        </button>
                    </div>

                    {message && (
                        <div
                            role="status"
                            aria-live="polite"
                            className={`mt-4 flex items-start gap-2 rounded-xl border p-3 text-sm ${message.toLowerCase().includes("failed")
                                    ? "border-rose-200 bg-rose-50 text-rose-700"
                                    : "border-emerald-200 bg-emerald-50 text-emerald-700"
                                }`}
                        >
                            {message.toLowerCase().includes("failed") ? (
                                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                            ) : (
                                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
                            )}

                            <span>{message}</span>
                        </div>
                    )}
                </section>
            </div>

            {/* Edit history */}
            <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
                <div className="flex items-center gap-3 border-b border-slate-100 px-5 py-5 sm:px-6">
                    <div className="rounded-xl bg-indigo-100 p-3 text-indigo-700">
                        <History className="h-5 w-5" />
                    </div>

                    <div>
                        <h2 className="font-bold text-slate-900">Edit History</h2>
                        <p className="text-xs text-slate-500">
                            Track changes made to extracted document fields.
                        </p>
                    </div>

                    <div className="ml-auto rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
                        {historyQuery.data?.total_edits ?? 0} edits
                    </div>
                </div>

                {historyQuery.isLoading ? (
                    <div className="flex items-center gap-2 p-6 text-sm text-slate-500">
                        <Loader2 className="h-4 w-4 animate-spin" />
                        Loading edit history...
                    </div>
                ) : historyQuery.isError ? (
                    <div className="p-6 text-sm text-rose-600">
                        Could not load edit history.
                    </div>
                ) : !historyQuery.data || historyQuery.data.edits.length === 0 ? (
                    <div className="flex flex-col items-center justify-center p-10 text-center">
                        <div className="rounded-2xl bg-slate-100 p-4 text-slate-400">
                            <History className="h-8 w-8" />
                        </div>

                        <p className="mt-3 font-semibold text-slate-700">
                            No edit history yet
                        </p>

                        <p className="mt-1 text-sm text-slate-500">
                            Manual changes will appear here after you save them.
                        </p>
                    </div>
                ) : (
                    <div className="overflow-x-auto">
                        <table className="w-full min-w-[700px] text-left text-sm">
                            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                                <tr>
                                    <th className="px-5 py-4 font-semibold">Field</th>
                                    <th className="px-5 py-4 font-semibold">Old Value</th>
                                    <th className="px-5 py-4 font-semibold">New Value</th>
                                    <th className="px-5 py-4 font-semibold">Edited By</th>
                                    <th className="px-5 py-4 font-semibold">Date</th>
                                </tr>
                            </thead>

                            <tbody className="divide-y divide-slate-100">
                                {historyQuery.data.edits.map((edit) => (
                                    <tr
                                        key={edit.id}
                                        className="transition hover:bg-indigo-50/40"
                                    >
                                        <td className="px-5 py-4 font-semibold text-slate-800">
                                            {fieldLabels[edit.field] || edit.field || "Unknown"}
                                        </td>

                                        <td className="max-w-[180px] break-all px-5 py-4 text-slate-500">
                                            {edit.old_value ?? "—"}
                                        </td>

                                        <td className="max-w-[180px] break-all px-5 py-4 font-medium text-emerald-700">
                                            {edit.new_value ?? "—"}
                                        </td>

                                        <td className="px-5 py-4 text-slate-600">
                                            {edit.edited_by ?? "—"}
                                        </td>

                                        <td className="whitespace-nowrap px-5 py-4 text-slate-500">
                                            {edit.edited_at
                                                ? new Date(edit.edited_at).toLocaleString()
                                                : "—"}
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </section>

        </div>
    );
}
