"use client";

import { useEffect, useState, type FormEvent } from "react";
import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import Link from "next/link";
import { Button } from "./ui";

type Details = {
  authorization_id: string;
  client: { id: string; name: string };
  redirect_uri: string;
  scope?: string;
};
type Staff = { name: string; permissions: string[] };

export default function ConsentFlow({ authorizationId }: { authorizationId: string }) {
  const [client, setClient] = useState<SupabaseClient | null>(null);
  const [details, setDetails] = useState<Details | null>(null);
  const [staff, setStaff] = useState<Staff | null>(null);
  const [error, setError] = useState(authorizationId ? "" : "Missing authorization request. Start the connection from Claude or ChatGPT.");
  const [busy, setBusy] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  useEffect(() => {
    if (!authorizationId) return;
    let active = true;
    fetch("/api/auth/config", { cache: "no-store" })
      .then(async (response) => {
        if (!response.ok) throw new Error("Staff sign-in is awaiting configuration. Contact your maintainer.");
        const config = await response.json();
        if (active) setClient(createClient(config.url, config.publishableKey, {
          auth: { persistSession: false, autoRefreshToken: true, detectSessionInUrl: false },
        }));
      })
      .catch((cause) => { if (active) setError(cause.message); });
    return () => { active = false; };
  }, [authorizationId]);

  async function signIn(event: FormEvent) {
    event.preventDefault();
    if (!client) return;
    setBusy(true);
    setError("");
    try {
      const { data: login, error: loginError } = await client.auth.signInWithPassword({ email, password });
      setPassword("");
      if (loginError || !login.session) throw new Error("Sign-in failed. Check your staff account credentials.");
      const { data, error: detailsError } = await client.auth.oauth.getAuthorizationDetails(authorizationId);
      if (detailsError || !data) throw new Error("This connection request is invalid or expired. Start it again in your assistant.");
      // Supabase may return a callback immediately for a previously approved grant.
      // Check staff access even on that path before returning to the client.
      const response = await fetch("/api/auth/staff", {
        headers: { Authorization: `Bearer ${login.session.access_token}` }, cache: "no-store",
      });
      if (!response.ok) throw new Error("Your account has no active Counsel Standard staff mapping. Contact your maintainer.");
      const identity = await response.json();
      if (!("authorization_id" in data)) {
        returnToClient(data.redirect_url);
        return;
      }
      setStaff(identity);
      setDetails(data as Details);
    } catch (cause) {
      await client.auth.signOut();
      setError(cause instanceof Error ? cause.message : "Unable to sign in.");
    } finally {
      setBusy(false);
    }
  }

  function returnToClient(value: string) {
    const url = new URL(value);
    if (url.protocol !== "https:") throw new Error("The assistant callback must use HTTPS.");
    window.location.assign(url.href);
  }

  async function decide(approve: boolean) {
    if (!client) return;
    setBusy(true);
    setError("");
    try {
      const { data, error: decisionError } = approve
        ? await client.auth.oauth.approveAuthorization(authorizationId, { skipBrowserRedirect: true })
        : await client.auth.oauth.denyAuthorization(authorizationId, { skipBrowserRedirect: true });
      if (decisionError || !data) throw new Error("Unable to save your decision. The request may have expired.");
      returnToClient(data.redirect_url);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to save your decision.");
      setBusy(false);
    }
  }

  return (
    <main className="main-content oauth-consent">
      <Link className="eyebrow" href="/">Counsel Standard</Link>
      <section className="counsel-panel">
        <h1 className="counsel-page-title">Connect your assistant</h1>
        <p>Sign in with your individual staff account to review this connection.</p>
        {error && <p role="alert">{error}</p>}
        {!details ? (
          <form onSubmit={signIn}>
            <div className="field">
              <label htmlFor="staff-email">Staff email</label>
              <input id="staff-email" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="staff-password">Password</label>
              <input id="staff-password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
            </div>
            <Button variant="primary" type="submit" disabled={!client || busy}>{busy ? "Signing in…" : "Sign in"}</Button>
            <p>Accounts are provided by your maintainer. This page does not create accounts or change your staff role.</p>
          </form>
        ) : (
          <>
            <h2>Allow {details.client.name} to access Counsel Standard?</h2>
            <p>Signed in as {staff?.name}. This assistant can use your current staff permissions:</p>
            <ul>{staff?.permissions.map((permission) => <li key={permission}>{permission}</li>)}</ul>
            <p>Account information requested: {details.scope || "Basic sign-in"}.</p>
            <p>Return address: <code>{details.redirect_uri}</code></p>
            <p>Approval includes permitted record changes. You can revoke the connection in your assistant’s settings.</p>
            <div className="showcase-row">
              <Button variant="primary" disabled={busy} onClick={() => decide(true)}>Approve access</Button>
              <Button disabled={busy} onClick={() => decide(false)}>Deny access</Button>
            </div>
          </>
        )}
      </section>
    </main>
  );
}
