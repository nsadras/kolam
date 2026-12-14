const cacheName = "kolam-display-v1";
self.addEventListener("install", event => {
  event.waitUntil((async () => {
    const cache = await caches.open(cacheName);
    await cache.add("/");
    // Seed the image even when the first page load preceded worker activation.
    const art = await fetch("/art.jpg", {cache: "no-store"});
    if (art.ok) await cache.put("/art.jpg", art);
    await self.skipWaiting();
  })());
});
self.addEventListener("activate", event => event.waitUntil(self.clients.claim()));
self.addEventListener("fetch", event => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET") return;
  if (url.origin !== self.location.origin || !["/", "/art.jpg"].includes(url.pathname)) return;
  event.respondWith((async () => {
    const cache = await caches.open(cacheName);
    try {
      const response = await fetch(event.request);
      if (response.ok) await cache.put(url.pathname, response.clone());
      if (response.ok || response.status === 304) return response;
      return await cache.match(url.pathname) || response;
    } catch {
      return await cache.match(url.pathname) || Response.error();
    }
  })());
});
