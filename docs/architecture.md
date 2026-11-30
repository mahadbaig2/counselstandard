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

Current firm membership is only an initial boundary. The inherited scripted assistant is disabled pending firm-scoped authorization. The Neon Auth demo uses disposable fictional workspaces; inherited Supabase OAuth and vector code require reconciliation. The [firm authorization status](product/firm-authorization.md) tracks the remaining gaps, and [PRD.md](../PRD.md) defines the target behavior.
