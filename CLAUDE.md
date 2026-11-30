# Counsel Standard development context

Read [PRD.md](PRD.md), [TASKS.md](TASKS.md), [firm authorization status](docs/product/firm-authorization.md) and [local development](docs/runbooks/local-development.md) before changing behavior. Follow [AGENTS.md](AGENTS.md) for the installed Next.js version.

The existing CRM is not tenant-safe simply because firm memberships exist. Local and hosted demo records are fictional. No live provider connection is established by a UI badge or mock test. Keep tenant checks, human approval, idempotency and auditable outcomes in shared backend operations. Update docs and checks alongside every working increment, and push as work progresses.
