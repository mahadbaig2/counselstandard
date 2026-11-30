# Counsel Standard architecture and boundaries

The Next.js frontend calls a FastAPI business API. Postgres is the target source of truth for firm-owned CRM records. Durable jobs handle callbacks and external work. Meta handles WhatsApp delivery; Composio mediates supported firm-granted application accounts. An AI assistant and MCP clients use the same authorized business operations as the UI.

| Boundary | Requirement before real firm use |
| --- | --- |
| Identity | Verified user membership, explicit firm selection, role and assignment check |
| Records | Firm ID on rows, constraints, search, files, vectors, audit and exports |
| Provider callback | Signature validation, trusted resource-to-firm mapping, deduplication and durable capture |
| External write | Actor authority, scoped grant, idempotency, reconciliation and visible outcome |
| AI and MCP | Firm-scoped retrieval, untrusted content treatment, approval and revocation |
| Hosting | Isolated environments, secrets, tested restore and operational alerts |

The firm-scoped workspace stack (`app/workspaces/` and `apps/api/routers/workspace*.py`) enforces `organization_id` at both the FastAPI `scope()` layer and PostgreSQL `FORCE ROW LEVEL SECURITY` (`counsel.organization_id`). Per-firm provider tokens are encrypted at rest with Fernet (`PROVIDER_ENCRYPTION_KEY`), and background jobs (`workspace_jobs.py`) verify active connection and unrevoked resource grant state before execution. The inherited single-firm pilot stack is disabled when `LEGACY_PILOT_ENABLED=false` and `NEXT_PUBLIC_LEGACY_PILOT_ENABLED=false`. Live provider connections (Meta, Composio, scanner, email) remain behind adapters pending staging/production verification; see [release-evidence.md](release-evidence.md) and [PRD.md](../PRD.md).
