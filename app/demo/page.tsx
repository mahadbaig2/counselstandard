import { redirect } from "next/navigation";
import { NeonSignOut } from "../components/neon-account-form";
import { getNeonAuth } from "../lib/neon-auth-server";
import fixtures from "../../fixtures/pilot_fictional_records.json";

export const dynamic = "force-dynamic";

export default async function DemoPage() {
  const auth = getNeonAuth();
  const session = auth ? (await auth.getSession()).data : null;
  if (!session?.user.emailVerified) redirect("/sign-in");

  const contacts = new Map(fixtures.contacts.filter((contact) => contact.is_test).map((contact) => [contact.id, contact.full_name]));
  const enquiries = fixtures.enquiries.filter((enquiry) => enquiry.is_test && contacts.has(enquiry.contact_id));

  return (
    <main className="mx-auto w-full max-w-5xl px-5 py-10 sm:px-8">
      <header className="mb-8 flex flex-wrap items-start justify-between gap-5">
        <div>
          <p className="eyebrow">Counsel Standard</p>
          <h1 className="text-3xl font-bold">Demo workspace</h1>
          <p className="mt-2">Signed in as {session.user.name}. These enquiries are fictional and read-only.</p>
        </div>
        <NeonSignOut />
      </header>
      <section aria-labelledby="demo-enquiries" className="rounded-lg border border-slate-200 bg-white p-5">
        <h2 id="demo-enquiries" className="mb-3 text-xl font-semibold">Enquiries</h2>
        <ul className="divide-y divide-slate-200">
          {enquiries.map((enquiry) => (
            <li key={enquiry.id} className="py-4">
              <p className="text-sm text-slate-600">{enquiry.display_id} · {enquiry.stage.replaceAll("_", " ")}</p>
              <h3 className="font-semibold">{contacts.get(enquiry.contact_id)}</h3>
              <p className="mt-1">{enquiry.original_request}</p>
              {enquiry.next_action && <p className="mt-2 text-sm text-slate-600">Next step · {enquiry.next_action}</p>}
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
