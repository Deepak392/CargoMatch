self.addEventListener("push", event => {
  const message = event.data?.json()?.message;
  event.waitUntil(self.registration.showNotification("CargoMatch", {
    body: typeof message === "string" ? message : "There is an update to your shipment activity.",
    icon: "/app-icon-blue-192.png?v=2",
  }));
});

self.addEventListener("notificationclick", event => {
  event.notification.close();
  event.waitUntil((async () => {
    const dashboard = new URL("/dashboard", self.location.origin).href;
    const windows = await self.clients.matchAll({type: "window", includeUncontrolled: true});
    const existing = windows.find(window => window.url === dashboard);
    if (existing) await existing.focus();
    else await self.clients.openWindow(dashboard);
  })());
});
