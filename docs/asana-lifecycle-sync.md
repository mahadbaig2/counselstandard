# Automatic Asana lifecycle sync

The CRM owns the stage of its linked Asana work task. Saving a CRM stage, owner, next action, due date or contact attempt queues a durable update. New automatically created tasks also receive this update.

The background worker reads the latest CRM record, updates the same task, and verifies the result in Asana. Retries reuse the task; an older queued update cannot restore an older CRM stage. Task titles, staff notes and the CRM reference are preserved.

| CRM stage | Asana section |
| --- | --- |
| New | 01 New intake |
| Contact in progress | 02 Triage and duplicate review |
| Qualification pending | 04 Qualification review |
| Ready for meeting | 06 Ready for meeting booking |
| Meeting booked | 07 Meeting booked |
| Meeting completed | 08 Meeting outcome and hand-off |
| Decision / engagement | 09 Escalation and approval |
| Closed | 11 Closed or hand-off complete |

Closed enquiries complete the task and clear its deadline. Qualification, meeting and decision details are included in the managed notes.

Updates are asynchronous. The link stays pending until the readback succeeds. Temporary failures retry; unresolved failures appear for review. Missing or ambiguous section mappings stop the update rather than choosing an unrelated section.

Writes remain restricted to project `1219479760596050`. Optional `ASANA_STAGE_SECTION_MAP` overrides use exact section names or IDs inside that project. An empty object uses the table above.

This projects CRM-created work tasks into Asana. It does not make Asana section changes approve meetings, fees or conversions in the CRM, or alter the separate source-form workflow.

## Verification — 20 October 2026

Code `d5b1bbd` deployed successfully on Railway. All 25 targeted CRM, intake and Asana tests passed, including partial-failure recovery, replay and using the latest stage on retry.

A fresh synthetic enquiry `5f653c35-ac3a-4f42-9986-8aab180f3414` was created through the CRM service. The deployed background worker created [one Asana task](https://app.asana.com/1/392026614810929/project/1219479760596050/task/1219709697781379). Only CRM updates were made during this test; Asana section movements were performed by the deployed worker.

Readback confirmed New → Contact in progress → Qualification pending → Ready for meeting → Meeting booked → Meeting completed → Closed between 17:56 and 17:59 PKT. Each stage used the same task ID, with matching notes and completion status. Closure completed the task and removed its deadline. These were synthetic stages, with no actual meeting, proposal, payment or customer message.

The earlier Final Test task was also reconciled and verified closed with its deadline cleared. The management decision section has mapping coverage; a new live management-approval transition was not simulated in this run.
