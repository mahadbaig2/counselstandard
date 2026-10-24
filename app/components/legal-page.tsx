import Link from "next/link";
import type { ReactNode } from "react";

type LegalPageProps = {
  title: string;
  introduction: string;
  children: ReactNode;
};

export function LegalPage({ title, introduction, children }: LegalPageProps) {
  return (
    <div className="legal-page">
      <a className="skip-link" href="#legal-content">
        Skip to content
      </a>
      <header className="legal-header">
        <Link href="/sign-in" className="legal-brand" aria-label="SAK OS sign in">
          SAK OS <span>by SAK Law Chamber</span>
        </Link>
        <nav aria-label="Legal pages" className="legal-nav">
          <Link href="/privacy-policy">Privacy</Link>
          <Link href="/terms-and-conditions">Terms</Link>
        </nav>
      </header>
      <main id="legal-content" className="legal-main">
        <div className="legal-intro">
          <p className="legal-eyebrow">SAK LAW CHAMBER · PUBLIC INFORMATION</p>
          <h1>{title}</h1>
          <p>{introduction}</p>
          <p className="legal-date">Effective 16 October 2026</p>
        </div>
        <div className="legal-content">{children}</div>
      </main>
      <footer className="legal-footer">
        <span>© SAK Law Chamber</span>
        <div>
          <Link href="/privacy-policy">Privacy notice</Link>
          <Link href="/terms-and-conditions">Terms and conditions</Link>
          <a href="mailto:clientsupport@euvisacentre.com">Contact us</a>
        </div>
      </footer>
    </div>
  );
}
