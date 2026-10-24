# SAK OS — UI brief for Google Stitch

## Product and status

Design a responsive, accessible staff workspace for **SAK Law Chamber** called **SAK OS**. Its purpose is to turn WhatsApp, Asana-form, website, phone, email and referral enquiries into one owned CRM record, move that record through intake and meetings, coordinate staff work, and give management a trustworthy view of outcomes. This is a professional legal-services operations tool, not a public chatbot or an eligibility decision engine.

**Important status distinction:** The existing system already has staff sign-in/invitations, contact and enquiry records, a synthetic WhatsApp-to-CRM-to-Asana-test-project path, an inbox and agent-control foundation, integration jobs, audit records, and basic metrics. The specialist agent drafts, outbound Meta messaging, document OCR, SharePoint document sync, live website intake, and production WhatsApp rollout are not all active or accepted. Design their screens and disabled/pending states without presenting them as live achievements. Use synthetic sample data only in mockups.

## People and permissions

- **Intake officer (Mahad for the current pilot; Hazika in the proposed operating model):** owns new enquiries, contact attempts, qualification, follow-ups, handoff to meeting staff.
- **Meeting professional / coordinator:** receives a qualified referral, confirms a meeting, records its outcome and next step.
- **Lawyer / caseworker:** reviews refusal evidence and legal drafts, takes responsibility for advice and case decisions.
- **Management / admin:** invites staff, assigns roles, approves consequential changes and outbound communications, reviews exceptions and business metrics.
- **System worker and AI agents:** create auditable internal suggestions and jobs under limited permissions. They are never shown as human staff or as final decision-makers.

## Information architecture and screens

1. **Sign-in and staff onboarding.** Clear sign-in, invitation acceptance, password recovery, account state and access-error screens. Link to public Privacy notice and Terms. Profile holds personal details and role-aware staff management.
2. **Home / management dashboard.** Show new enquiries, contacted leads, qualified leads, meetings booked and held, conversions, overdue next actions, pending approvals, failed integrations, webhook health and agent activity. Every number needs a date range and definition; do not count duplicate Asana tasks as enquiries. Distinguish synthetic pilot from live records. Empty rates should show “—” with a reason, not 0%.
3. **Unified intake queue.** Search and filter by source, owner, stage, urgency, due date, duplicate-review status and test/live status. Show the next action and accountable owner in each row. Make unowned and overdue enquiries prominent.
4. **Contact and enquiry detail.** One canonical enquiry ID; identity and contact channels; source links; eight-stage timeline; qualification checklist; call/message history; meetings; documents; Asana work task; SharePoint document link when available; next action; ownership and audit trail. Highlight uncertainty and source provenance. Offer explicit merge/review for ambiguous duplicates, never a silent merge.
5. **WhatsApp inbox.** Conversation list, message timeline, delivery status, attachments, linked contact/enquiry, staff assignment, handoff/takeover, reply composer and approval state. Separate incoming, internal draft, approved, queued, sent, delivered and failed states. Do not imply a draft was sent. A human must authorize important outbound messages.
6. **Agent control centre.** Reception, refusal, CRM, knowledge and casework runs with a supervisor review stage. Show current status, evidence links, tools used, elapsed time, failures and retry history. Approval queue allows a permitted reviewer to edit, approve, reject or request changes. Refusal analysis remains a lawyer-reviewed draft.
7. **Documents and refusal intake.** Attachment metadata, OCR extraction status, source-page references, document classification, missing evidence and review state. The OCR layer is Baidu Unlimited-OCR when a GPU worker is available, with bounded CPU OCR as a fallback; extracted text is not automatically accepted as correct. Present an obvious human correction path.
8. **Meetings and engagement.** Referral summary, proposed and confirmed times, attendee, agenda, meeting outcome, next action, management-approved scope/fees and a clear casework handoff. Do not equate qualified with legal eligibility or booked with attended.
9. **Integrations and operations.** Connection health for Meta, Asana via Composio, SharePoint via Composio, CRM database and model/OCR services. Show per-event status, retry, conflict review, webhook delivery, job backlog, configuration warnings and last successful sync. Expose safe operational controls, never tokens or secrets.
10. **Knowledge and settings.** Approved service answers with source, version, reviewer, approval date and expiry; role management; notification preferences; audit access; configuration status. Changing an external source should return knowledge to review.
11. **Public legal pages.** Readable, mobile-friendly Privacy notice and Terms and conditions, accessible without signing in.

