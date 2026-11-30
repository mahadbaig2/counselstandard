import type { Metadata } from "next";
import { LegalPage } from "../components/legal-page";

export const metadata: Metadata = {
  title: "Privacy information | Counsel Standard",
  description: "Current data handling for the Counsel Standard fictional product demo.",
};

export default function PrivacyPolicy() {
  return (
    <LegalPage
      title="Privacy information"
      introduction="Counsel Standard is under development. This preview uses fictional CRM records. A reviewed customer privacy notice and data processing agreement must be published before accepting real firm or client information."
    >
      <section>
        <h2>Demo accounts</h2>
        <p>
          If hosted sign-in is enabled, an authentication provider processes account and session details to verify access. The CRM preview creates a separate fictional workspace for each verified demo account. Its records are temporary and may reset when the demo server restarts.
        </p>
      </section>
      <section>
        <h2>Real client data</h2>
        <p>
          Do not upload real client messages, documents, credentials or case information to this preview. WhatsApp, Asana and SharePoint cards do not establish an authorized connection for a firm.
        </p>
      </section>
      <section>
        <h2>Before commercial use</h2>
        <p>
          Firm and vendor responsibilities, provider subprocessors, retention, data location, requests and incident handling require a reviewed privacy notice and customer agreement. This preview page is not that agreement.
        </p>
      </section>
    </LegalPage>
  );
}
