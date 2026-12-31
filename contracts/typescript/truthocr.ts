/** TruthOCR API TypeScript contracts.

P07-021 — TruthOCR Processing API & Frontend Integration Contract

Generated from backend API contracts. Do not edit manually.
*/

// ============================================================================
// Base Types
// ============================================================================

export type UUID = string;
export type ISODateTime = string;
export type DecimalString = string;
export type IsoCurrencyCode = string;

export interface MoneyAmount {
  amount: DecimalString;
  currency: IsoCurrencyCode;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface ApiProblem {
  type: string;
  title: string;
  status: number;
  detail: string;
  instance: string;
  code: string;
  traceId?: string;
}

// ============================================================================
// Job Processing
// ============================================================================

export type OCRJobStatusValue =
  | "queued"
  | "preparing"
  | "ocr_running"
  | "text_ready"
  | "classifying"
  | "extracting"
  | "validating"
  | "review_required"
  | "completed"
  | "failed"
  | "cancelled";

export type OCRJobStageValue =
  | "preparing"
  | "ocr"
  | "classification"
  | "extraction"
  | "validation"
  | "review"
  | null;

export interface OCRProcessRequest {
  idempotency_key: string;
  correlation_id?: string;
  force_reprocess?: boolean;
}

export interface OCRProcessResponse {
  job_id: UUID;
  status: OCRJobStatusValue;
  message: string;
}

export interface OCRJobStatusResponse {
  id: UUID;
  document_id: UUID;
  status: OCRJobStatusValue;
  current_stage: OCRJobStageValue;
  schema_version: string;
  correlation_id: string;
  error_class: string | null;
  error_detail: string | null;
  started_at: ISODateTime | null;
  completed_at: ISODateTime | null;
  created_at: ISODateTime;
  updated_at: ISODateTime;
}

export interface OCRAttemptResponse {
  id: UUID;
  ocr_job_id: UUID;
  attempt_number: number;
  stage: string;
  provider: string;
  status: "pending" | "running" | "completed" | "failed" | "cancelled";
  started_at: ISODateTime | null;
  completed_at: ISODateTime | null;
  error_class: string | null;
  error_detail: string | null;
  provider_metadata: Record<string, unknown> | null;
  created_at: ISODateTime;
}

export interface OCRJobDetailResponse {
  job: OCRJobStatusResponse;
  attempts: OCRAttemptResponse[];
  extracted_text: ExtractedTextResponse | null;
  classification: DocumentClassificationResponse | null;
  extraction: StructuredExtractionResponse | null;
  validation_findings: ValidationFindingsResponse | null;
}

export interface ReprocessRequest {
  idempotency_key: string;
  correlation_id?: string;
}

// ============================================================================
// Extracted Text
// ============================================================================

export type ExtractionMethod = "ocr" | "embedded" | "hybrid";

export interface ExtractedTextPageResponse {
  page_number: number;
  text_content: string;
  extraction_method: ExtractionMethod;
  provider: string;
  confidence: number | null;
  bbox_data: Record<string, unknown> | null;
  language: string | null;
  character_count: number;
  created_at: ISODateTime;
}

export interface ExtractedTextResponse extends PaginatedResponse<ExtractedTextPageResponse> {}

// ============================================================================
// Document Classification
// ============================================================================

export type DocumentType =
  | "sales_invoice"
  | "purchase_invoice"
  | "credit_note"
  | "debit_note"
  | "purchase_order"
  | "sales_order"
  | "delivery_challan"
  | "goods_receipt_note"
  | "proof_of_delivery"
  | "receipt"
  | "bank_statement"
  | "payment_confirmation"
  | "expense_document"
  | "contract"
  | "service_agreement"
  | "other_business_document"
  | "unknown";

export type ClassificationReviewStatus = "unreviewed" | "in_review" | "reviewed" | "review_required";

export interface DocumentClassificationResponse {
  id: UUID;
  document_id: UUID;
  ocr_job_id: UUID;
  predicted_type: DocumentType;
  predicted_confidence: number | null;
  predicted_signals: Record<string, unknown> | null;
  corrected_type: DocumentType | null;
  corrected_by_user_id: UUID | null;
  corrected_at: ISODateTime | null;
  correction_note: string | null;
  review_status: ClassificationReviewStatus;
  provider: string;
  provider_metadata: Record<string, unknown> | null;
  created_at: ISODateTime;
  updated_at: ISODateTime;
}

export interface ClassificationCorrectionRequest {
  classification_id: UUID;
  corrected_type: DocumentType;
  note?: string;
}

export interface ClassificationCorrectionResponse {
  classification_id: UUID;
  corrected_type: DocumentType;
  review_status: ClassificationReviewStatus;
  corrected_at: ISODateTime;
}

export interface ClassificationConfirmationRequest {
  classification_id: UUID;
  note?: string;
}

export interface ClassificationConfirmationResponse {
  classification_id: UUID;
  review_status: ClassificationReviewStatus;
  confirmed_at: ISODateTime;
}

export interface ClassificationRejectionRequest {
  classification_id: UUID;
  note?: string;
}

export interface ClassificationRejectionResponse {
  classification_id: UUID;
  review_status: ClassificationReviewStatus;
  rejected_at: ISODateTime;
}

// ============================================================================
// Structured Extraction
// ============================================================================

export type ExtractionStatus = "pending_validation" | "valid" | "invalid" | "review_required";
export type ExtractionMethod = "llm" | "deterministic" | "hybrid";

export interface StructuredExtractionResponse {
  id: UUID;
  document_id: UUID;
  ocr_job_id: UUID;
  schema_name: string;
  schema_version: string;
  extraction_data: Record<string, unknown>;
  extraction_method: ExtractionMethod;
  provider: string;
  status: ExtractionStatus;
  validation_summary: Record<string, number> | null;
  created_at: ISODateTime;
  updated_at: ISODateTime;
}

export type FieldValidationStatus = "pending" | "valid" | "warning" | "invalid" | "requires_review";

export interface FieldExtractionResponse {
  id: UUID;
  structured_extraction_id: UUID;
  field_name: string;
  raw_value: string | null;
  normalized_value: string | null;
  source_page: number | null;
  source_bbox: Record<string, unknown> | null;
  source_snippet: string | null;
  extraction_method: string;
  provider: string;
  confidence: number | null;
  validation_status: FieldValidationStatus;
  revision: number;
  corrected_value: string | null;
  corrected_by_user_id: UUID | null;
  corrected_at: ISODateTime | null;
  correction_note: string | null;
  created_at: ISODateTime;
  updated_at: ISODateTime;
}

// ============================================================================
// Validation Findings
// ============================================================================

export type ValidationSeverity = "info" | "warning" | "error" | "critical";

export interface ValidationFindingResponse {
  id: UUID;
  structured_extraction_id: UUID;
  rule_code: string;
  severity: ValidationSeverity;
  message: string;
  expected: string | null;
  actual: string | null;
  field_references: string[] | null;
  rule_metadata: Record<string, unknown> | null;
  created_at: ISODateTime;
}

export interface ValidationFindingsResponse extends PaginatedResponse<ValidationFindingResponse> {}

// ============================================================================
// Review Decisions
// ============================================================================

export type ReviewAction = "correct" | "confirm" | "reject" | "start_review" | "mark_unreadable";

export interface ReviewDecisionResponse {
  id: UUID;
  field_extraction_id: UUID | null;
  document_classification_id: UUID | null;
  action: ReviewAction;
  previous_value: string | null;
  corrected_value: string | null;
  reviewer_user_id: UUID;
  note: string | null;
  created_at: ISODateTime;
}

export interface ReviewHistoryResponse extends PaginatedResponse<ReviewDecisionResponse> {}

// ============================================================================
// Field Correction/Confirmation
// ============================================================================

export interface FieldCorrectionRequest {
  corrected_value: string;
  note?: string;
}

export interface FieldCorrectionResponse {
  field_extraction_id: UUID;
  corrected_value: string;
  validation_status: string;
  revision: number;
  corrected_at: ISODateTime;
}

export interface FieldConfirmationRequest {
  note?: string;
}

export interface FieldConfirmationResponse {
  field_extraction_id: UUID;
  validation_status: string;
  confirmed_at: ISODateTime;
}

// ============================================================================
// Review History
// ============================================================================

export interface ReviewHistoryResponse extends PaginatedResponse<ReviewDecisionResponse> {}

// ============================================================================
// Document Types Catalog
// ============================================================================

export interface DocumentTypeInfo {
  type: DocumentType;
  label: string;
  description: string;
  schema_name: string | null;
  category: string;
}

export const DOCUMENT_TYPES: DocumentTypeInfo[] = [
  { type: "sales_invoice", label: "Sales Invoice", description: "Invoice issued by a seller to a buyer for goods/services sold", schema_name: "invoice_v1", category: "invoice" },
  { type: "purchase_invoice", label: "Purchase Invoice", description: "Invoice received from a supplier for goods/services purchased", schema_name: "invoice_v1", category: "invoice" },
  { type: "credit_note", label: "Credit Note", description: "Document reducing amount owed by buyer (return, discount, error correction)", schema_name: "credit_note_v1", category: "adjustment" },
  { type: "debit_note", label: "Debit Note", description: "Document increasing amount owed by buyer (additional charges, correction)", schema_name: "debit_note_v1", category: "adjustment" },
  { type: "purchase_order", label: "Purchase Order", description: "Buyer's formal offer to purchase goods/services from a supplier", schema_name: "purchase_order_v1", category: "order" },
  { type: "sales_order", label: "Sales Order", description: "Seller's confirmation of an order from a buyer", schema_name: "sales_order_v1", category: "order" },
  { type: "delivery_challan", label: "Delivery Challan", description: "Document accompanying goods delivery without invoicing", schema_name: "delivery_challan_v1", category: "delivery" },
  { type: "goods_receipt_note", label: "Goods Receipt Note", description: "Buyer's acknowledgment of goods received", schema_name: "goods_receipt_v1", category: "delivery" },
  { type: "proof_of_delivery", label: "Proof of Delivery", description: "Carrier/recipient confirmation of delivery completion", schema_name: "proof_of_delivery_v1", category: "delivery" },
  { type: "receipt", label: "Receipt", description: "Acknowledgment of payment received", schema_name: "receipt_v1", category: "payment" },
  { type: "bank_statement", label: "Bank Statement", description: "Periodic statement of account activity from a financial institution", schema_name: "bank_statement_v1", category: "financial" },
  { type: "payment_confirmation", label: "Payment Confirmation", description: "Confirmation that a payment was initiated or completed", schema_name: "payment_confirmation_v1", category: "payment" },
  { type: "expense_document", label: "Expense Document", description: "Employee expense report or reimbursement request", schema_name: "expense_v1", category: "expense" },
  { type: "contract", label: "Contract", description: "Legally binding agreement between parties", schema_name: "contract_v1", category: "legal" },
  { type: "service_agreement", label: "Service Agreement", description: "Agreement defining terms of service provision", schema_name: "service_agreement_v1", category: "legal" },
  { type: "other_business_document", label: "Other Business Document", description: "Business document not matching other categories", schema_name: null, category: "other" },
  { type: "unknown", label: "Unknown / Unclassified", description: "Document could not be classified", schema_name: null, category: "unknown" },
];

// ============================================================================
// Error Codes
// ============================================================================

export const TRUTHOCR_ERROR_CODES = {
  DOCUMENT_NOT_ELIGIBLE: "document_not_eligible",
  JOB_ALREADY_EXISTS: "job_already_exists",
  JOB_NOT_FOUND: "job_not_found",
  INVALID_JOB_STATE: "invalid_job_state",
  PROVIDER_ERROR: "provider_error",
  PROVIDER_RATE_LIMIT: "provider_rate_limit",
  PROVIDER_TIMEOUT: "provider_timeout",
  PROVIDER_CONFIGURATION: "provider_configuration",
  PROVIDER_UNAVAILABLE: "provider_unavailable",
  EXTRACTION_ERROR: "extraction_error",
  VALIDATION_ERROR: "validation_error",
  REVIEW_ERROR: "review_error",
  SCHEMA_ERROR: "schema_error",
  PREPROCESSING_ERROR: "preprocessing_error",
  UNSUPPORTED_FORMAT: "unsupported_format",
  DOCUMENT_TOO_LARGE: "document_too_large",
  COST_LIMIT_EXCEEDED: "cost_limit_exceeded",
} as const;

export type TruthOCRErrorCode = typeof TRUTHOCR_ERROR_CODES[keyof typeof TRUTHOCR_ERROR_CODES];