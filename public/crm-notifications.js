self.addEventListener("push", (event) => {
  const data = event.data ? event.data.json() : {};
  event.waitUntil(self.registration.showNotification(data.title || "Counsel Standard", {
    body: data.body || "New CRM activity", tag: data.tag || "counsel-standard", data: { url: "/" }
  }));
});
self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil(clients.matchAll({type: "window", includeUncontrolled: true}).then(async (windows) => {
    for (const client of windows) if (new URL(client.url).origin === self.location.origin) return client.focus();
    return clients.openWindow("/");
  }));
});
