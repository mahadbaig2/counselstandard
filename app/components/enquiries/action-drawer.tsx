"use client";

import { useEffect, useRef, useState } from "react";
import { Enquiry, StaffUser, request } from "../../lib/crm";

interface ActionDrawerProps {
  enquiry: Enquiry;
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (updated: Enquiry) => void;
  users: StaffUser[];
  defaultAction?: string;
}

export function ActionDrawer({
  enquiry,
  isOpen,
  onClose,
  onSuccess,
  users,
  defaultAction,
}: ActionDrawerProps) {
  const [selectedAction, setSelectedAction] = useState<string>(
    defaultAction || getRecommendedAction(enquiry.stage)
  );

  // Form states
  const [ownerId, setOwnerId] = useState(enquiry.owner_id || "");
  const [nextAction, setNextAction] = useState(enquiry.next_action || "");
  const [nextActionDue, setNextActionDue] = useState(
    enquiry.next_action_due
      ? new Date(enquiry.next_action_due).toISOString().slice(0, 16)
      : ""
  );
  const [channel, setChannel] = useState("whatsapp");
  const [outcome, setOutcome] = useState("reached");
  const [note, setNote] = useState("");
  const [qualificationSummary, setQualificationSummary] = useState(
    enquiry.qualification_summary || ""
  );
  const [meetingDate, setMeetingDate] = useState(
    enquiry.meeting_at ? new Date(enquiry.meeting_at).toISOString().slice(0, 16) : ""
  );
  const [meetingOutcome, setMeetingOutcome] = useState(enquiry.meeting_outcome || "");
  const [managementDecision, setManagementDecision] = useState(
    enquiry.management_decision || ""
  );
  const [closureReason, setClosureReason] = useState(enquiry.closure_reason || "");

  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const drawerRef = useRef<HTMLDivElement>(null);

  // Close on Escape key
  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape" && isOpen) {
        onClose();
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  // Focus trap
  useEffect(() => {
    if (isOpen) {
      drawerRef.current?.focus();
    }
  }, [isOpen]);

  function getRecommendedAction(stage: string): string {
    switch (stage) {
      case "new":
        return "start_follow_up";
      case "contact_in_progress":
        return "log_contact";
      case "qualification_pending":
        return "mark_ready_for_meeting";
      case "qualified_ready_for_meeting":
        return "confirm_meeting";
      case "meeting_booked":
        return "record_outcome";
      case "meeting_completed":
        return "record_decision";
      case "decision_engagement":
        return "close_converted";
      default:
        return "set_next_action";
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);

    try {
      let updated: Enquiry;

      if (selectedAction === "start_follow_up") {
        if (!ownerId) throw new Error("Please select an owner for follow-up.");
        if (!nextAction) throw new Error("Please define the next action.");

        // First assign owner
        await request<Enquiry>(`/api/enquiries/${enquiry.id}/assign`, undefined, {
          method: "PATCH",
          body: JSON.stringify({
            owner_id: ownerId,
            expected_version: enquiry.version,
          }),
        });

        // Next transition stage and next action
        updated = await request<Enquiry>(
          `/api/enquiries/${enquiry.id}/stage`,
          undefined,
          {
            method: "PATCH",
            body: JSON.stringify({
              new_stage: "contact_in_progress",
              expected_version: enquiry.version + 1,
              next_action: nextAction,
              next_action_due: nextActionDue ? new Date(nextActionDue).toISOString() : null,
            }),
          }
        );
      } else if (selectedAction === "log_contact") {
        if (!nextAction) throw new Error("A follow-up next action is required.");
        if (!nextActionDue) throw new Error("A next action due date is required.");

        updated = await request<Enquiry>(
          `/api/enquiries/${enquiry.id}/contact-attempt`,
          undefined,
          {
            method: "POST",
            body: JSON.stringify({
              expected_version: enquiry.version,
              channel,
              outcome,
              next_action: nextAction,
              next_action_due: new Date(nextActionDue).toISOString(),
              note: note.trim() || undefined,
            }),
          }
        );
      } else if (selectedAction === "mark_ready_for_meeting") {
        if (!qualificationSummary.trim()) {
          throw new Error("Qualification summary is required before marking ready.");
        }
        updated = await request<Enquiry>(
          `/api/enquiries/${enquiry.id}/stage`,
          undefined,
          {
            method: "PATCH",
            body: JSON.stringify({
              new_stage: "qualified_ready_for_meeting",
              expected_version: enquiry.version,
              qualification_summary: qualificationSummary,
              next_action: nextAction || "Schedule partner consultation",
              next_action_due: nextActionDue ? new Date(nextActionDue).toISOString() : null,
            }),
          }
        );
      } else if (selectedAction === "confirm_meeting") {
        if (!meetingDate) throw new Error("Please enter the agreed meeting time.");
        updated = await request<Enquiry>(
          `/api/enquiries/${enquiry.id}/stage`,
          undefined,
          {
            method: "PATCH",
            body: JSON.stringify({
              new_stage: "meeting_booked",
              expected_version: enquiry.version,
              meeting_at: new Date(meetingDate).toISOString(),
              next_action: nextAction || "Conduct partner consultation",
              next_action_due: new Date(meetingDate).toISOString(),
            }),
          }
        );
      } else if (selectedAction === "record_outcome") {
        if (!meetingOutcome.trim()) {
          throw new Error("Meeting outcome notes are required.");
        }
        updated = await request<Enquiry>(
          `/api/enquiries/${enquiry.id}/stage`,
          undefined,
          {
            method: "PATCH",
            body: JSON.stringify({
              new_stage: "meeting_completed",
              expected_version: enquiry.version,
              meeting_outcome: meetingOutcome,
              next_action: nextAction || "Review engagement terms and fee proposal",
              next_action_due: nextActionDue ? new Date(nextActionDue).toISOString() : null,
            }),
          }
        );
      } else if (selectedAction === "record_decision") {
        if (!managementDecision.trim()) {
          throw new Error("Management decision basis is required.");
        }
        updated = await request<Enquiry>(
          `/api/enquiries/${enquiry.id}/stage`,
          undefined,
          {
            method: "PATCH",
            body: JSON.stringify({
              new_stage: "decision_engagement",
              expected_version: enquiry.version,
              management_decision: managementDecision,
              decision_outcome: "approved",
              next_action: nextAction || "Deliver formal engagement proposal",
              next_action_due: nextActionDue ? new Date(nextActionDue).toISOString() : null,
            }),
          }
        );
      } else if (selectedAction === "close_converted") {
        updated = await request<Enquiry>(
          `/api/enquiries/${enquiry.id}/stage`,
          undefined,
          {
            method: "PATCH",
            body: JSON.stringify({
              new_stage: "closed",
              disposition: "converted",
              expected_version: enquiry.version,
              closure_reason: closureReason || "Engagement signed and retainer deposited.",
            }),
          }
        );
      } else if (selectedAction === "close_unqualified") {
        if (!closureReason.trim()) {
          throw new Error("An explicit closure reason is required.");
        }
        updated = await request<Enquiry>(
          `/api/enquiries/${enquiry.id}/stage`,
          undefined,
          {
            method: "PATCH",
            body: JSON.stringify({
              new_stage: "closed",
              disposition: "closed_unqualified",
              expected_version: enquiry.version,
              closure_reason: closureReason,
            }),
          }
        );
      } else {
        // Simple next action update
        updated = await request<Enquiry>(
          `/api/enquiries/${enquiry.id}/next-action`,
          undefined,
          {
            method: "PATCH",
            body: JSON.stringify({
              next_action: nextAction,
              next_action_due: nextActionDue ? new Date(nextActionDue).toISOString() : null,
              expected_version: enquiry.version,
            }),
          }
        );
      }

      onSuccess(updated);
      onClose();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to perform action.");
    } finally {
      setSaving(false);
    }
  }

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 overflow-hidden flex justify-end">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-black/30 backdrop-blur-xs transition-opacity"
        onClick={onClose}
        aria-hidden="true"
      />

      {/* Drawer Panel */}
      <div
        ref={drawerRef}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-labelledby="drawer-title"
        className="relative w-full max-w-lg bg-white shadow-2xl z-10 flex flex-col h-full border-l border-[#DCE2EA] focus:outline-none"
      >
        {/* Header */}
        <div className="px-6 py-4 border-b border-[#DCE2EA] flex items-center justify-between bg-[#F8FAFC]">
          <div>
            <span className="text-[11px] font-semibold tracking-wider text-[#1648D8] uppercase">
              Lifecycle Action · {enquiry.display_id}
            </span>
            <h2 id="drawer-title" className="text-base font-bold text-[#172334]">
              {enquiry.contact_name}
            </h2>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded text-gray-400 hover:text-gray-600 hover:bg-gray-100 transition-colors"
            aria-label="Close action drawer"
          >
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        {/* Action Selector */}
        <div className="px-6 pt-4 pb-2 border-b border-[#DCE2EA] bg-[#F1F5F9]/50">
          <label className="text-xs font-semibold text-[#526174] uppercase tracking-wider mb-2 block">
            Select Operation
          </label>
          <select
            value={selectedAction}
            onChange={(e) => setSelectedAction(e.target.value)}
            className="w-full text-xs font-medium bg-white border border-[#CBD5E1] rounded px-3 py-2 text-[#172334]"
          >
            <optgroup label="Stage Progressions">
              <option value="start_follow_up">Start Follow-up (Assign & Next Step)</option>
              <option value="log_contact">Log Contact Attempt</option>
              <option value="mark_ready_for_meeting">Mark Ready for Meeting</option>
              <option value="confirm_meeting">Confirm Booked Consultation</option>
              <option value="record_outcome">Record Meeting Outcome</option>
              <option value="record_decision">Record Management Decision</option>
              <option value="close_converted">Close Converted (Engagement Complete)</option>
            </optgroup>
            <optgroup label="General Actions">
              <option value="set_next_action">Update Next Action & Due Date</option>
              <option value="close_unqualified">Close Unqualified / Withdrawn</option>
            </optgroup>
          </select>
        </div>

        {/* Body Form */}
        <form onSubmit={handleSubmit} className="flex-1 overflow-y-auto p-6 space-y-4 text-xs">
          {error && (
            <div className="p-3 bg-[#FEF2F2] border border-[#B91C1C]/30 text-[#B91C1C] rounded text-xs flex items-center gap-2">
              <svg className="w-4 h-4 flex-shrink-0" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7 4a1 1 0 11-2 0 1 1 0 012 0zm-1-9a1 1 0 00-1 1v4a1 1 0 102 0V6a1 1 0 00-1-1z" clipRule="evenodd" />
              </svg>
              <span>{error}</span>
            </div>
          )}

          {/* Action-specific fields */}
          {selectedAction === "start_follow_up" && (
            <div className="space-y-4">
              <div>
                <label className="font-medium text-[#172334] mb-1 block">Responsible Staff Owner *</label>
                <select
                  value={ownerId}
                  onChange={(e) => setOwnerId(e.target.value)}
                  className="w-full border border-[#CBD5E1] rounded px-3 py-2 bg-white"
                  required
                >
                  <option value="">Select owner…</option>
                  {users.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.name} ({u.role_id.replace("role-", "")})
                    </option>
                  ))}
                </select>
              </div>
            </div>
          )}

          {selectedAction === "log_contact" && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-medium text-[#172334] mb-1 block">Channel *</label>
                  <select
                    value={channel}
                    onChange={(e) => setChannel(e.target.value)}
                    className="w-full border border-[#CBD5E1] rounded px-3 py-2 bg-white"
                  >
                    <option value="whatsapp">WhatsApp</option>
                    <option value="phone">Phone Call</option>
                    <option value="email">Email</option>
                    <option value="meeting">In-Person</option>
                  </select>
                </div>
                <div>
                  <label className="font-medium text-[#172334] mb-1 block">Outcome *</label>
                  <select
                    value={outcome}
                    onChange={(e) => setOutcome(e.target.value)}
                    className="w-full border border-[#CBD5E1] rounded px-3 py-2 bg-white"
                  >
                    <option value="reached">Contact Reached</option>
                    <option value="no_answer">No Answer / Left Voicemail</option>
                    <option value="busy">Busy / Callback Requested</option>
                    <option value="wrong_number">Invalid Phone / Email</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="font-medium text-[#172334] mb-1 block">Contact Attempt Notes</label>
                <textarea
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  rows={3}
                  placeholder="Record summary of discussion…"
                  className="w-full border border-[#CBD5E1] rounded p-2.5"
                />
              </div>
            </div>
          )}

          {selectedAction === "mark_ready_for_meeting" && (
            <div>
              <label className="font-medium text-[#172334] mb-1 block">Qualification Summary *</label>
              <textarea
                value={qualificationSummary}
                onChange={(e) => setQualificationSummary(e.target.value)}
                rows={4}
                placeholder="State client background, matter facts, budget eligibility and partner suitability…"
                className="w-full border border-[#CBD5E1] rounded p-2.5"
                required
              />
            </div>
          )}

          {selectedAction === "confirm_meeting" && (
            <div className="space-y-3">
              <div>
                <label className="font-medium text-[#172334] mb-1 block">Confirmed Consultation Time * (London Time)</label>
                <input
                  type="datetime-local"
                  value={meetingDate}
                  onChange={(e) => setMeetingDate(e.target.value)}
                  className="w-full border border-[#CBD5E1] rounded px-3 py-2"
                  required
                />
              </div>
              <p className="text-[11px] text-[#526174]">
                Note: Confirms agreed partner consultation. Must not be merely a stated prospect preference.
              </p>
            </div>
          )}

          {selectedAction === "record_outcome" && (
            <div>
              <label className="font-medium text-[#172334] mb-1 block">Consultation Outcome & Findings *</label>
              <textarea
                value={meetingOutcome}
                onChange={(e) => setMeetingOutcome(e.target.value)}
                rows={4}
                placeholder="Record agreed scope, partner assessment, and whether to proceed to engagement…"
                className="w-full border border-[#CBD5E1] rounded p-2.5"
                required
              />
            </div>
          )}

          {selectedAction === "record_decision" && (
            <div>
              <label className="font-medium text-[#172334] mb-1 block">Management Decision Basis *</label>
              <textarea
                value={managementDecision}
                onChange={(e) => setManagementDecision(e.target.value)}
                rows={4}
                placeholder="Partner approval rationale, agreed fee structure, and risk review…"
                className="w-full border border-[#CBD5E1] rounded p-2.5"
                required
              />
            </div>
          )}

          {(selectedAction === "close_converted" || selectedAction === "close_unqualified") && (
            <div>
              <label className="font-medium text-[#172334] mb-1 block">Closure Reason & Evidence *</label>
              <textarea
                value={closureReason}
                onChange={(e) => setClosureReason(e.target.value)}
                rows={4}
                placeholder={
                  selectedAction === "close_converted"
                    ? "Execution date of engagement letter and deposit confirmation…"
                    : "Specify reason for declining or withdrawal (e.g. out of jurisdiction, client withdrew)…"
                }
                className="w-full border border-[#CBD5E1] rounded p-2.5"
                required
              />
            </div>
          )}

          {/* Next action fields (present on all non-closing actions) */}
          {selectedAction !== "close_converted" && selectedAction !== "close_unqualified" && (
            <div className="pt-2 border-t border-[#DCE2EA] space-y-3">
              <div>
                <label className="font-medium text-[#172334] mb-1 block">Accountable Next Action *</label>
                <input
                  type="text"
                  value={nextAction}
                  onChange={(e) => setNextAction(e.target.value)}
                  placeholder="e.g. Review lease covenants with client"
                  className="w-full border border-[#CBD5E1] rounded px-3 py-2"
                  required
                />
              </div>
              <div>
                <label className="font-medium text-[#172334] mb-1 block">Next Action Due Date</label>
                <input
                  type="datetime-local"
                  value={nextActionDue}
                  onChange={(e) => setNextActionDue(e.target.value)}
                  className="w-full border border-[#CBD5E1] rounded px-3 py-2"
                />
              </div>
            </div>
          )}

          {/* Footer Submit Buttons */}
          <div className="pt-6 flex items-center justify-end gap-3 border-t border-[#DCE2EA]">
            <button
              type="button"
              onClick={onClose}
              disabled={saving}
              className="px-4 py-2 border border-[#DCE2EA] rounded text-[#526174] hover:bg-gray-50 transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="px-4 py-2 bg-[#1648D8] text-white font-medium rounded hover:bg-[#1039B2] disabled:opacity-50 transition-colors shadow-xs"
            >
              {saving ? "Saving…" : "Confirm Action"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
