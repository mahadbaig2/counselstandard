# Counsel Standard repository clearance — 30 November 2026

This is a source-tree audit for reusing the code as Counsel Standard. It is not a penetration test, an assurance certificate, or a Git-history rewrite.

## Changes made

- Replaced product docs, tasks, design guidance, and runbooks with the SaaS requirements and current build status. Removed old customer-specific release notes, deployment instructions, connector guides and brand artwork.
- Removed former customer branding, project and test identity strings from tracked source, tests, examples, fixtures and generated fictional PDFs. Replaced the fixed Asana project/workspace/assignee IDs and form signatures with synthetic test values.
- Removed an old single-deployment environment-sync tool, its related tests, a fixed OAuth audience hook, and a former website retry worker. The shared website and external application integrations are still gated and require per-firm implementation.
- Removed a tracked Supabase MCP project reference and copied provider skill files from the repository. The current development MCP configuration contains only local tools.
- Removed fake “connected” integrations and assistant statuses. The inherited scripted assistant endpoint returns 503 pending firm-scoped replacement. Automation examples are labeled fictional.
- Removed a hard-coded Neon Auth origin from Render configuration. It must be supplied securely for an isolated demo environment.

## Checks performed

- Searched tracked source and current Markdown for the former customer name, product name, legacy deployment hosts, specific provider IDs and project reference; no matches remain in the working tree after cleanup.
- Checked for common token/private-key patterns in tracked files. The matches were synthetic database URLs in tests; no active token was established by that pattern scan. This is not a complete secret scan.
- Regenerated the fictional PDF examples and searched their bytes for former client names.
- Ran lint, typecheck, API tests and a production build. Results and any remaining failures belong in the change report; rerun after edits.

## Remaining boundaries

The Git repository retains historical commits. Removing strings from the current tree cannot erase a secret or customer-specific detail from history, forks, clones, release artifacts or provider logs. An earlier deployment note said an MCP credential had appeared in past tracked configuration. Its current validity is unknown; the owning account should confirm revocation/rotation. Do not force-rewrite shared Git history as a routine documentation change.

The code still contains inherited single-firm data and adapter architecture, Supabase OAuth/migrations and demo-only workflows. They are product build gaps listed in [firm authorization status](product/firm-authorization.md) and [PRD.md](../PRD.md), not evidence of production tenant isolation. No real customer data or provider account should be connected before the relevant release gates pass.
