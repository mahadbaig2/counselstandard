"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { createAuthClient } from "@neon/auth/next";
import { Button } from "./ui";

const auth = createAuthClient();
const workspacePath = "/workspaces";

type Step = "credentials" | "verify" | "recover" | "reset";

export function NeonAccountForm({
  create = false,
  initialStep = "credentials",
}: {
  create?: boolean;
  initialStep?: "credentials" | "recover";
}) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [step, setStep] = useState<Step>(initialStep);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  async function resendVerification() {
    if (!email) {
      setError("Enter your email address first.");
      return;
    }
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const delivery = await auth.emailOtp.sendVerificationOtp({ email, type: "email-verification" });
      if (delivery.error) throw new Error("Could not resend the verification code. Try again shortly.");
      setNotice(`A new verification code was sent to ${email}.`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not resend the verification code.");
    } finally {
      setBusy(false);
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    try {
      if (step === "recover") {
        const result = await auth.emailOtp.requestPasswordReset({ email });
        if (result.error) throw new Error("Could not request a reset code. Check your email and try again.");
        setStep("reset");
        setNotice(`Password reset code sent to ${email}.`);
        return;
      }

      if (step === "reset") {
        const result = await auth.emailOtp.resetPassword({ email, otp: code, password });
        if (result.error) throw new Error("Could not reset your password. Check the code and try again.");
        setCode("");
        setPassword("");
        setStep("credentials");
        setNotice("Password updated. Sign in with your new password.");
        return;
      }

      if (step === "verify") {
        const result = await auth.emailOtp.verifyEmail({ email, otp: code });
        if (result.error) throw new Error("That verification code could not be accepted. Check it and try again.");
      } else if (create) {
        const result = await auth.signUp.email({ name: name.trim(), email, password });
        if (result.error) throw new Error("Could not create the account. Try signing in if you already registered.");
        if (!result.data?.token) {
          setStep("verify");
          return;
        }
        window.location.assign(workspacePath);
        return;
      }

      const result = await auth.signIn.email({ email, password });
      if (result.error) {
        if (result.error.code === "EMAIL_NOT_VERIFIED") {
          const delivery = await auth.emailOtp.sendVerificationOtp({ email, type: "email-verification" });
          if (delivery.error) throw new Error("Could not send a verification code. Try again shortly.");
          setStep("verify");
          return;
        }
        throw new Error("Could not sign in. Check your email and password.");
      }
      window.location.assign(workspacePath);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Account access is temporarily unavailable.");
    } finally {
      setBusy(false);
    }
  }

  const verify = step === "verify";
  const recover = step === "recover";
  const reset = step === "reset";
  const title = verify
    ? "Verify your email"
    : recover
      ? "Reset your password"
      : reset
        ? "Choose a new password"
        : create
          ? "Create your account"
          : "Welcome back";
  const action = verify
    ? "Verify email"
    : recover
      ? "Send reset code"
      : reset
        ? "Reset password"
        : create
          ? "Create account"
          : "Sign in";

  return (
    <main className="auth-shell">
      <div className="auth-intro">
        <span className="eyebrow">COUNSEL STANDARD</span>
        <h1>Client intake, matters, and team workflows in one workspace.</h1>
        <p>Manage enquiries, WhatsApp conversations, documents, and reviewed AI follow-ups for your legal practice.</p>
      </div>
      <section className="auth-card">
        <Link href="/sign-in" className="wordmark">Counsel Standard<span>Legal CRM</span></Link>
        <h2>{title}</h2>
        {(verify || reset) && <p>Enter the 6-digit code sent to <strong>{email}</strong>.</p>}
        {recover && <p>Enter your account email and we will send a 6-digit password reset code.</p>}
        {step === "credentials" && (
          <p>{create ? "Create your firm user account to set up or join a workspace." : "Sign in to open your firm workspace."}</p>
        )}
        {notice && <p role="status" className="rounded-md bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{notice}</p>}
        {error && <p className="auth-error" role="alert">{error}</p>}
        <form onSubmit={submit}>
          {create && step === "credentials" && (
            <div className="field">
              <label htmlFor="account-name">Full name</label>
              <input
                id="account-name"
                autoComplete="name"
                required
                minLength={2}
                maxLength={120}
                value={name}
                onChange={(event) => setName(event.target.value)}
              />
            </div>
          )}
          {!verify && !reset && (
            <div className="field">
              <label htmlFor="account-email">Email address</label>
              <input
                id="account-email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(event) => setEmail(event.target.value.trim())}
              />
            </div>
          )}
          {(verify || reset) && (
            <div className="field">
              <label htmlFor="account-code">Verification code</label>
              <input
                id="account-code"
                inputMode="numeric"
                autoComplete="one-time-code"
                required
                pattern="[0-9]{6}"
                value={code}
                onChange={(event) => setCode(event.target.value)}
              />
            </div>
          )}
          {!verify && !recover && (
            <div className="field">
              <label htmlFor="account-password">{reset ? "New password" : "Password"}</label>
              <input
                id="account-password"
                type="password"
                autoComplete={create || reset ? "new-password" : "current-password"}
                required
                minLength={create || reset ? 12 : undefined}
                maxLength={128}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
              {(create || reset) && <p className="auth-note">Use at least 12 characters.</p>}
            </div>
          )}
          <Button variant="primary" type="submit" disabled={busy}>{busy ? "Please wait…" : action}</Button>
        </form>
        {verify && (
          <Button variant="quiet" type="button" onClick={resendVerification} disabled={busy}>
            Resend verification code
          </Button>
        )}
        {!create && step === "credentials" && (
          <div className="flex items-center justify-between gap-3 pt-1">
            <Button variant="quiet" type="button" onClick={() => { setError(""); setNotice(""); setPassword(""); setStep("recover"); }}>
              Forgot password?
            </Button>
            <Link href="/forgot-password" className="text-xs text-slate-500 underline">Reset page</Link>
          </div>
        )}
        {(recover || reset) && (
          <Button variant="quiet" type="button" onClick={() => { setError(""); setNotice(""); setCode(""); setStep("credentials"); }}>
            Back to sign in
          </Button>
        )}
        <p className="auth-note">
          {create ? <>Already registered? <Link href="/sign-in">Sign in</Link></> : <>New to Counsel Standard? <Link href="/create-account">Create an account</Link></>}
        </p>
      </section>
    </main>
  );
}

export function NeonSignOut() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);

  async function signOut() {
    setBusy(true);
    setError(false);
    try {
      const result = await auth.signOut();
      if (result.error) throw new Error("Sign-out failed.");
      window.location.assign("/sign-in");
    } catch {
      setError(true);
      setBusy(false);
    }
  }

  return (
    <div>
      <Button onClick={signOut} disabled={busy}>{busy ? "Signing out…" : "Sign out"}</Button>
      {error && <p role="alert">Could not sign out. Please retry.</p>}
    </div>
  );
}
