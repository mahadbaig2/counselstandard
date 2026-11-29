# Counsel Standard

Counsel Standard is a CRM for law firms under development. The application inherited a single-firm pilot. See [firm authorization and launch gaps](docs/product/firm-authorization.md) for current behavior. See the [Counsel Standard configuration guide](docs/runbooks/counsel-standard-configuration.md) for dedicated staging. The material below describes the pilot and its former deployment.

<p align="center">
  <img src="docs/assets/sak-os-banner.svg" alt="SAK OS — The connected legal workspace" width="100%" />
</p>

<p align="center">
  <a href="https://github.com/saklawchamber/sak_os/actions/workflows/ci.yml"><img src="https://github.com/saklawchamber/sak_os/actions/workflows/ci.yml/badge.svg" alt="CI status" /></a>
  <img src="https://img.shields.io/badge/Next.js-16-281523?logo=nextdotjs" alt="Next.js 16" />
  <img src="https://img.shields.io/badge/FastAPI-Python_3.12-28594d?logo=fastapi&amp;logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Supabase-Postgres_%2B_pgvector-28594d?logo=supabase&amp;logoColor=white" alt="Supabase and pgvector" />
  <img src="https://img.shields.io/badge/Status-Controlled_pilot-a77c4e" alt="Controlled pilot" />
</p>

<p align="center">
  <strong>One enquiry. One conversation history. A clear next action.</strong><br />
  SAK Law Chamber's operational workspace connects client intake, staff workflows and carefully scoped AI assistance.
</p>

<p align="center">
  <a href="https://sak-os.vercel.app/">Open workspace</a> ·
  <a href="#the-system">Architecture</a> ·
  <a href="#run-it-locally">Get started</a> ·
  <a href="docs/runbooks/automatic-replies-and-rag.md">Agents &amp; knowledge</a> ·
  <a href="TASKS.md">Roadmap</a>
</p>

---

## A workspace built around the enquiry

| Workspace | What it does |
| :--- | :--- |
| **Management dashboard** | Intake outcomes, urgent next actions, approvals and operational health. Live and synthetic cohorts stay distinct. |
| **Intake & client records** | Contacts, ownership, qualification, meetings, next actions and auditable changes. |
| **WhatsApp inbox** | Conversation timelines, automatic routine replies, delivery tracking and staff takeover. |
| **Agent control** | Reception, refusal, CRM, knowledge and casework specialists routed through LangGraph and a supervisory policy. |
| **Knowledge workspace** | Source review, chunking, embeddings, Supabase vector search, retrieval previews and source retirement. |
| **Staff & access** | Supabase sign-in, onboarding, management-controlled roles and permissions. |
| **Connected work** | Asana tasks and verified SharePoint document filing through Composio; authenticated CRM MCP access. |

## The system

[![SAK OS architecture: WhatsApp, Railway API and MCP server, LangGraph agents, Supabase, Composio, Asana and SharePoint](docs/assets/sak-os-architecture.png)](docs/assets/sak-os-architecture.png)

[Open the full-size architecture diagram](docs/assets/sak-os-architecture.png).

The diagram describes the architecture, not live service health. File synchronisation has been verified in the pilot; the complete real-ad-to-delayed-PDF journey still requires acceptance. Public intake remains restricted to the pilot.


**Vercel serves the interface. Railway runs the API and durable workers. Supabase holds records, checkpoints and vectors.** WhatsApp uses Meta directly in both directions. The active path has no production dependency on n8n, ngrok or Vercel Workflows.

### Useful automation, with a defined boundary

- Greetings and routine information requests can receive an automatic clarification.
- Company answers use approved source excerpts, with source versions recorded and checked again before sending.
- Unknown questions, legal advice and individual case decisions go to staff. Acknowledging a handoff does not promise an answer or a booking.
- Staff takeover stops queued automatic responses. Durable job keys prevent duplicate replies; uncertain send outcomes go to review.
- Documents are extracted before analysis. The deployed fallback uses PDF text extraction and CPU OCR; Baidu GPU OCR remains optional and undeployed.

### Knowledge lifecycle

