import type {
  DashboardStats,
  DemoScenario,
  EvaluationData,
  HumanReviewRecord,
  InvoiceDetail,
  InvoiceSummary,
  PurchaseOrder,
  ReviewQueueEntry,
  Vendor,
} from "../types/api";

const BASE = "";

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${url}`, options);
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) msg = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
    } catch {
      // ignore parse failure
    }
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  getHealth: () =>
    request<{ status: string; app: string; gemini_configured: boolean; extraction_mode: string }>(
      "/api/health"
    ),

  getDashboardStats: () => request<DashboardStats>("/api/dashboard/stats"),

  uploadInvoice: async (file: File, background = true): Promise<InvoiceDetail> => {
    const form = new FormData();
    form.append("file", file);
    return request<InvoiceDetail>(`/api/invoices/upload?background=${background}`, {
      method: "POST",
      body: form,
    });
  },

  listInvoices: (params?: Record<string, string>) => {
    const qs = params ? new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString() : "";
    return request<InvoiceSummary[]>(`/api/invoices${qs ? `?${qs}` : ""}`);
  },

  getInvoiceDetail: (id: number) => request<InvoiceDetail>(`/api/invoices/${id}`),

  getDemoScenarios: () => request<DemoScenario[]>("/api/demo/scenarios"),

  runDemoScenario: (key: string, background = true) =>
    request<InvoiceDetail>(`/api/demo/run/${key}?background=${background}`, {
      method: "POST",
    }),

  listVendors: () => request<Vendor[]>("/api/vendors"),

  listPurchaseOrders: (params?: { search?: string; status?: string }) => {
    const qs = params ? new URLSearchParams(Object.entries(params).filter(([, v]) => v) as [string, string][]).toString() : "";
    return request<PurchaseOrder[]>(`/api/purchase-orders${qs ? `?${qs}` : ""}`);
  },

  createPurchaseOrder: (payload: any) =>
    request<PurchaseOrder>("/api/purchase-orders", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  updatePurchaseOrder: (id: number, payload: any) =>
    request<PurchaseOrder>(`/api/purchase-orders/${id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  deletePurchaseOrder: (id: number) =>
    request<{ deleted: boolean; po_id: number }>(`/api/purchase-orders/${id}`, {
      method: "DELETE",
    }),

  listReviews: (status = "ALL") =>
    request<ReviewQueueEntry[]>(`/api/reviews?status=${encodeURIComponent(status)}`),

  resolveReview: (
    reviewId: number,
    payload: {
      reviewer_name: string;
      reviewer_decision: string;
      decision_reason: string;
      reviewer_notes?: string;
    }
  ) =>
    request<HumanReviewRecord>(`/api/reviews/${reviewId}/resolve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  getLatestEvaluation: () => request<EvaluationData>("/api/evaluation/latest"),

  runEvaluation: () =>
    request<EvaluationData>("/api/evaluation/run", {
      method: "POST",
    }),
};
