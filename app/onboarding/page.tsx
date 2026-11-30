"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { StaffGate, useStaff } from "../components/staff-gate";
import { Button } from "../components/ui";
import { browserAuth, signOut } from "../lib/auth";
import { request } from "../lib/crm";

function Onboarding() {
  const router = useRouter();
  const { profile, testMode } = useStaff();
  const [name, setName] = useState(profile.name);
  const [timezone, setTimezone] = useState(profile.timezone);
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    if (!testMode && (password.length < 12 || password !== confirm))
      return setError(
        "Use at least 12 characters and enter the same password twice.",
      );
    setBusy(true);
    try {
      const { client } = await browserAuth();
      if (client) {
        const { error } = await client.auth.updateUser({ password });
        if (error)
          throw new Error(
            "Your password could not be updated. The link may have expired; request a new invitation or reset link.",
          );
      }
      await request("/api/profile", undefined, {
        method: "PATCH",
        body: JSON.stringify({ name, timezone }),
      });
      setPassword("");
      setConfirm("");
      router.replace("/");
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : "Unable to complete setup.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="auth-shell">
      <section className="auth-card onboarding-card">
        <span className="eyebrow">COUNSEL STANDARD · YOUR ACCOUNT</span>
        <h1>
          {profile.onboarding_complete
            ? "Set a new password"
            : "Welcome to the team"}
        </h1>
        <p>
          Your account is connected. Set your password and confirm your profile
          to start working.
        </p>
        <div className="identity-summary">
          <strong>{profile.email}</strong>
          <span>{profile.role_name}</span>
        </div>
        {error && (
          <p role="alert" className="auth-error">
            {error}
          </p>
        )}
        <form onSubmit={submit}>
          <div className="field">
            <label htmlFor="full-name">Full name</label>
            <input
              id="full-name"
              required
              minLength={2}
              maxLength={255}
              autoComplete="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="timezone">Timezone</label>
            <select
              id="timezone"
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
            >
              {["UTC", "Europe/London", "America/New_York", "Asia/Karachi", "Asia/Dubai"].map(
                (zone) => (
                  <option key={zone}>{zone}</option>
                ),
              )}
            </select>
          </div>
          <div className="field">
            <label htmlFor="new-password">New password</label>
            <input
              id="new-password"
              type="password"
              autoComplete="new-password"
              minLength={12}
              required={!testMode}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
            <small>At least 12 characters.</small>
          </div>
          <div className="field">
            <label htmlFor="confirm-password">Confirm password</label>
            <input
              id="confirm-password"
              type="password"
              autoComplete="new-password"
              required={!testMode}
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
            />
          </div>
          <Button variant="primary" type="submit" disabled={busy}>
            {busy ? "Saving…" : "Complete setup"}
          </Button>
        </form>
        <Button
          variant="quiet"
          onClick={() => signOut().catch((e) => setError(e.message))}
        >
          Sign out
        </Button>
      </section>
    </main>
  );
}

export default function Page() {
  return (
    <StaffGate onboarding>
      <Onboarding />
    </StaffGate>
  );
}