## Canonical journey

**Received → identity check → contact in progress → qualification pending → qualified/ready for meeting → meeting booked → meeting completed → decision/engagement → closed or converted.** Urgency, missing documents, conflict concerns and possible duplicates are flags or exception queues, not extra pipeline columns. Each transition records who or what initiated it, when, why and the source evidence. Every open enquiry needs an owner and next-action date. Closing needs a reason. Conversion means engagement/casework handoff; it is not a synonym for ordinary closure.

The proposed service targets for the pilot are 10 calendar minutes for first contact on the currently approved Mahad synthetic workflow. Other targets should remain configurable and clearly labelled as proposed until management approves them. Urgent legal deadlines need immediate human escalation, not an automated legal response.

## Integration and data behavior

SAK OS/PostgreSQL is the source of truth for contacts, enquiries, ownership, stages, follow-ups, meetings, approvals and audit history. Meta Cloud API provides the single direct WhatsApp inbound callback and, when enabled, controlled outbound sending; production must not depend on n8n or ngrok. The deployed API is currently on Railway and the frontend on Vercel; the callback can remain on Railway. Asana and SharePoint actions go through configured Composio accounts. Asana retains task history and work assignment; SharePoint owns document bytes/versions; SAK OS stores their stable IDs, links and sync state. Sync is prompt eventual consistency, so show pending, synced, failed and needs-review states. Never imply a cross-system write is instantaneous or atomic.

For now, **only Asana test project `1219479760596050` is authorized for changes**. SharePoint writes remain disabled; the existing Mahad HR test folder is not a production client-evidence location. The Meta app is **SAK OS Intake Pilot (`1626907418837244`)**. Its test-number ingress has been verified, but app publication, a real business number and real-client messaging require separate acceptance. Never display real client data in design examples.

## Agent behavior and safety in the interface

The planned LangGraph router directs a conversation to reception, refusal, CRM, knowledge or casework specialists, then to a supervisory review. Agents can classify, summarize, retrieve approved facts and prepare drafts. They must not silently give legal advice, invent case status, approve fees, send a consequential message, or mutate external systems without the appropriate permission. Present the difference between “AI suggestion,” “staff approved,” and “completed external action” in both wording and color. Every suggested action needs evidence and a visible reviewer. Human takeover must pause new drafts while preserving inbound messages.

## Visual and interaction direction

Create a calm, premium legal-operations interface using the existing SAK OS plum/ivory identity: warm ivory surfaces, deep plum for primary actions, restrained secondary accents, legible dark text, Newsreader-like editorial headings and Inter-like interface text. Prioritize dense but readable tables and clear status chips. Avoid a marketing landing-page layout for the staff workspace. Use a left navigation on desktop and a compact navigation pattern on mobile. The highest-priority action, next owner and due time should be visible without opening a detail view. Keep the conversation and enquiry context side by side on wide screens; stack them sensibly on mobile.

Produce desktop and mobile designs for the dashboard, intake queue, enquiry detail, WhatsApp inbox, approval review, integration health, staff profile/management, sign-in and public legal pages. Include realistic **synthetic** states: empty, loading, permission denied, overdue, duplicate review, provider outage, unsent draft, failed send, human takeover and not-yet-connected integration. Accessible labels, keyboard navigation, visible focus, sufficient color contrast and text labels alongside color are required.

## Copy-ready request for Stitch

Design SAK OS, a responsive internal CRM for SAK Law Chamber. The product unifies WhatsApp, Asana form, website and staff enquiries into one auditable intake record, with contact matching, owner and next action, qualification, meetings, engagement, a WhatsApp inbox, human-reviewed AI drafts, documents/OCR, integration health and management analytics. Use the detailed information architecture and status rules above. Show only synthetic example people and enquiries. Visually distinguish implemented, pilot, disabled and planned capabilities. Use warm ivory, deep plum, refined editorial headings and compact accessible operational components. Generate desktop and mobile screens for dashboard, intake queue, enquiry detail, inbox, approval queue, agent monitoring, integration operations, profile/staff management, sign-in, privacy and terms. Do not invent live KPI values, imply that an AI draft was sent, or present qualification as legal advice.
