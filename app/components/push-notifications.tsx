"use client";
import { useState } from "react";
import { request } from "../lib/crm";

export function PushNotifications() {
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  async function change(enable: boolean) {
    setBusy(true);
    try {
      if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window))
        throw new Error("This browser does not support push notifications. On iPhone, add the CRM to your Home Screen first.");
      if (enable && await Notification.requestPermission() !== "granted")
        throw new Error("Notifications are blocked. Allow them in your browser's site settings, then try again.");
      const config = await request<{enabled: boolean; public_key: string}>("/api/notifications/config");
      if (enable && !config.enabled) throw new Error("Notifications are not yet configured on the server.");
      const registration = await navigator.serviceWorker.register("/crm-notifications.js");
      await navigator.serviceWorker.ready;
      let sub = await registration.pushManager.getSubscription();
      if (enable) {
        const raw = atob(config.public_key.replace(/-/g, "+").replace(/_/g, "/"));
        const key = Uint8Array.from(raw, (c) => c.charCodeAt(0));
        sub ??= await registration.pushManager.subscribe({userVisibleOnly: true, applicationServerKey: key});
        await request("/api/notifications/subscription", undefined, {method: "POST", body: JSON.stringify(sub.toJSON())});
        setStatus("Notifications enabled on this device. New WhatsApp messages will trigger an alert.");
      } else if (sub) {
        await request("/api/notifications/subscription", undefined, {method: "DELETE", body: JSON.stringify(sub.toJSON())});
        await sub.unsubscribe(); setStatus("Notifications disabled on this device.");
      } else setStatus("Notifications are already disabled on this device.");
    } catch (cause) { setStatus(cause instanceof Error ? cause.message : "Could not update notifications."); }
    finally { setBusy(false); }
  }
  return <section className="panel"><h2>Push notifications</h2>
    <p>Get an alert for new WhatsApp messages, even when the CRM tab is closed. Client details stay inside the CRM.</p>
    <button disabled={busy} onClick={() => void change(true)}>Enable notifications</button>{" "}
    <button disabled={busy} onClick={() => void change(false)}>Disable on this device</button>
    {status && <p role="status">{status}</p>}
  </section>;
}
