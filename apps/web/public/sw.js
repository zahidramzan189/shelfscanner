// ShelfScanner does not use a service worker. This file exists so that a service worker
// left behind by another app on the same localhost port (a common cause of
// "Cannot read properties of undefined (reading 'call')") replaces itself with this one,
// clears its caches, unregisters, and reloads the page with fresh code.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      const keys = await caches.keys();
      await Promise.all(keys.map((k) => caches.delete(k)));
      await self.registration.unregister();
      const clients = await self.clients.matchAll({ type: "window" });
      clients.forEach((c) => c.navigate(c.url));
    })(),
  );
});
