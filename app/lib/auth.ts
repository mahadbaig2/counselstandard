"use client";

import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import { createAuthClient } from "@neon/auth/next";

export const neonClient = createAuthClient();

type AuthSetup = { client: SupabaseClient | null; testAuthEnabled: boolean; neon?: boolean };
let setup: Promise<AuthSetup> | undefined;

export function browserAuth(): Promise<AuthSetup> {
  setup ??= fetch("/api/workspace-auth", { cache: "no-store" })
    .then(async (response) => response.ok && (await response.json()).neon === true)
    .then(async (neon) => {
      if (neon) return { client: null, testAuthEnabled: false, neon: true };
      const response = await fetch("/api/auth/config", { cache: "no-store" });
      if (!response.ok)
        throw new Error(
          "Sign-in is temporarily unavailable. Please try again or contact management.",
        );
      const config = await response.json();
      if (config.testAuthEnabled === true)
        return { client: null, testAuthEnabled: true };
      return {
        client: createClient(config.url, config.publishableKey, {
          auth: {
            persistSession: true,
            autoRefreshToken: true,
            detectSessionInUrl: true,
            storageKey: "counsel-standard-staff",
          },
        }),
        testAuthEnabled: false,
      };
    })
    .catch((error) => {
      setup = undefined;
      throw error;
    });
  return setup;
}

const LEGACY_USER_MAP: Record<string, string> = {
  "usr-test-manager-001": "usr-demo-manager",
  "usr-test-staff-001": "usr-demo-solicitor",
  "usr-test-restricted-001": "usr-demo-reviewer",
};

export function normalizeTestUserId(id: string | null | undefined): string {
  if (!id) return "usr-demo-manager";
  return LEGACY_USER_MAP[id] || id;
}

export function getPresentationMode(): boolean {
  if (typeof window === "undefined") return true;
  const params = new URLSearchParams(window.location.search);
  if (params.get("presentation") === "1") {
    localStorage.setItem("counsel-presentation-mode", "true");
    return true;
  }
  if (params.get("presentation") === "0" || params.get("dev") === "1") {
    localStorage.setItem("counsel-presentation-mode", "false");
    return false;
  }
  const stored = localStorage.getItem("counsel-presentation-mode");
  if (stored === "false") return false;
  return true;
}

export function setPresentationMode(enabled: boolean) {
  if (typeof window === "undefined") return;
  localStorage.setItem("counsel-presentation-mode", enabled ? "true" : "false");
  window.dispatchEvent(new Event("counsel-presentation-mode-changed"));
}

export async function staffHeaders(testUserId?: string): Promise<Headers> {
  const { client, testAuthEnabled, neon } = await browserAuth();
  const headers = new Headers();
  if (neon) return headers;
  if (testAuthEnabled) {
    const rawId = testUserId || localStorage.getItem("counsel-test-user");
    const id = normalizeTestUserId(rawId);
    if (rawId && LEGACY_USER_MAP[rawId]) {
      localStorage.setItem("counsel-test-user", id);
    }
    if (id) headers.set("X-User-Id", id);
  } else if (client) {
    const { data, error } = await client.auth.getSession();
    if (error) throw error;
    if (data.session)
      headers.set("Authorization", `Bearer ${data.session.access_token}`);
  }
  return headers;
}

export async function signOut() {
  const { client, neon } = await browserAuth();
  if (neon) {
    const { error } = await neonClient.signOut();
    if (error) throw new Error("Sign-out could not be completed. Please retry.");
  } else if (client) {
    const { error } = await client.auth.signOut();
    if (error)
      throw new Error("Sign-out could not be completed. Please retry.");
  }
  localStorage.removeItem("counsel-test-user");
  window.dispatchEvent(new Event("counsel-session-expired"));
}

export type Profile = {
  id: string;
  name: string;
  email: string;
  role_id: string;
  role_name: string;
  permissions: string[];
  is_active: boolean;
  is_test: boolean;
  status: string;
  delivery: string | null;
  last_error: string | null;
  timezone: string;
  onboarding_complete: boolean;
  version: number;
};
