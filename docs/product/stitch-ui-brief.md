# Counsel Standard interface brief

Design a responsive SaaS workspace that a law firm can use daily. The product is Counsel Standard; the signed-in firm's name appears as its workspace identity. Use fictional names and records in design examples.

## Primary journeys

1. Owner signs up, creates a firm, invites staff, sets services and routes a test website enquiry.
2. Owner connects an eligible WhatsApp Business number through Meta authorization and selects Asana projects and SharePoint destinations through per-firm Composio consent.
3. Intake staff sees a new enquiry, matches the contact, assigns a lawyer and sets a next action.
4. Staff takes over a conversation, prepares a reply, confirms the recipient and sends within provider policy.
5. Lawyer reviews a document and an AI draft with source references, then approves an exact proposal or requests correction.
6. Administrator sees an expired connector, retries a recoverable job and verifies the provider outcome.

## Screens

Signup/invitation, firm switcher, onboarding checklist, overview, contacts, enquiry queue/detail, shared WhatsApp inbox, minimal matter/documents, assistant/approval, integration health, team/settings, billing/support. Include mobile inbox and desktop work views.

## Interface rules

- Show owner, status, due time, source and last verified time close to the relevant record.
- Distinguish draft, queued, sent, delivered, failed and unknown. Never show static “connected” state or fabricated metrics.
- Separate original client text, model-suggested fields and staff-confirmed facts.
- Make empty, loading, access denied, degraded, reconnect and retry states usable.
- Keep the tone measured, contemporary and credible. Use neutral surfaces, clear type and one confident action accent. Accessibility target: WCAG 2.2 AA for core flows.

The visual direction is in [DESIGN.md](../../DESIGN.md). Feature scope and release gates are in [PRD.md](../../PRD.md).
