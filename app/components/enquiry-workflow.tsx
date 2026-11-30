"use client";

import { useEffect, useState } from "react";
import { Button } from "./ui";
import { dateTime, label, request, stages, type Enquiry } from "../lib/crm";

interface ProviderStatus {
  links: { provider: string; resource_type: string; web_url: string | null; sync_state: string; last_error: string | null; snapshot: { completed?: boolean } }[];
  jobs: { id: string; provider: string; operation: string; state: string; last_error: string | null }[];
  documents: { id: string; file_name: string; state: string; sharepoint_web_url: string | null; last_error: string | null }[];
}
interface ContactAttempt {
  id: string;
  channel: string;
  outcome: string;
  note: string | null;
  happened_at: string;
}

function localDate(value: string | null): string {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? "" : new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

export function EnquiryWorkflow({ enquiry, userId, canWrite, onUpdated }: {
  enquiry: Enquiry;
  userId: string;
  canWrite: boolean;
  onUpdated: (record: Enquiry) => void;
}) {
  const [stage, setStage] = useState(enquiry.stage);
  const [qualification, setQualification] = useState(enquiry.qualification_summary || "");
  const [meetingAt, setMeetingAt] = useState(localDate(enquiry.meeting_at));
  const [meetingOutcome, setMeetingOutcome] = useState(enquiry.meeting_outcome || "");
  const [decision, setDecision] = useState(enquiry.management_decision || "");
  const [decisionOutcome, setDecisionOutcome] = useState(enquiry.decision_outcome || "approved");
  const [notifyProposal, setNotifyProposal] = useState(false);
  const [proposalMessage, setProposalMessage] = useState("");
  const [disposition, setDisposition] = useState(enquiry.disposition || "converted");
  const [closureReason, setClosureReason] = useState(enquiry.closure_reason || "");
  const [nextAction, setNextAction] = useState(enquiry.next_action || "");
  const [due, setDue] = useState(localDate(enquiry.next_action_due));
  const [channel, setChannel] = useState("phone");
  const [outcome, setOutcome] = useState("no_answer");
  const [note, setNote] = useState("");
  const [status, setStatus] = useState<ProviderStatus | null>(null);
  const [attempts, setAttempts] = useState<ContactAttempt[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function sendAsanaWork() {
    if (busy) return;
    setBusy(true); setError("");
    try {
      await request(`/api/integrations/enquiries/${enquiry.id}/asana-work`, userId,
        { method: "POST", body: JSON.stringify({ expected_version: enquiry.version }) });
      setStatus(await request<ProviderStatus>(`/api/integrations/enquiries/${enquiry.id}`, userId));
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Asana work could not be queued."); }
    finally { setBusy(false); }
  }
  async function refreshAsanaStatus() {
    setError("");
    try { setStatus(await request<ProviderStatus>(`/api/integrations/enquiries/${enquiry.id}`, userId)); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Status could not be refreshed."); }
  }
  async function retryAsanaWork() {
    setBusy(true); setError("");
    try {
      await request(`/api/integrations/enquiries/${enquiry.id}/asana-work/retry`, userId, { method: "POST" });
      await refreshAsanaStatus();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Asana work retry failed."); }
    finally { setBusy(false); }
  }

  useEffect(() => {
    let active = true;
    Promise.all([
      request<ProviderStatus>(`/api/integrations/enquiries/${enquiry.id}`, userId),
      request<ContactAttempt[]>(`/api/enquiries/${enquiry.id}/contact-attempts`, userId),
    ]).then(([links, history]) => {
      if (active) { setStatus(links); setAttempts(history); }
    }).catch(() => { if (active) setError("Integration or contact history could not be loaded."); });
    const refresh = window.setInterval(() => {
      request<ProviderStatus>(`/api/integrations/enquiries/${enquiry.id}`, userId)
        .then((links) => { if (active) setStatus(links); })
        .catch(() => { /* The manual refresh control reports connection errors. */ });
    }, 20000);
    return () => { active = false; window.clearInterval(refresh); };
  }, [enquiry.id, enquiry.version, userId]);

  async function saveStage() {
    if (busy || stage === enquiry.stage) return;
    setBusy(true); setError("");
    try {
      const payload: Record<string, unknown> = { expected_version: enquiry.version, new_stage: stage };
      if (stage === "qualification_pending" || stage === "qualified_ready_for_meeting") payload.qualification_summary = qualification;
      if (stage === "meeting_booked") payload.meeting_at = meetingAt ? new Date(meetingAt).toISOString() : null;
      if (stage === "meeting_completed") payload.meeting_outcome = meetingOutcome;
      if (stage === "decision_engagement") { payload.management_decision = decision; payload.decision_outcome = decisionOutcome; }
      if (stage === "decision_engagement" && decisionOutcome === "approved" && notifyProposal) {
        if (!proposalMessage.trim()) throw new Error("Enter the proposal message the customer should receive.");
        payload.proposal_message = proposalMessage.trim();
      }
      if (stage === "closed") { payload.disposition = disposition; payload.closure_reason = closureReason; }
      if (stage !== "closed") {
        payload.next_action = nextAction;
        payload.next_action_due = due ? new Date(due).toISOString() : null;
      }
      const record = await request<Enquiry>(`/api/enquiries/${enquiry.id}/stage`, userId, { method: "PATCH", body: JSON.stringify(payload) });
      onUpdated(record);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Stage update failed."); }
    finally { setBusy(false); }
  }

  async function saveAttempt(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setBusy(true); setError("");
    try {
      const record = await request<Enquiry>(`/api/enquiries/${enquiry.id}/contact-attempt`, userId, {
        method: "POST", body: JSON.stringify({ expected_version: enquiry.version, channel, outcome,
          note, next_action: nextAction, next_action_due: due ? new Date(due).toISOString() : null }),
      });
      setNote("");
      onUpdated(record);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Contact attempt could not be saved."); }
    finally { setBusy(false); }
  }

  return <>
    <section className="counsel-panel">
      <h3>Enquiry journey</h3>
      <p className="cell-meta">Stage changes are recorded in the CRM and require the evidence shown below.</p>
      <label htmlFor="workflow-stage">Stage</label>
      <select id="workflow-stage" value={stage} onChange={(e) => setStage(e.target.value)} disabled={!canWrite || busy}>
        {stages.map((item) => <option key={item} value={item}>{label(item)}</option>)}
      </select>
      {(stage === "qualification_pending" || stage === "qualified_ready_for_meeting") && <>
        <label htmlFor="workflow-qualification">Qualification summary</label>
        <textarea id="workflow-qualification" value={qualification} onChange={(e) => setQualification(e.target.value)} rows={3} disabled={!canWrite || busy} />
      </>}
      {stage === "meeting_booked" && <><label htmlFor="workflow-meeting-at">Meeting date and time</label>
        <input id="workflow-meeting-at" type="datetime-local" value={meetingAt} onChange={(e) => setMeetingAt(e.target.value)} disabled={!canWrite || busy} /></>}
      {stage === "meeting_completed" && <><label htmlFor="workflow-meeting-outcome">Meeting outcome</label>
        <textarea id="workflow-meeting-outcome" value={meetingOutcome} onChange={(e) => setMeetingOutcome(e.target.value)} rows={3} disabled={!canWrite || busy} /></>}
      {stage === "decision_engagement" && <>
        <label htmlFor="workflow-decision">Management decision and basis</label>
        <textarea id="workflow-decision" value={decision} onChange={(e) => setDecision(e.target.value)} rows={3} disabled={!canWrite || busy} />
        <label htmlFor="workflow-decision-outcome">Decision</label>
        <select id="workflow-decision-outcome" value={decisionOutcome} onChange={(e) => setDecisionOutcome(e.target.value)} disabled={!canWrite || busy}>
          <option value="approved">Approved</option><option value="declined">Declined</option><option value="more_information">More information</option>
        </select>
        <p className="cell-meta">The decision above is internal. Saving it alone does not notify the customer.</p>
        {decisionOutcome === "approved" && stage !== enquiry.stage && <>
          <label><input type="checkbox" checked={notifyProposal} onChange={(e) => setNotifyProposal(e.target.checked)} disabled={!canWrite || busy} /> Send the approved proposal through WhatsApp</label>
          {notifyProposal && <>
            <label htmlFor="workflow-proposal-message">Customer proposal message</label>
            <textarea id="workflow-proposal-message" value={proposalMessage} onChange={(e) => setProposalMessage(e.target.value)} maxLength={4000} rows={6} disabled={!canWrite || busy} />
            <p className="cell-meta">Only this message is sent. Include the approved scope and terms. Check the chat for sent, delivered or failed status.</p>
          </>}
        </>}
        {stage === enquiry.stage && <p className="cell-meta">To send an already approved proposal, take over the linked chat and send the customer message there.</p>}
      </>}
      {stage === "closed" && <>
        <label htmlFor="workflow-disposition">Disposition</label>
        <select id="workflow-disposition" value={disposition} onChange={(e) => setDisposition(e.target.value)} disabled={!canWrite || busy}>
          <option value="converted">Converted</option><option value="closed_unqualified">Unqualified</option><option value="withdrawn">Withdrawn</option>
        </select>
        <label htmlFor="workflow-closure">Closure reason</label>
        <textarea id="workflow-closure" value={closureReason} onChange={(e) => setClosureReason(e.target.value)} rows={3} disabled={!canWrite || busy} />
      </>}
      {stage !== "closed" && <>
        <label htmlFor="workflow-next-action">Next action</label>
        <textarea id="workflow-next-action" value={nextAction} onChange={(e) => setNextAction(e.target.value)} rows={2} disabled={!canWrite || busy} />
        <label htmlFor="workflow-due">Due date and time</label>
        <input id="workflow-due" type="datetime-local" value={due} onChange={(e) => setDue(e.target.value)} disabled={!canWrite || busy} />
      </>}
      <Button disabled={!canWrite || busy || stage === enquiry.stage} onClick={saveStage}>{busy ? "Saving…" : stage === "decision_engagement" && decisionOutcome === "approved" && notifyProposal ? "Approve & queue WhatsApp proposal" : "Update stage"}</Button>
    </section>
    <section className="counsel-panel">
      <h3>Contact attempts</h3>
      {attempts.length ? <ol className="timeline">{attempts.map((attempt) => <li key={attempt.id}>
        <div><strong>{label(attempt.outcome)} · {label(attempt.channel)}</strong><span>{attempt.note || "No note"}</span>
          <time dateTime={attempt.happened_at}>{dateTime(attempt.happened_at)} PKT</time></div>
      </li>)}</ol> : <p>No attempts recorded.</p>}
      {canWrite && enquiry.stage !== "closed" && <form onSubmit={saveAttempt}>
        <label htmlFor="attempt-channel">Channel</label>
        <select id="attempt-channel" value={channel} onChange={(e) => setChannel(e.target.value)} disabled={busy}>
          <option value="phone">Phone</option><option value="email">Email</option><option value="whatsapp">WhatsApp</option><option value="in_person">In person</option>
        </select>
        <label htmlFor="attempt-outcome">Outcome</label>
        <select id="attempt-outcome" value={outcome} onChange={(e) => setOutcome(e.target.value)} disabled={busy}>
          <option value="reached">Reached</option><option value="no_answer">No answer</option><option value="invalid_contact">Invalid contact</option>
        </select>
        <label htmlFor="attempt-note">Note</label>
        <textarea id="attempt-note" value={note} onChange={(e) => setNote(e.target.value)} rows={2} disabled={busy} />
        <p className="cell-meta">Uses the next action and due date above.</p>
        <Button type="submit" disabled={busy || !nextAction.trim() || !due}>{busy ? "Saving…" : "Record attempt"}</Button>
      </form>}
    </section>
    <section className="counsel-panel">
      <h3>Connected records</h3>
      <Button onClick={refreshAsanaStatus} disabled={busy}>Refresh status</Button>
      {canWrite && enquiry.is_test && enquiry.stage !== "closed" && <>
        <p className="cell-meta">Counsel Standard CRM automatically queues the next action for the Asana matter board once the owner and due time are saved. One task is created per enquiry. Use this control to queue it immediately.</p>
        <Button onClick={sendAsanaWork} disabled={busy || !enquiry.owner_id || !enquiry.next_action || !enquiry.next_action_due ||
          !!status?.jobs.some((job) => job.operation === "create_work_task") ||
          !!status?.links.some((link) => link.resource_type === "work_task")}>Queue now</Button>
        {status?.jobs.some((job) => job.operation === "create_work_task" &&
          ["review", "blocked", "failed"].includes(job.state)) &&
          <Button onClick={retryAsanaWork} disabled={busy}>Retry Asana work</Button>}
      </>}
      {!status ? <p>Loading connection status…</p> : <>
        {status.links.length === 0 && status.jobs.length === 0 && <p>No provider records are linked.</p>}
        {status.links.map((link) => <p key={`${link.provider}:${link.resource_type}`}>
          {link.web_url ? <a href={link.web_url} target="_blank" rel="noopener noreferrer">{label(link.provider)} {label(link.resource_type)}</a> : `${label(link.provider)} ${label(link.resource_type)}`}
          {" · "}{label(link.sync_state)}{link.resource_type === "work_task" &&
            ` · ${link.snapshot.completed ? "Completed in Asana" : "Open in Asana"}`}{link.last_error && ` · ${link.last_error}`}
        </p>)}
        {status.jobs.filter((job) => job.state !== "done").map((job) => <p key={job.id}>
          {label(job.provider)} {label(job.operation)} · {label(job.state)}{job.last_error && ` · ${job.last_error}`}
        </p>)}
        {status.documents.map((doc) => <p key={doc.id}>
          {doc.sharepoint_web_url ? <a href={doc.sharepoint_web_url} target="_blank" rel="noopener noreferrer">{doc.file_name}</a> : doc.file_name}
          {" · "}{label(doc.state)}{doc.last_error && ` · ${doc.last_error}`}
        </p>)}
      </>}
      {error && <p role="alert">{error}</p>}
    </section>
  </>;
}
