"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { browserAuth } from "../lib/auth";
import { request } from "../lib/crm";
import { Button } from "../components/ui";

export default function SignIn() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [recovery, setRecovery] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [testMode, setTestMode] = useState(false);
  useEffect(() => {
    void browserAuth()
      .then(({ testAuthEnabled }) => setTestMode(testAuthEnabled))
      .catch(() => {});
  }, []);
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const { client } = await browserAuth();
      if (!client)
        throw new Error(
          "This is an isolated test workspace. Use the configured test account.",
        );
      if (recovery) {
        const { error } = await client.auth.resetPasswordForEmail(email, {
          redirectTo: window.location.origin + "/onboarding?recovery=1",
        });
        if (error)
          throw new Error(
            "Unable to request a reset right now. Please retry or ask management for help.",
          );
        setMessage(
          "If this address has an account, a password reset link will arrive shortly.",
        );
      } else {
        const { error } = await client.auth.signInWithPassword({
          email,
          password,
        });
        setPassword("");
        if (error)
          throw new Error("Unable to sign in. Check your email and password.");
        try {
          const profile = await request<{ onboarding_complete: boolean }>(
            "/api/profile",
          );
          router.replace(profile.onboarding_complete ? "/" : "/onboarding");
        } catch {
          await client.auth.signOut();
          throw new Error(
            "This account does not have active CRM access. Contact management.",
          );
        }
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Sign-in failed.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="auth-shell">
      <div className="auth-intro">
        <span className="eyebrow">COUNSEL STANDARD</span>
        <h1>
          Your work.
          <br />
          One connected workspace.
        </h1>
        <p>
          Manage enquiries, collaborate with your team, and keep every next step
          on track.
        </p>
      </div>
      <section className="auth-card">
        <Link href="/sign-in" className="wordmark">
          Counsel Standard<span>Staff workspace</span>
        </Link>
        <h2>{recovery ? "Reset your password" : "Welcome back"}</h2>
        <p>
          {recovery
            ? "Enter your staff email to request a reset link."
            : "Sign in with the account provided by management."}
        </p>
        {error && (
          <p className="auth-error" role="alert">
            {error}
          </p>
        )}
        {message && <p role="status">{message}</p>}
        <form onSubmit={submit}>
          <div className="field">
            <label htmlFor="email">Email address</label>
            <input
              id="email"
              type="email"
              autoComplete="username"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          {!recovery && (
            <div className="field">
              <label htmlFor="password">Password</label>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
          )}
          <Button variant="primary" type="submit" disabled={busy}>
            {busy ? "Please wait…" : recovery ? "Send reset link" : "Sign in"}
          </Button>
        </form>
        <Button
          variant="quiet"
          disabled={busy}
          onClick={() => {
            setRecovery(!recovery);
            setError("");
            setMessage("");
          }}
        >
          {recovery ? "Back to sign in" : "Forgot password?"}
        </Button>
        <p className="auth-note">
          New to the team? Open your invitation to activate your account. Only
          management can add staff.
        </p>
        {testMode && (
          <Button
            onClick={() => {
              localStorage.setItem("counsel-test-user", "usr-demo-manager");
              router.replace("/");
            }}
          >
            Open workspace as Eleanor Vance
          </Button>
        )}
        <p className="auth-legal-links">
          <Link href="/privacy-policy">Privacy notice</Link>
          <span aria-hidden="true">·</span>
          <Link href="/terms-and-conditions">Terms and conditions</Link>
        </p>
      </section>
    </main>
  );
}
