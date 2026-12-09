"use client";

import { useParams, useRouter } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { useState, useEffect } from "react";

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
            <div className="space-y-6 animate-pulse" role="status" aria-label="Loading document review">
                <div className="h-6 w-40 rounded bg-slate-200 dark:bg-slate-700" />

                <div className="rounded-xl border p-6 space-y-4">
                    <div className="h-8 w-2/3 rounded bg-slate-200 dark:bg-slate-700" />
                    <div className="h-4 w-1/3 rounded bg-slate-200 dark:bg-slate-700" />

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-4">
                        {Array.from({ length: 8 }).map((_, i) => (
                            <div key={i} className="space-y-2">
                                <div className="h-4 w-1/3 rounded bg-slate-200 dark:bg-slate-700" />
                                <div className="h-10 rounded bg-slate-200 dark:bg-slate-700" />
                            </div>
                        ))}
                    </div>
                </div>

                <div className="rounded-xl border p-6 space-y-3">
                    <div className="h-6 w-1/3 rounded bg-slate-200 dark:bg-slate-700" />
                    <div className="h-4 w-full rounded bg-slate-200 dark:bg-slate-700" />
                    <div className="h-4 w-4/5 rounded bg-slate-200 dark:bg-slate-700" />
                </div>

                <span className="sr-only">Loading document details...</span>
            </div>
        );
    }

    if (documentQuery.isError || !document) {
        return (
            <div className="rounded-lg border border-red-200 bg-red-50 p-6">
                <h1 className="text-lg font-semibold text-red-800">
                    Unable to load document
                </h1>
                <p className="mt-2 text-sm text-red-700">
                    {documentQuery.error instanceof Error
                        ? documentQuery.error.message
                        : "An unexpected error occurred."}
                </p>
                <button
                    onClick={() => router.push("/documents")}
                    className="mt-4 rounded-md bg-slate-900 px-4 py-2 text-white"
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

    return (
        <div className="space-y-6">
            {/* Header */}
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                    <button
                        onClick={() => router.push("/documents")}
                        className="mb-3 text-sm text-blue-600 hover:underline"
                    >
                        ← Back to Documents
                    </button>

                    <h1 className="text-2xl font-bold text-slate-900">
                        Document Review
                    </h1>

                    <p className="mt-1 break-all text-sm text-slate-500">
                        {document.filename}
                    </p>
                </div>

                <div className="flex flex-wrap gap-2">
                    <button
                        onClick={() => retryMutation.mutate()}
                        disabled={retryMutation.isPending}
                        className="rounded-md border px-4 py-2 text-sm hover:bg-slate-100 disabled:opacity-50"
                    >
                        {retryMutation.isPending ? "Retrying..." : "Retry Processing"}
                    </button>

                    <button
                        onClick={() => {
                            if (window.confirm("Delete this document permanently?")) {
                                deleteMutation.mutate();
                            }
                        }}
                        disabled={deleteMutation.isPending}
                        className="rounded-md bg-red-600 px-4 py-2 text-sm text-white hover:bg-red-700 disabled:opacity-50"
                    >
                        {deleteMutation.isPending ? "Deleting..." : "Delete"}
                    </button>
                </div>
            </div>

            {/* Status */}
            <div className="rounded-lg border bg-white p-5 shadow-sm">
                <div className="flex flex-wrap items-center gap-3">
                    <span className="text-sm font-medium text-slate-500">
                        Processing Status
                    </span>

                    <span
                        className={`rounded-full px-3 py-1 text-sm font-semibold ${document.status === "valid"
                            ? "bg-green-100 text-green-800"
                            : document.status === "failed"
                                ? "bg-red-100 text-red-800"
                                : document.status === "needs_review"
                                    ? "bg-yellow-100 text-yellow-800"
                                    : "bg-blue-100 text-blue-800"
                            }`}
                    >
                        {document.status}
                    </span>
                </div>

                <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
                    <div>
                        <p className="text-xs text-slate-500">Document Type</p>
                        <p className="font-medium">{document.doc_type || "Unknown"}</p>
                    </div>

                    <div>
                        <p className="text-xs text-slate-500">Processing Attempts</p>
                        <p className="font-medium">{document.attempts ?? 0}</p>
                    </div>

                    <div>
                        <p className="text-xs text-slate-500">Processing Time</p>
                        <p className="font-medium">
                            {document.processing_ms != null
                                ? `${document.processing_ms} ms`
                                : "N/A"}
                        </p>
                    </div>
                </div>

                {document.failure_reason && (
                    <div className="mt-4 rounded-md bg-red-50 p-3 text-sm text-red-700">
                        <strong>Failure:</strong> {document.failure_reason}
                        {document.failure_stage && (
                            <span> (Stage: {document.failure_stage})</span>
                        )}
                    </div>
                )}
            </div>

            {/* Validation */}
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="rounded-lg border border-red-200 bg-red-50 p-4">
                    <p className="text-sm font-medium text-red-700">Validation Errors</p>
                    <p className="mt-2 text-2xl font-bold">{errors.length}</p>
                </div>

                <div className="rounded-lg border border-yellow-200 bg-yellow-50 p-4">
                    <p className="text-sm font-medium text-yellow-700">
                        Validation Warnings
                    </p>
                    <p className="mt-2 text-2xl font-bold">{warnings.length}</p>
                </div>
            </div>

            {flags.length > 0 && (
                <div className="rounded-lg border bg-white p-5 shadow-sm">
                    <h2 className="mb-4 text-lg font-semibold">
                        Validation Details
                    </h2>

                    <div className="space-y-3">
                        {flags.map((flag) => (
                            <div
                                key={flag.id}
                                className={`rounded-md border p-3 ${flag.level === "error"
                                    ? "border-red-200 bg-red-50"
                                    : "border-yellow-200 bg-yellow-50"
                                    }`}
                            >
                                <div className="flex flex-wrap gap-2 text-sm font-semibold">
                                    <span>{flag.level.toUpperCase()}</span>
                                    <span>{flag.code}</span>
                                    {flag.field && (
                                        <span className="text-slate-500">
                                            Field: {flag.field}
                                        </span>
                                    )}
                                </div>
                                <p className="mt-1 text-sm">{flag.message}</p>
                            </div>
                        ))}
                    </div>
                </div>
            )}
            <div className="grid grid-cols-1 gap-6 xl:grid-cols-2 xl:items-start">

                {/* Document Preview */}
                <div className="rounded-lg border bg-white p-5 shadow-sm">
                    <h2 className="mb-4 text-lg font-semibold">Document Preview</h2>

                    {document.preview_url ? (
                        <iframe
                            src={document.preview_url}
                            title={`Preview of ${document.filename}`}
                            className="h-[700px] w-full rounded-md border"
                        />
                    ) : (
                        <p className="text-sm text-slate-500">
                            Preview is not available for this document.
                        </p>
                    )}
                </div>





                {/* Extracted fields */}
                <div className="rounded-lg border bg-white p-5 shadow-sm">
                    <div className="mb-5 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                        <h2 className="text-lg font-semibold">Extracted Fields</h2>
                        <p className="text-sm text-slate-500">
                            Edit fields and save to revalidate.
                        </p>
                    </div>

                    {!document.fields ? (
                        <p className="text-sm text-slate-500">
                            No extracted fields are available for this document.
                        </p>
                    ) : (
                        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                            {editableFields.map((field) => (
                                <div key={field} className="space-y-1">
                                    <label
                                        htmlFor={field}
                                        className="text-sm font-medium text-slate-700"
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
                                        className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
                                    />
                                </div>
                            ))}
                        </div>
                    )}

                    <div className="mt-6 flex flex-wrap items-center gap-3">
                        <button
                            onClick={handleSave}
                            disabled={saveMutation.isPending || !document.fields}
                            className="rounded-md bg-blue-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                        >
                            {saveMutation.isPending ? "Saving..." : "Save & Revalidate"}
                        </button>

                        <button
                            onClick={() => {
                                if (document.fields) {
                                    const values: Record<string, string> = {};
                                    editableFields.forEach((field) => {
                                        const value = document.fields?.[field];
                                        values[field] = value == null ? "" : String(value);
                                    });
                                    setFormData(values);
                                    setMessage("Changes reset to the latest saved values.");
                                }
                            }}
                            className="rounded-md border px-5 py-2.5 text-sm hover:bg-slate-100"
                        >
                            Reset
                        </button>
                    </div>

                    {message && (
                        <p
                            role="status"
                            aria-live="polite"
                            className="mt-4 rounded-md bg-slate-100 p-3 text-sm"
                        >
                            {message}
                        </p>
                    )}
                </div>
            </div>

            {/* Edit History */}
            <div className="rounded-lg border bg-white p-5 shadow-sm">
                <h2 className="mb-4 text-lg font-semibold">Edit History</h2>

                {historyQuery.isLoading ? (
                    <p className="text-sm text-slate-500">Loading edit history...</p>
                ) : historyQuery.isError ? (
                    <p className="text-sm text-red-600">
                        Could not load edit history.
                    </p>
                ) : !historyQuery.data || historyQuery.data.edits.length === 0 ? (
                    <p className="text-sm text-slate-500">
                        No manual edits have been recorded.
                    </p>
                ) : (
                    <div className="overflow-x-auto">
                        <table className="w-full text-left text-sm">
                            <thead className="border-b bg-slate-50">
                                <tr>
                                    <th className="p-3">Field</th>
                                    <th className="p-3">Old Value</th>
                                    <th className="p-3">New Value</th>
                                    <th className="p-3">Edited By</th>
                                    <th className="p-3">Date</th>
                                </tr>
                            </thead>

                            <tbody>
                                {historyQuery.data.edits.map((edit) => (
                                    <tr key={edit.id} className="border-b">
                                        <td className="p-3 font-medium">
                                            {fieldLabels[edit.field] || edit.field || "Unknown"}
                                        </td>
                                        <td className="p-3 break-all">
                                            {edit.old_value ?? "—"}
                                        </td>
                                        <td className="p-3 break-all">
                                            {edit.new_value ?? "—"}
                                        </td>
                                        <td className="p-3">
                                            {edit.edited_by ?? "—"}
                                        </td>
                                        <td className="p-3 whitespace-nowrap">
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
            </div>
        </div>
    );
}