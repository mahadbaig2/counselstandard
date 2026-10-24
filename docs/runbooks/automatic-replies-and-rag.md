# Automatic replies and Supabase vector knowledge

## Current pilot

Routine text enquiries can be answered automatically. The existing two-recipient
allowlist, Meta test phone and Asana test project restrictions still apply.
An unknown answer or consequential legal question produces an automatic handoff
acknowledgement and a staff review item. It does not send a legal draft.
Attachments continue through OCR and professional review.

The message worker has a separate lane from Asana jobs and reconciliation.
The inbox loads conversations independently of statistics, skips full knowledge
downloads, refreshes while visible every ten seconds, and retains visited
conversation messages in component memory while refreshing them.

## Configuration

The ignored root `.env` is the configuration source. These values sync only to Railway:

```dotenv
AGENT_AUTO_REPLY_ENABLED=true
AGENT_AUTO_REPLY_START_AT=2026-10-17T00:00:00+00:00
RAG_ENABLED=true
RAG_MOCK_ENABLED=true
EMBEDDING_API_URL=https://api.openai.com/v1/embeddings
EMBEDDING_API_KEY=
EMBEDDING_MODEL=text-embedding-3-small
RAG_MIN_SIMILARITY=0.35
```

Set the activation time to the actual rollout time, not the example. Older
events retain the original staff-review behavior. Existing pending drafts are
not automatically approved. Disable `AGENT_AUTO_REPLY_ENABLED` and apply the
environment sync to pause automatic sends, including queued ones.

For the official OpenAI embedding endpoint, a blank `EMBEDDING_API_KEY` reuses
the already configured `AI_MODEL_API_KEY`. Other compatible endpoints require
their own embedding key. Embedding calls can incur provider usage charges.
The database uses 1536-dimensional vectors. Changing the model requires
re-indexing every source; changing dimensions also requires a schema migration.

## Ingest and manage sources

In **Agent control → Approved knowledge**, enter a title, source reference and
text, then save for review. This does not fetch arbitrary URLs. SharePoint text
imports use the existing Composio connection and exact path allowlist, without
writing to SharePoint. Text is limited to 100,000 characters per source.

Management approval chunks the document, creates embeddings and replaces its
index atomically. If embedding fails, approval does not complete. Approved
sources have a **Refresh embeddings** action. Updating content resets approval;
retiring a source excludes it on the next query. A search preview shows the
retrieved text and similarity score. Thresholds are a retrieval filter, not
proof of answer correctness.

Hosted storage is `knowledge_private.chunks` with pgvector, HNSW cosine index,
RLS enabled and all browser-role access revoked. Retrieval joins the live source
approval and SHA-256 version, filters the embedding model, and returns at most
four passages. Only backend staff-authorised routes can ingest or inspect it.

## Mock data

`fixtures/mock_company_knowledge.json` contains three fictional documents.
Mock sources use a `mock:` source reference. They can be retrieved only when
both `RAG_MOCK_ENABLED=true` and the enquiry is synthetic. Any mock-backed
outbound answer is prefixed **TEST ONLY — fictional knowledge**.
Real company information is deliberately not ingested yet.

## Response controls

Simple greetings and requests such as “I need more info about refusals” have
fast clarification responses. Other messages pass through the specialist graph.
Company answers must be exact excerpts from retrieved approved passages; model
output that invents an excerpt or cites a missing passage is rejected. The system
records source IDs and content hashes on the durable send job and rechecks them
before delivery. This first version is extractive RAG, not unrestricted answer
generation.

Unknown questions, legal deadlines, personal eligibility, individual case status
and requested human help are escalated. Staff takeover pauses new agent work
and queued automatic replies. Messages already submitted to Meta cannot be
recalled. A unique event/run/send key and a committed sending marker prevent
automatic retries of an uncertain external send.

## Acceptance checks

1. Send “I need more info about refusals” from an authorised pilot number.
   Expect a clarification without staff approval.
2. Ask “When is your office open?” while mock data is enabled.
   Expect a clearly fictional answer backed by the mock office-hours source.
3. Ask a case-specific appeal deadline question. Expect a handoff acknowledgement
   and a staff review item, never a calculated legal deadline.
4. Retire a source and repeat its question. It must not appear in retrieved evidence.
5. Take over a conversation before its pending automatic send. It must pause.

Before real-client rollout, ingest actual approved sources, disable mock
knowledge, evaluate representative questions, and complete the separate Meta
business-number and durable-credential setup.
