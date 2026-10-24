import type { Metadata } from "next";
import { LegalPage } from "../components/legal-page";

export const metadata: Metadata = {
  title: "Privacy notice | SAK Law Chamber",
  description:
    "How SAK Law Chamber handles enquiries and messages received through SAK OS and WhatsApp.",
};

export default function PrivacyPolicy() {
  return (
    <LegalPage
      title="Privacy notice"
      introduction="This notice explains how we handle information when you contact SAK Law Chamber about our services through WhatsApp, an enquiry form, or our team."
    >
      <section>
        <h2>Who is responsible for your information?</h2>
        <p>
          SAK Law Chamber is responsible for the enquiry information described
          here. You can contact us at{" "}
          <a href="mailto:clientsupport@euvisacentre.com">
            clientsupport@euvisacentre.com
          </a>
          , or write to Office no. 04, 2nd Floor, Passport Office Plaza, G-10
          Markaz, Islamabad, Pakistan. Put “Privacy request” in the subject of an
          email so it reaches the right team.
        </p>
      </section>
      <section>
        <h2>What we receive</h2>
        <p>
          We may receive your name, contact details, WhatsApp profile name and
          number, messages, the information you enter in an enquiry form, and
          details supplied by staff when they record a call or referral. If you
          send a document, we may also receive its contents. We record the
          enquiry source, contact attempts, next actions, meetings and related
          technical information such as message identifiers and timestamps.
        </p>
        <p>
          Please avoid sending passports, medical records, refusal letters or
          other sensitive documents in an initial message unless a team member
          has asked you to use an approved channel.
        </p>
      </section>
      <section>
        <h2>Why we use it</h2>
        <p>
          We use this information to respond to your request, identify the
          appropriate service, check for duplicate enquiries, arrange a
          consultation, coordinate staff follow-up and keep an accurate record
          of what happened. We also use limited technical records to secure the
          system and investigate errors.
        </p>
        <p>
          Where UK data-protection law applies, taking steps you request before
          a possible engagement and our legitimate interests in managing and
          securing enquiries are our usual lawful bases. A legal obligation may
          apply to particular records. If sensitive information needs to be
          processed, we assess the additional legal condition that applies to
          that purpose, such as the establishment or exercise of legal claims
          where relevant. We do not use an enquiry as permission to send you
          unrelated marketing.
        </p>
      </section>
      <section>
        <h2>Human review and automated tools</h2>
        <p>
          SAK OS helps us route enquiries, create staff tasks and prepare
          internal drafts. Staff remain responsible for legal advice, fee
          decisions and important communications. An intake classification is
          not a legal opinion or a decision about eligibility. We do not use
          this enquiry workflow to make a solely automated decision with legal
          or similarly significant effects on you.
        </p>
      </section>
      <section>
        <h2>Who may receive it</h2>
        <p>
          Authorised SAK Law Chamber staff may access relevant records. The
          services used for this enquiry workflow include Meta/WhatsApp for
          messaging, Railway for the API, Supabase for CRM data, Vercel for the
          interface, and Composio and Asana for integration and staff tasks.
          Providers handle information for their respective functions. We may
          also share information with a professional involved in your matter
          when that is necessary and appropriate.
        </p>
        <p>
          Our team is based in Pakistan, and service providers may process
          information in other countries. Where UK transfer rules apply to a
          transfer, we assess the applicable transfer mechanism and safeguards.
          Contact us for details about a particular transfer. We will update
          this notice if additional systems, such as document storage, become
          part of the live enquiry process.
        </p>
      </section>
      <section>
        <h2>How long we keep it</h2>
        <p>
          We retain an enquiry that does not become a client matter for 12
          months after it is closed, unless a legal obligation, dispute or
          other justified need requires longer. If you become a client, the
          applicable engagement and file-retention arrangements will govern
          the matter record. Technical and security records are kept only for
          as long as needed for their purpose. We review records when a
          retention period ends.
        </p>
      </section>
      <section>
        <h2>Your rights and choices</h2>
        <p>
          Depending on the law and the reason we use your data, you may ask to
          access, correct, delete or restrict it, receive a portable copy, or
          object to its use. Where we rely on consent for a particular purpose,
          you may withdraw it. We will explain any lawful exception that applies
          to a request.
        </p>
        <p className="legal-callout">
          <strong>Your right to object:</strong> You can object to processing
          based on our legitimate interests at any time by emailing{" "}
          <a href="mailto:clientsupport@euvisacentre.com">
            clientsupport@euvisacentre.com
          </a>
          .
        </p>
        <p>
          You may also complain to the UK Information Commissioner’s Office
          where it has jurisdiction. See{" "}
          <a href="https://ico.org.uk/make-a-complaint/" rel="noopener noreferrer">
            ico.org.uk/make-a-complaint
          </a>
          . Please contact us first if you would like us to resolve a concern.
        </p>
      </section>
      <section>
        <h2>Changes to this notice</h2>
        <p>
          We will update this page if the enquiry service or its data handling
          changes materially. The effective date at the top shows the version
          currently in use.
        </p>
      </section>
    </LegalPage>
  );
}
