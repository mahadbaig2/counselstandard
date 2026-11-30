# Counsel Standard product design

This is the target design system for a global legal CRM SaaS, subject to customer validation. Product language is professional, calm and direct. Counsel Standard is the software vendor; a connected firm is a distinct entity and its client communication must use that firm's name and approved policies.

## Experience

- Present the selected firm's identity, current record, owner and next action clearly. Never mix firms in a view.
- Use one consistent workspace shell, legible tables, focused action panels and usable mobile inbox screens.
- Make authorization, sync status, source freshness and AI draft/approval state visible. A queued provider action is not a completed send.
- Provide real empty, loading, denied, degraded and reconnect states. Static demo numbers cannot appear as live metrics.
- Follow WCAG 2.2 AA for core flows: keyboard navigation, focus, contrast, form errors, readable timestamps and screen reader status.

## Brand direction

The current app uses several inherited visual systems. Consolidate them into one Counsel Standard palette and type scale before marketing launch. Prefer restrained neutral surfaces, precise typography and a confident accent; do not carry over a former firm's logo, colors or office identity by default. The [current UI brief](docs/product/stitch-ui-brief.md) lists the target screens and states. The current CSS requires a deliberate product-wide token pass before release.

## Information architecture

Overview; Contacts; Enquiries; Inbox; Matters; Documents; Assistant and approvals; Integrations and health; Team and permissions; Billing and support. The first release implements the subset in [PRD.md](PRD.md); hide or label planned capabilities honestly. Firm setup should have a clear progress state and a test action for each real integration.
