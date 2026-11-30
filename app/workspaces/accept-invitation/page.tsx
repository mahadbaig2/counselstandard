"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "../../components/ui";

export default function AcceptWorkspaceInvitation() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [signedOut, setSignedOut] = useState(false);
  const [error, setError] = useState("");
  async function accept() {
    const token = window.location.hash.slice(1);
    if (!/^[A-Za-z0-9_-]{43}$/.test(token)) {
      setError("The invitation link is missing or invalid.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const response = await fetch("/api/firm-workspaces/invitations/accept", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token }),
      });
      setSignedOut(response.status === 401);
      if (!response.ok) {
        const data = await response.json().catch(() => null);
        throw new Error(typeof data?.detail === "string" ? data.detail : "Could not accept this invitation.");
      }
      const { organization_id } = await response.json();
      router.replace(`/workspaces/${encodeURIComponent(organization_id)}`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not accept this invitation.");
    } finally {
      setBusy(false);
    }
  }
  return <main className="auth-shell"><section className="auth-card">
    <Link href="/workspaces" className="wordmark">Counsel Standard</Link>
    <h1>Join a firm workspace</h1>
    <p>Use the verified email address that received this invitation.</p>
    {error && <p role="alert" className="auth-error">{error}</p>}
    {signedOut && <p><Link href="/sign-in" target="_blank" rel="noopener noreferrer">Sign in in a new tab</Link>, then return here and accept the invitation.</p>}
    <Button type="button" disabled={busy} onClick={accept}>{busy ? "Accepting…" : "Accept invitation"}</Button>
  </section></main>;
}
