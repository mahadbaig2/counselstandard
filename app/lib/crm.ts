import { staffHeaders } from "./auth";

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
  contact_name: string;
  contact_phone: string | null;
  contact_email: string | null;
  service_name: string | null;
  service_code: string | null;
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
  primary_phone: string | null;
  primary_email: string | null;
  preferred_language: string;
  relationship_type: string;
  is_test: boolean;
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

export const stages = [
  "new",
  "contact_in_progress",
  "qualification_pending",
  "qualified_ready_for_meeting",
  "meeting_booked",
  "meeting_completed",
  "decision_engagement",
  "closed",
  "identity_review",
  "awaiting_info",
  "assessment",
  "meeting_requested",
];
export function label(value: string) {
  return value.replaceAll("_", " ").replace(/^\w/, (c) => c.toUpperCase());
}
export function initials(name: string) {
  return name
    .split(/\s+/)
    .map((part) => part[0])
    .slice(0, 2)
    .join("");
}
export function dateTime(value: string) {
  // SQLite serializes UTC timestamps without an offset; PostgreSQL includes it.
  const utc = /(?:Z|[+-]\d{2}:\d{2})$/.test(value) ? value : `${value}Z`;
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Karachi",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(utc));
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
  userId?: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers);
  if (path.startsWith("/api/")) {
    const auth = await staffHeaders(userId);
    auth.forEach((value, key) => headers.set(key, value));
  }
  if (options.body) headers.set("Content-Type", "application/json");
  const response = await fetch(path, {
    ...options,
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
