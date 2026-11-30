# Local development

Requirements: Node.js 22+, Python 3.12. Use fictional test data only.

```sh
npm run setup
npm run dev:all
```

The UI is at http://localhost:3000 and FastAPI docs at http://127.0.0.1:8000/docs. The setup script creates an ignored `.env` if none exists. Local SQLite and fixture sign-in are for development, not customer identity. Set provider flags only in isolated, specifically authorized environments.

Verification commands: `npm run lint`, `npm run typecheck`, `npm run test:api`, `npm run build`, and `npm run test:ui` for affected browser journeys. Record actual failures before expanding scope. For a fresh Neon staging database, review the [configuration guide](counsel-standard-configuration.md); the inherited SQL migrations need architecture review, not blind reuse for production.

Never commit `.env`, real provider tokens, customer documents or chat exports. A local fixture or mock response does not prove a firm connection works.
