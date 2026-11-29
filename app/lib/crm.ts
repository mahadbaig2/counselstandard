import { browserAuth, staffHeaders } from "./auth";

export interface StaffUser {
  id: string;
  name: string;
  role_id: string;
  email: string;
}
export interface UserContext {
  id: string;
  name: string;
  role_id: string;
  permissions: string[];
}
export interface Service {
  id: string;
  code: string;
  name: string;
}
export interface Enquiry {
  id: string;
  display_id: string;
  contact_id?: string;
  contact_name: string;
  contact_phone: string | null;
  contact_email: string | null;
  contact?: { id?: string; name?: string; phone?: string; email?: string };
  service_name: string | null;
  service_code: string | null;
  service?: { id?: string; name: string; code: string };
  original_request: string;
  extracted_summary: string | null;
  confirmed_facts: Record<string, unknown>;
  stage: string;
  disposition: string | null;
  closure_reason: string | null;
  qualification_summary: string | null;
  meeting_at: string | null;
  meeting_outcome: string | null;
  management_decision: string | null;
  decision_outcome: string | null;
  priority: string;
  owner_id: string | null;
  owner_name: string | null;
  owner?: { id?: string; name: string };
  next_action: string | null;
  next_action_due: string | null;
  source_channel: string;
  version: number;
  is_test: boolean;
  created_at: string;
}
export interface Contact {
  id: string;
  display_id: string;
  full_name: string;
  name?: string;
  primary_phone: string | null;
  phone?: string | null;
  primary_email: string | null;
  email?: string | null;
  preferred_language: string;
  relationship_type: string;
  is_test: boolean;
  created_at?: string;
}
export interface AuditEvent {
  id: string;
  actor_name: string;
  client_surface: string;
  operation: string;
  correlation_id: string;
  timestamp: string;
}
export interface Health {
  status: string;
  environment: string;
  database: { status: string; engine: string };
  version: string;
}

