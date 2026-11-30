import type { Metadata } from "next";
import { LegalPage } from "../components/legal-page";

export const metadata: Metadata = {
  title: "Preview terms | Counsel Standard",
  description: "Conditions for using the fictional Counsel Standard preview.",
};

export default function TermsAndConditions() {
  return (
    <LegalPage
      title="Preview terms"
      introduction="Counsel Standard is an unfinished software preview for evaluating fictional legal CRM workflows. Commercial subscription terms have not yet been published."
    >
      <section>
        <h2>Permitted use</h2>
        <p>
          Use only fictional records in the demo. Do not enter real client information, connect a live provider account, rely on an assistant draft as legal advice, or treat the preview as a system of record.
        </p>
      </section>
      <section>
        <h2>Availability and data</h2>
        <p>
          Demo workspaces may reset without notice. A displayed provider card is informational until a firm-specific authorization and verification flow is available. There is no live customer service or subscription entitlement in this preview.
        </p>
      </section>
      <section>
        <h2>Commercial launch</h2>
        <p>
          A reviewed agreement, privacy notice, support policy, plan and applicable data processing terms must be made available before onboarding paying firms or processing real client data.
        </p>
      </section>
    </LegalPage>
  );
}
