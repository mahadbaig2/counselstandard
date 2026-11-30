# Counsel Standard implementation guide

This repository builds the product in [PRD.md](PRD.md). [TASKS.md](TASKS.md) gives the ordered acceptance gates. Read [AGENTS.md](AGENTS.md) and the relevant installed Next.js guide before changing Next.js files.

## Working rules

- Inspect the current tree and preserve unrelated changes. Deliver small, verified, pushed increments.
- Build from the existing Next.js interface and FastAPI business services. Do not treat the disposable demo as customer storage.
- Every customer-owned operation, external account and AI retrieval must bind to a verified firm and actor. Server and database checks are required; a browser-selected firm is not authority.
- Treat WhatsApp, Composio, email and model outputs as untrusted boundaries. Persist received events before async processing, make writes idempotent, reconcile uncertain sends and expose failure states.
- Separate drafting, approval and execution. Staff retain authority over legal advice, engagement, fees, filings and external communication.
- Use fictional data in tests. Keep secrets and real client content out of source, logs and snapshots.
- Verify local commands and actual provider journeys before marking a release gate done. Record failures and limitations plainly.
- Keep product claims, docs and UI consistent with implemented behavior. No static “connected” badge without a verified grant.

## Useful commands

```sh
npm run setup
npm run dev:all
npm run lint
npm run typecheck
npm run test:api
npm run build
npm run test:ui
```

See [configuration](docs/runbooks/counsel-standard-configuration.md) and [operations](docs/runbooks/operations.md). Do not activate provider sending or import real data until the tenant and connection gates pass.