```text
Source text / approved SharePoint document
       ↓
Draft → Management review → Embeddings → Private vector index
                                         ↓
Question → Semantic retrieval → Evidence check → Reply or escalation
```

The repository includes **fictional knowledge fixtures** for isolated testing. Mock knowledge is disabled in the hosted pilot; approved company knowledge is used for retrieval. Updating a source removes its approval; retiring it excludes it immediately. Embedding calls use the configured provider and may incur usage charges; this pipeline needs no GPU hosting.

## Run it locally

**Requirements:** Node.js 22+ and Python 3.12.

```sh
npm run setup
npm run dev:all
```

Open [localhost:3000](http://localhost:3000) for the workspace and [localhost:8000/docs](http://127.0.0.1:8000/docs) for the API explorer.

Setup installs dependencies, prepares `.venv`, and creates an ignored local `.env` without replacing existing settings. Local development uses fictional fixtures and SQLite; hosted vector search and checkpoints require PostgreSQL. On Windows, use `npm.cmd` if PowerShell blocks the npm wrapper.

<details>
<summary><strong>One configuration source</strong></summary>

Put credentials in the ignored root **`.env`**, never in `.env.example`.

```sh
npm run env:sync                 # Preview setting names only
npm run env:sync -- --apply      # Apply to appropriate hosted services
npm run env:watch                # Optional sync while this local process runs
```

The sync routes settings to the services that need them. It does not copy all secrets into the frontend. Saving `.env` alone does not update hosted services unless the watcher is running. Platform login, valid credentials and successful deployment are still required.

See the [configuration guide](docs/runbooks/environment-sync.md) for validation, destinations and pilot restrictions.

</details>

<details>
<summary><strong>Quality checks</strong></summary>

```sh
npm run test:api
npm run lint
npm run typecheck
npm run build
npm run test:ui
```

Tests use isolated fictional data. Browser checks cover staff access, intake, responsive layouts, accessibility and inbox loading. Hosted smoke tests are recorded separately in [release evidence](docs/releases/).

</details>

## Pilot status

| Area | Current boundary |
| :--- | :--- |
| WhatsApp | Meta test number and explicitly authorised recipients; automatic replies are configurable. |
| Knowledge | Private vector pipeline for approved company knowledge; hosted mock knowledge is disabled. |
| Asana | Writes restricted to the designated test project. |
| SharePoint | Original documents and inspection PDFs filed in Mahad / SAK OS Campaign Testing; upload/download verification passed in the pilot. |
| Legal work | Drafts and escalation support, with professional decisions retained by staff. |
| Production rollout | Requires business-number readiness, durable Meta credentials and real-client acceptance. |

This is an evolving operational pilot, **not a claim that every workflow in the product plan is production-ready**.

## Inside the repository

```text
app/                     Next.js workspace, inbox and profile
apps/api/                FastAPI, CRM services, agents and provider workers
apps/mcp/                Authenticated assistant tools
apps/ocr_worker/         Optional Baidu OCR worker
supabase/migrations/     Versioned database changes
fixtures/                Fictional CRM and knowledge examples
scripts/                 Setup, configuration sync and operations
tests/                   Backend and browser verification
docs/                    Architecture, runbooks and release evidence
```

## Read the next chapter

| Guide | Purpose |
| :--- | :--- |
| [Local development](docs/runbooks/local-development.md) | Installation, tools and MCP setup |
| [Deployment](docs/runbooks/deployment.md) | Vercel, Railway and database operations |
| [Environment sync](docs/runbooks/environment-sync.md) | One-file configuration and hosted updates |
| [Automatic replies & RAG](docs/runbooks/automatic-replies-and-rag.md) | Response policy, knowledge ingestion and mock testing |
| [OAuth connections](docs/runbooks/oauth-connections.md) | Staff identity and assistant access |
| [Product scope](PRD.md) · [Tasks](TASKS.md) · [Design](DESIGN.md) | Requirements, delivery gates and visual language |

---

<p align="center"><strong>SAK OS</strong><br /><sub>Built for SAK Law Chamber · Designed for accountable work.</sub></p>