export interface EnquiryDocumentItem {
  id: string;
  enquiry_id: string;
  file_name: string;
  file_size_bytes: number;
  mime_type: string;
  sha256: string | null;
  state: string;
  extraction_state: string;
  filing_state: string;
  report_state: string;
  extracted_text: string | null;
  assessment_text: string | null;
  report_text: string | null;
  pages_data?: { page: number; title?: string; text: string }[];
  sharepoint_web_url: string | null;
  last_error: string | null;
  technical_error?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ReviewItem {
  id: string;
  type: "document_problem" | "communication_approval" | "integration_recovery" | "ambiguous_identity";
  type_label: string;
  reason: string;
  technical_details?: string | null;
  reference: string;
  enquiry_id?: string;
  document_id?: string;
  approval_id?: string;
  job_id?: string;
  target_name: string;
  draft_body?: string;
  owner_name: string;
  created_at: string;
  permitted_actions: string[];
  status: string;
}

export interface KnowledgeItem {
  id: string;
  title: string;
  source_path: string;
  content: string;
  state: "draft" | "approved" | "retired";
  approved_by?: string;
  approved_at?: string;
  synced_at?: string;
}

export const canonicalStages = [
  "new",
  "contact_in_progress",
  "qualification_pending",
  "qualified_ready_for_meeting",
  "meeting_booked",
  "meeting_completed",
  "decision_engagement",
  "closed",
] as const;

export const stageLabels: Record<string, string> = {
  new: "New",
  contact_in_progress: "Contact in progress",
  qualification_pending: "Qualification pending",
  qualified_ready_for_meeting: "Ready for meeting",
  meeting_booked: "Meeting booked",
  meeting_completed: "Meeting completed",
  decision_engagement: "Decision & Engagement",
  closed: "Closed",
  identity_review: "Identity review",
  awaiting_info: "Awaiting info",
  assessment: "Assessment",
  meeting_requested: "Meeting requested",
};

export const stages = [
  ...canonicalStages,
  "identity_review",
  "awaiting_info",
  "assessment",
  "meeting_requested",
];

export function label(value: string) {
  if (stageLabels[value]) return stageLabels[value];
  return value.replaceAll("_", " ").replace(/^\w/, (c) => c.toUpperCase());
}

export function initials(name: string) {
  return name
    .replace(/\s*\(Legacy Alias\)/i, "")
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .map((part) => part[0].toUpperCase())
    .slice(0, 2)
    .join("");
}

export function formatChannel(value: string | null | undefined): string {
  if (!value) return "Web form";
  const map: Record<string, string> = {
    whatsapp: "WhatsApp",
    web_form: "Web form",
    staff_entry: "Staff entry",
    phone: "Phone",
    email: "Email",
    in_person: "In person",
  };
  return map[value.toLowerCase()] || label(value);
}

export function shortFileName(fileName: string | null | undefined): string {
  if (!fileName) return "Document.pdf";
  const map: Record<string, string> = {
    "Shareholders_Agreement_Extract_Executed.pdf": "Shareholders Agreement Extract.pdf",
    "Notice_Section_146_Scan_Blurry.pdf": "Section 146 Notice (Scan).pdf",
    "Personal_Self_Assessment_Tax_Return_2025.pdf": "Self Assessment Tax Return 2025.pdf",
    "Environmental_Audit_Submission_Bundle.pdf": "Environmental Audit Bundle.pdf",
  };
  if (map[fileName]) return map[fileName];
  return fileName.replaceAll("_", " ");
}

export function dateTime(value: string | null | undefined, timeZone?: string) {
  if (!value) return "—";
  const utc = /(?:Z|[+-]\d{2}:\d{2})$/.test(value) ? value : `${value}Z`;
  const tz = timeZone || (typeof window !== "undefined" ? localStorage.getItem("alder-timezone") || "Europe/London" : "Europe/London");
  try {
    return new Intl.DateTimeFormat("en-GB", {
      timeZone: tz,
      day: "numeric",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    }).format(new Date(utc));
  } catch {
    return new Date(utc).toLocaleString("en-GB");
  }
}

export function dateOnly(value: string | null | undefined, timeZone?: string) {
  if (!value) return "—";
  const utc = /(?:Z|[+-]\d{2}:\d{2})$/.test(value) ? value : `${value}Z`;
  const tz = timeZone || (typeof window !== "undefined" ? localStorage.getItem("alder-timezone") || "Europe/London" : "Europe/London");
  try {
    return new Intl.DateTimeFormat("en-GB", {
      timeZone: tz,
      day: "numeric",
      month: "short",
      year: "numeric",
    }).format(new Date(utc));
  } catch {
    return new Date(utc).toLocaleDateString("en-GB");
  }
}
export function surfaceLabel(value: string) {
  return (
    (
      {
        claude_mcp: "Updated through Claude",
        chatgpt_mcp: "Updated through ChatGPT",
        ui: "Updated by staff",
        api: "Updated through API",
      } as Record<string, string>
    )[value] || label(value)
  );
}
export async function request<T>(
  path: string,
  userIdOrOptions?: string | RequestInit,
  options: RequestInit = {},
): Promise<T> {
  let userId: string | undefined;
  let init: RequestInit = {};

  if (typeof userIdOrOptions === "string") {
    userId = userIdOrOptions;
    init = options;
  } else if (userIdOrOptions && typeof userIdOrOptions === "object") {
    init = userIdOrOptions;
    userId = undefined;
  }

  const normalizedPath = path.startsWith("/api")
    ? path
    : `/api${path.startsWith("/") ? path : `/${path}`}`;

  const headers = new Headers(init.headers);
  const { neon } = await browserAuth();
  const auth = neon ? new Headers() : await staffHeaders(userId);
  auth.forEach((value, key) => {
    if (!headers.has(key)) headers.set(key, value);
  });
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");

  const destination = neon ? normalizedPath.replace(/^\/api\//, "/api/fictional-crm/") : normalizedPath;
  const response = await fetch(destination, {
    ...init,
    headers,
    cache: "no-store",
  });
  if (!response.ok) {
    if (response.status === 401 && typeof window !== "undefined") {
      window.dispatchEvent(new Event("sak-session-expired"));
    }
    const data = await response.json().catch(() => null);
    const detail = typeof data?.detail === "string" ? data.detail : null;
    if (response.status === 409)
      throw new Error(
        "This record changed since you opened it. Refresh the record before saving again.",
      );
    if (response.status === 403)
      throw new Error("Your account does not have permission for this action.");
    throw new Error(
      detail ||
        "The workspace could not reach the service. Please try again; your changes have been kept.",
    );
  }
  return response.json();
}
