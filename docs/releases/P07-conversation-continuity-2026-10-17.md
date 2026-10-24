# Conversation continuity and lead visibility — 17 October 2026

Reviewed the actual pilot conversation: the Roman Urdu refusal statement had not been captured, leaving only country in persistent intake state. The fees query was searched without the established service context. Reconciled TEST-ENQ-WA-4C77EC1DBCEE9DB6 from its original inbound messages, preserving confirmed facts and chat history. Its current stage is contact in progress; the summary records UK refusal and the fee enquiry, with a concrete next action. The related Asana summary update uses only the authorised test-project job.

Changes:
- Recognise the reported Roman Urdu refusal phrasing and retain the country, service and decision state.
- Ground short follow-up searches in durable enquiry context, with explicit new topics taking precedence. Model selection receives captured context plus more recent chat history.
- Give a concise contextual fee response only with the current approved fee-policy source. No fee amount or legal remedy is invented.
- Shorten the approved services overview to 53 words and bound customer quotes. Internal identifiers and product codes are excluded from generated answer excerpts.
- Update enquiry summaries, safe early-stage progression and next actions automatically. Staff-owned next actions and confirmed facts remain protected. Audit the updates.
- Add a five-second-refresh conversation progress section to WhatsApp lead records, including captured details, latest client message, last delivered reply and expandable history.

Validation: 149 backend tests passed; production build/type checking passed. Live read-only fee-response check returned UK refusal context and the appropriate next question. No customer messages sent during validation.
