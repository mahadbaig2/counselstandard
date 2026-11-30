"use client";

import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { browserAuth, neonClient, type Profile } from "../lib/auth";
import { request } from "../lib/crm";

const StaffContext = createContext<{
  profile: Profile;
  user: Profile;
  testMode: boolean;
} | null>(null);
export function useStaff() {
  const value = useContext(StaffContext);
  if (!value) throw new Error("StaffGate is required.");
  return value;
}

export function StaffGate({
  children,
  onboarding = false,
}: {
  children: ReactNode;
  onboarding?: boolean;
}) {
  const router = useRouter();
  const [identity, setIdentity] = useState<{
    profile: Profile;
    user: Profile;
    testMode: boolean;
  } | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    const expired = () => {
      router.replace("/sign-in");
    };
    window.addEventListener("counsel-session-expired", expired);
    let unsubscribe: (() => void) | undefined;
    async function load() {
      try {
        const { client, testAuthEnabled, neon } = await browserAuth();
        const neonUser = neon ? (await neonClient.getSession()).data?.user : null;
        const session = client
          ? (await client.auth.getSession()).data.session
          : null;
        if (
          !session && !neonUser?.emailVerified &&
          !(testAuthEnabled && localStorage.getItem("counsel-test-user"))
        ) {
          if (onboarding) {
            if (active)
              setError(
                "This setup link is invalid or expired. Ask management for a new invitation, or request a password reset.",
              );
            return;
          }
          return expired();
        }
        const profile = await request<Profile>("/api/profile");
        if (!onboarding && !profile.onboarding_complete)
          return router.replace("/onboarding");
        const displayedProfile = neonUser ? { ...profile, name: neonUser.name, email: neonUser.email } : profile;
        if (active) setIdentity({ profile: displayedProfile, user: displayedProfile, testMode: testAuthEnabled });
        if (client && active) {
          const { data } = client.auth.onAuthStateChange((event) => {
            if (event === "SIGNED_OUT") expired();
          });
          unsubscribe = () => data.subscription.unsubscribe();
        }
      } catch (cause) {
        if (active)
          setError(
            cause instanceof Error
              ? cause.message
              : "Unable to load your staff account.",
          );
      }
    }
    void load();
    return () => {
      active = false;
      unsubscribe?.();
      window.removeEventListener("counsel-session-expired", expired);
    };
  }, [onboarding, router]);
  if (!identity)
    return (
      <main className="auth-shell">
        <section className="auth-card">
          <Link href="/sign-in" className="wordmark">
            Counsel Standard
          </Link>
          {error ? (
            <>
              <p role="alert">{error}</p>
              <Link href="/sign-in">Return to sign in</Link>
              <button
                className="button"
                onClick={() => window.location.reload()}
              >
                Try again
              </button>
            </>
          ) : (
            <p role="status">Loading your workspace…</p>
          )}
        </section>
      </main>
    );
  return (
    <StaffContext.Provider value={identity}>{children}</StaffContext.Provider>
  );
}
