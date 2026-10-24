"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function AcceptInvite() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/onboarding" + window.location.hash);
  }, [router]);
  return (
    <main className="auth-shell">
      <p role="status">Opening your account setup…</p>
    </main>
  );
}
