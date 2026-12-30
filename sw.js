// The first app of this address was retired on 30 Dec 2026. A phone that still has its service worker fetches this file:
// it deletes the saved copies, removes itself and serves nothing.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => {
  e.waitUntil((async () => {
    for (const k of await caches.keys()) if (k.startsWith('mwx-')) await caches.delete(k);
    await self.registration.unregister();
  })());
});
