"use client";

import { useState, type FormEvent } from "react";
import { Button } from "../../components/ui";

export type Organisation = { id: string; name: string; registration_number: string | null; version: number };
export type Contact = {
  id: string;
  version: number;
  full_name: string;
  email: string | null;
  phone: string | null;
  organisation_id: string | null;
  preferred_channel: string | null;
  consent_whatsapp: boolean;
  consent_email: boolean;
  opted_out_at: string | null;
  merged_into_id: string | null;
};
export type MergeProposal = {
  id: string;
  survivor_id: string;
  merged_id: string;
  survivor_version: number;
  merged_version: number;
  status: string;
};

export function FirmOrganisationsAndMerges({
  base,
  organisations,
  contacts,
  proposals,
  canWriteContacts,
  canReview,
  onOrganisationCreated,
  onProposalCreated,
  onProposalReviewed,
}: {
  base: string;
  organisations: Organisation[];
  contacts: Contact[];
  proposals: MergeProposal[];
  canWriteContacts: boolean;
  canReview: boolean;
  onOrganisationCreated: (org: Organisation) => void;
  onProposalCreated: (proposal: MergeProposal) => void;
  onProposalReviewed: (proposal: MergeProposal) => void;
}) {
  const [duplicatesFor, setDuplicatesFor] = useState<string>("");
  const [duplicates, setDuplicates] = useState<Contact[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function addOrganisation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = Object.fromEntries(new FormData(form));
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(base + "/organisations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: fields.name,
          registration_number: fields.registration_number || null,
        }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to add organisation.");
      onOrganisationCreated(data);
      form.reset();
      setNotice("Organisation saved.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to add organisation.");
    } finally {
      setBusy(false);
    }
  }

  async function checkDuplicates(contactId: string) {
    setBusy(true);
    setError("");
    try {
      const response = await fetch(base + "/contacts/" + encodeURIComponent(contactId) + "/duplicates", { cache: "no-store" });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to check duplicates.");
      setDuplicatesFor(contactId);
      setDuplicates(data);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to check duplicates.");
    } finally {
      setBusy(false);
    }
  }

  async function proposeMerge(survivor: Contact, merged: Contact) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(base + "/contacts/merge-proposals", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          survivor_id: survivor.id,
          merged_id: merged.id,
          survivor_version: survivor.version,
          merged_version: merged.version,
        }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to propose merge.");
      onProposalCreated(data);
      setNotice("Merge proposal submitted for review.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to propose merge.");
    } finally {
      setBusy(false);
    }
  }

  async function reviewProposal(proposalId: string, decision: "approved" | "rejected") {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(base + "/contacts/merge-proposals/" + encodeURIComponent(proposalId) + "/review", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to review proposal.");
      onProposalReviewed(data);
      setNotice(`Merge proposal ${decision}.`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to review proposal.");
    } finally {
      setBusy(false);
    }
  }

  const targetContact = contacts.find(c => c.id === duplicatesFor);

  return <div className="space-y-4">
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}

    <section className="space-y-3 rounded-lg border border-slate-200 bg-white p-5">
      <h2 className="text-lg font-semibold">Organisations</h2>
      {!organisations.length ? <p>No client organisations yet.</p> : <ul className="divide-y">
        {organisations.map(org => <li key={org.id} className="py-2">
          <strong>{org.name}</strong>
          {org.registration_number && <span className="ml-2 text-sm text-slate-600">Reg: {org.registration_number}</span>}
        </li>)}
      </ul>}
      {canWriteContacts && <form className="flex flex-wrap items-end gap-3" onSubmit={event => void addOrganisation(event)}>
        <label className="field">Organisation name<input name="name" maxLength={255} required /></label>
        <label className="field">Registration number<input name="registration_number" maxLength={100} /></label>
        <Button type="submit" disabled={busy}>Add organisation</Button>
      </form>}
    </section>

    <section className="space-y-3 rounded-lg border border-slate-200 bg-white p-5">
      <h2 className="text-lg font-semibold">Duplicate review and merge proposals</h2>
      {contacts.length > 0 && <div className="flex flex-wrap items-end gap-3">
        <label className="field">Check duplicates for<select value={duplicatesFor} onChange={event => setDuplicatesFor(event.target.value)}>
          <option value="">Choose a contact</option>
          {contacts.map(contact => <option key={contact.id} value={contact.id}>{contact.full_name}</option>)}
        </select></label>
        <Button type="button" disabled={busy || !duplicatesFor} onClick={() => void checkDuplicates(duplicatesFor)}>Check duplicates</Button>
      </div>}
      {targetContact && <div className="space-y-2 text-sm">
        {duplicates.length === 0 ? <p>No duplicate candidates found for {targetContact.full_name}.</p> : <ul className="divide-y">
          {duplicates.map(candidate => <li key={candidate.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
            <span>{candidate.full_name} ({[candidate.email, candidate.phone].filter(Boolean).join(" · ")})</span>
            {canWriteContacts && <Button type="button" disabled={busy} onClick={() => void proposeMerge(targetContact, candidate)}>
              Propose merge into {targetContact.full_name}
            </Button>}
          </li>)}
        </ul>}
      </div>}
      {proposals.length > 0 && <ul className="divide-y">
        {proposals.map(proposal => <li key={proposal.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
          <span>
            Merge {contacts.find(c => c.id === proposal.merged_id)?.full_name ?? proposal.merged_id} into{" "}
            {contacts.find(c => c.id === proposal.survivor_id)?.full_name ?? proposal.survivor_id} · {proposal.status}
          </span>
          {canReview && proposal.status === "pending" && <div className="flex gap-2">
            <Button type="button" disabled={busy} onClick={() => void reviewProposal(proposal.id, "approved")}>Approve merge</Button>
            <Button type="button" disabled={busy} onClick={() => void reviewProposal(proposal.id, "rejected")}>Reject</Button>
          </div>}
        </li>)}
      </ul>}
    </section>
  </div>;
}
