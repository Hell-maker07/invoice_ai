export type VerificationDecision = "VERIFIED" | "REVIEW REQUIRED" | "DISCREPANCY DETECTED";

export interface InvoiceSummary {
  id: number;
  filename: string;
  file_type: string;
  invoice_number: string | null;
  invoice_date: string | null;
  vendor_name: string | null;
  po_number: string | null;
  currency: string | null;
  final_amount: string | null;
  status: string;
  decision: VerificationDecision | null;
  processing_time_ms: number | null;
  extraction_method: string | null;
  extraction_confidence: number | null;
  created_at: string;
}

export interface InvoiceLineItem {
  id: number;
  sku: string | null;
  description: string;
  quantity: string | null;
  unit_price: string | null;
  tax_rate: string | null;
  discount: string | null;
  line_total: string | null;
  confidence: number | null;
  source_page: number | null;
  source_evidence: string | null;
}

export interface ExtractionResult {
  id: number;
  attempt_number: number;
  method: string;
  is_fallback: boolean;
  overall_confidence: number;
  raw_text_snippet: string | null;
  extracted_payload: Record<string, any>;
  field_provenance: Record<
    string,
    { confidence: number; page_number: number | null; evidence: string | null; uncertain: boolean }
  >;
  warnings: string[];
  prompt_injection_detected: boolean;
  created_at: string;
}

export interface VerificationResult {
  id: number;
  decision: VerificationDecision;
  summary: string;
  po_match_status: string;
  recalculated_subtotal: string | null;
  recalculated_discount: string | null;
  recalculated_tax: string | null;
  recalculated_total: string | null;
  comparison_details: {
    po_number?: string;
    po_vendor?: string;
    invoice_vendor?: string;
    vendor_match?: boolean;
    vendor_similarity?: number;
    currency_match?: boolean;
    po_currency?: string;
    invoice_currency?: string;
    totals?: { currency: string; purchase_order: string; invoice: string; difference: string } | null;
    line_comparisons?: Array<{
      sku: string | null;
      description: string;
      status: string;
      po_qty: string | null;
      inv_qty: string | null;
      po_unit_price: string | null;
      inv_unit_price: string | null;
      po_line_total: string | null;
      inv_line_total: string | null;
    }>;
  };
  recalculation_details: Record<string, any>;
  guardrail_flags: string[];
  report_pdf_path: string | null;
  report_json_path: string | null;
  created_at: string;
}

export interface Discrepancy {
  id: number;
  discrepancy_type: string;
  severity: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  field_name: string | null;
  expected_value: string | null;
  actual_value: string | null;
  difference: string | null;
  evidence: string;
  explanation: string;
  created_at: string;
}

export interface AgentExecutionLog {
  id: number;
  step_number: number;
  stage_name: string;
  tool_called: string;
  input_summary: string;
  output_summary: string;
  status: string;
  reason_for_next_action: string;
  duration_ms: number;
  warnings: string[];
  timestamp: string;
}

export interface HumanReviewRecord {
  id: number;
  invoice_id: number;
  original_agent_decision: string;
  escalation_reason: string;
  missing_fields: string[];
  evidence_summary: Array<Record<string, any>>;
  status: "PENDING" | "RESOLVED";
  reviewer_name: string | null;
  reviewer_decision: string | null;
  reviewer_notes: string | null;
  decision_reason: string | null;
  created_at: string;
  reviewed_at: string | null;
}

export interface InvoiceDetail extends InvoiceSummary {
  file_path: string;
  due_date: string | null;
  vendor_address: string | null;
  vendor_tax_id: string | null;
  subtotal: string | null;
  discount: string | null;
  tax_amount: string | null;
  cgst: string | null;
  sgst: string | null;
  igst: string | null;
  matched_po_id: number | null;
  error_message: string | null;
  line_items: InvoiceLineItem[];
  extraction_results: ExtractionResult[];
  verification_result: VerificationResult | null;
  discrepancies: Discrepancy[];
  execution_logs: AgentExecutionLog[];
  review_records: HumanReviewRecord[];
}

export interface DashboardStats {
  total_invoices: number;
  verified_count: number;
  discrepancy_count: number;
  review_required_count: number;
  pending_reviews_count: number;
  avg_processing_time_ms: number;
  verification_success_rate: number;
  status_distribution: Record<string, number>;
  recent_invoices: InvoiceSummary[];
  processing_trends: Array<{
    date: string;
    verified: number;
    discrepancy: number;
    review_required: number;
    total: number;
  }>;
  total_pos: number;
}

export interface Vendor {
  id: number;
  name: string;
  code: string;
  tax_id: string | null;
  address: string | null;
  email: string | null;
  default_currency: string;
  created_at: string;
}

export interface PurchaseOrderItem {
  id: number;
  sku: string | null;
  description: string;
  ordered_quantity: string;
  unit_price: string;
  tax_rate: string;
  discount_amount: string;
  line_total: string;
}

export interface PurchaseOrder {
  id: number;
  po_number: string;
  vendor_id: number;
  vendor: Vendor | null;
  po_date: string;
  currency: string;
  tax_rate: string;
  discount_amount: string;
  expected_subtotal: string;
  expected_tax: string;
  expected_total: string;
  status: string;
  notes: string | null;
  created_at: string;
  updated_at: string;
  items: PurchaseOrderItem[];
}

export interface ReviewQueueEntry {
  review: HumanReviewRecord;
  invoice: {
    id: number;
    filename: string;
    invoice_number: string | null;
    vendor_name: string | null;
    po_number: string | null;
    currency: string | null;
    final_amount: string | null;
    decision: string | null;
    status: string;
    extraction_confidence: number | null;
    created_at: string | null;
  } | null;
  severity: string;
  discrepancies: Array<{
    id: number;
    discrepancy_type: string;
    severity: string;
    expected_value: string | null;
    actual_value: string | null;
    difference: string | null;
    evidence: string;
    explanation: string;
  }>;
}

export interface DemoScenario {
  key: string;
  title: string;
  expected_decision: VerificationDecision;
  description: string;
  filename: string;
}

export interface EvaluationData {
  id?: number;
  run_name: string;
  dataset_size: number;
  accuracy_metrics: Record<string, any>;
  workflow_metrics: Record<string, any>;
  operational_metrics: Record<string, any>;
  per_case_results: Array<Record<string, any>>;
  environment_notes: string;
  created_at?: string;
}
