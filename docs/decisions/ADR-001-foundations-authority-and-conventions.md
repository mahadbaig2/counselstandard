# ADR-001: Foundations, Authority, Module Boundaries, and Numbering Conventions

**Status:** Accepted baseline for Milestone P00  
**Date:** 12 October 2026  
**Author:** Mahad  
**Scope:** Architecture baseline, Pilot Service, Role Authorities, Schema Conventions, and Deployment Boundaries

---

## 1. Context and Problem Statement
SAK OS is a modular CRM and operational platform for SAK Law Chamber and associated business portfolios. The system must support staff via a web interface, as well as AI assistants (Claude Desktop and ChatGPT) connecting via an authenticated Remote Model Context Protocol (MCP) server. Before implementing vertical slices, the platform requires an agreed baseline for authority, data ownership, schema naming, numbering conventions, and deployment separation.

---

## 2. Decisions

### 2.1 Pilot Service Scope (P00-T02)
- **Initial Service:** *Chamber Legal Consultation & Service Intake* (covering immigration and chamber matters).
- **Intake Boundaries:** Captures intake requests, contacts, channels, qualification facts, and next actions.
- **Exclusions for Pilot:** Autonomous legal advice, automatic fee quotes, live bank transactions, and autonomous case closure are strictly out of scope.

### 2.2 Roles and Authority Mapping (P00-T02)
- **Business Sponsor / Management (Kashif Ahmad):** Authorised to review portfolio metrics, assign high-level owners, approve fee proposals, and execute management decisions.
- **Intake & Business Development Staff:** Authorised to capture enquiries, record contact channels, propose next actions, and schedule meetings within standard guidelines. No independent legal fee quotation or case acceptance authority.
- **System Maintainer & Developer (Mahad):** Authorised for system configuration, deployment, migration verification, and adapter maintenance. System administration credentials do not grant authority to approve legal or financial commitments.

### 2.3 Numbering and Legacy Cutover Rules (P00-T02, P00-T04)
- **Primary Keys:** All database entities use UUIDv4 (`id`) as canonical internal primary keys.
- **Human-Readable Identifiers:**
  - Production Enquiries: Formatted as `ENQ-YYYY-XXXX` (e.g., `ENQ-2026-0001`).
  - Production Contacts: Formatted as `CON-YYYY-XXXX`.
  - Fictional Fixtures / Test Records: Strictly prefixed with `TEST-` (e.g., `TEST-ENQ-0001`, `TEST-CON-0001`) with explicit flag `is_test: true`.
- **Legacy Asana References:** Existing Asana task GIDs and legacy enquiry codes are recorded in an `external_mappings` table. They are preserved and queryable, but never used as database primary keys.
- **Cutover Discipline:** SAK OS does not allocate production numbers to test scenarios or claim authority over legacy records without documented cutover approval.

### 2.4 Canonical Data Ownership and Module Boundaries (P00-T04)
| Data Domain | Canonical System of Record | SAK OS Role |
| :--- | :--- | :--- |
| Contacts & Enquiries | SAK OS PostgreSQL Database | Canonical truth for identity, stage, next action, and audit log. |
| Work Execution | Asana | SAK OS creates linked work tasks and synchronises owned status fields. |
| Evidence & Documents | SharePoint | SAK OS stores hashes, metadata, version pointers, and checklist state. |
| Financial Transactions | Approved Accounting System | SAK OS manages claims, verification queues, and invoice requests; no shadow ledger. |

### 2.5 Staging and Production Separation (P00-T05)
- **Environments:** Two isolated runtime tiers: `staging` and `production` (with local/CI `test` environment).
- **Secret Management:**
  - Secrets are provided strictly via environment variables.
  - `.env` files are ignored in `.gitignore`. `.env.example` contains placeholders only.
  - Runtime configuration validator (`apps/api/core/config.py`) validates required keys at startup and fails fast if secrets are missing.
  - Test/placeholder credentials are explicitly forbidden in `production` environment mode.
- **Data Protection:** Test runs and fictional fixtures never write to production databases or trigger live external notifications.

---

## 3. Consequences
- All subsequent modules (P01 through P17) inherit these conventions without diverging.
- AI tools and web interfaces will interact with the same underlying services enforcing identical role boundaries.
