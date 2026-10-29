import type { Metadata } from "next";
import Link from "next/link";
import { LegalPage } from "../components/legal-page";

export const metadata: Metadata = {
  title: "Terms and conditions | Alder Legal LLP",
  description:
    "Terms for using the Alder Legal website and contacting Alder Legal LLP through its enquiry channels.",
};

export default function TermsAndConditions() {
  return (
    <LegalPage
      title="Terms and conditions"
      introduction="These terms cover use of the Alder Legal workspace and our online enquiry channels. They do not replace a separate written agreement for legal services."
    >
      <section>
        <h2>About this website</h2>
        <p>
          This workspace is operated by Alder Legal LLP. The public pages provide
          information about contacting us, while the CRM workspace is for
          authorised staff. You may read the public pages and contact us through
          the channels we provide. Staff must use their own authorised accounts
          and keep access details confidential.
        </p>
      </section>
      <section>
        <h2>Enquiries are not an engagement</h2>
        <p>
          Sending a message, submitting a form or receiving an initial reply
          does not by itself create a professional-client relationship or an
          agreement to act. An intake assessment is used to route your enquiry
          to the right person; it is not a legal opinion, a promise of
          eligibility or a guarantee of any outcome. Any scope of work, fees,
          professional responsibility and engagement terms must be agreed
          separately in writing by the appropriate authorised person.
        </p>
        <p>
          Do not rely on an automated acknowledgement or general website
          information to calculate a legal deadline. If a deadline or urgent
          risk applies, tell us clearly and seek advice from an appropriately
          qualified professional without waiting for an online reply.
        </p>
      </section>
      <section>
        <h2>Using the enquiry channels</h2>
        <p>
          Please provide information that is accurate to the best of your
          knowledge, use the channels for genuine enquiries and avoid sending
          unlawful, abusive or malicious content. Do not send sensitive
          identity or case documents through an initial message unless we have
          asked you to use an approved channel. We may ask for clarification,
          redirect a request, or decline to take on a matter.
        </p>
      </section>
      <section>
        <h2>Availability and outside services</h2>
        <p>
          We aim to keep the website available and information current, but
          online services can be interrupted. A message is not treated as
          received by a professional merely because a platform shows it was
          sent. Links to outside services are provided for convenience; their
          own terms and privacy notices apply. Nothing here limits rights that
          cannot lawfully be excluded.
        </p>
      </section>
      <section>
        <h2>Information and intellectual property</h2>
        <p>
          Text and design on this website are provided for general information
          and may not be copied for commercial use without permission. You may
          retain a copy of these terms and the{" "}
          <Link href="/privacy-policy">privacy notice</Link> for your records.
          Information you send us remains yours; how we handle personal data is
          explained in the privacy notice.
        </p>
      </section>
      <section>
        <h2>Contact and changes</h2>
        <p>
          For questions about these terms, email{" "}
          <a href="mailto:privacy@alderlegal.example.com">
            privacy@alderlegal.example.com
          </a>
          , or write to Alder Legal LLP, 40 Chancery Lane, London WC2A 1JA,
          United Kingdom. We may update these terms as the service changes. The
          effective date at the top identifies the current version.
        </p>
      </section>
    </LegalPage>
  );
}
