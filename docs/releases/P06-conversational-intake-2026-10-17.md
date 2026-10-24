# Conversational intake and website knowledge — 17 October 2026

The assistant now answers broad service questions from an approved, source-linked overview instead of asking the visitor to identify a service first. The user-authorised website snapshot covers 89 product cards, 24 linked service pages and one overview (114 sources; 196 vector chunks). The snapshot lives in ignored local storage; production sources retain their URLs and approval audit entries.

Refusal intake recognises statements such as “My UK visa was refused”, remembers the country and asks about refusal receipt, application date, visa type, refusal reasons and availability of the decision letter progressively. It asks for the name once alongside the first answer; names are optional for continuing assistance. Client statements remain unverified intake facts. Relative dates remain verbatim, not calculated legal deadlines. Side questions return to RAG rather than being captured as answers to the last intake question. Internal conversation markers are excluded from the Asana summary.

The model request adapter supports GPT-5 Chat Completions using max_completion_tokens and configurable reasoning effort, while retaining the previous request format for other compatible providers. AI_MODEL_REASONING_EFFORT and AI_MODEL_COMPLETION_TOKENS are included in environment synchronisation. A live GPT-5.5 JSON-response smoke test succeeded.

The services overview and a UK student-visa question passed live retrieval/response checks with the new model. An exact appeal-deadline question escalated. Company registration specifically was not asserted from generic company-law text. No WhatsApp messages were sent by these checks.

In-chat approval and guarded retry controls were released in c5071e4. Ordinary greetings and supported enquiries remain automatic. Ambiguous delivery is not silently retried.
