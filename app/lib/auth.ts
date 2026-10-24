"use client";

import { createClient, type SupabaseClient } from "@supabase/supabase-js";

type AuthSetup = { client: SupabaseClient | null; testAuthEnabled: boolean };
let setup: Promise<AuthSetup> | undefined;

export function browserAuth(): Promise<AuthSetup> {
  setup ??= fetch("/api/auth/config", { cache: "no-store" })
    .then(async (response) => {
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
            storageKey: "sak-os-staff",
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

export async function staffHeaders(testUserId?: string): Promise<Headers> {
  const { client, testAuthEnabled } = await browserAuth();
  const headers = new Headers();
  if (testAuthEnabled) {
    const id = testUserId || localStorage.getItem("sak-test-user");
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
  const { client } = await browserAuth();
  if (client) {
    const { error } = await client.auth.signOut();
    if (error)
      throw new Error("Sign-out could not be completed. Please retry.");
  }
  localStorage.removeItem("sak-test-user");
  window.dispatchEvent(new Event("sak-session-expired"));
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
