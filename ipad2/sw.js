/* Only used in modern browsers. Safari 9 reads offline.appcache directly. */
const prefix = 'ipad2-sutra-';
const build = 'd46b37afef3db622';
const bucket = prefix + build;
self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const response = await fetch('./offline.appcache', {cache: 'reload'});
    if (!response.ok) throw Error('Cannot read offline catalog');
    const text = await response.text();
    if (!text.includes('# build ' + build)) throw Error('Incomplete release');
    const files = text.split('CACHE:')[1].split('NETWORK:')[0].trim().split(/\s+/);
    const cache = await caches.open(bucket);
    for (let i = 0; i < files.length; i += 8) {
      await cache.addAll(files.slice(i, i + 8).map(name =>
        new Request(new URL(name, self.registration.scope), {cache: 'reload'})));
    }
  })());
});
self.addEventListener('message', event => {
  if (event.data === 'apply') event.waitUntil(self.skipWaiting());
});
self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const old = (await caches.keys()).filter(name => name.startsWith(prefix) && name !== bucket);
    await Promise.all(old.map(name => caches.delete(name)));
    await self.clients.claim();
  })());
});
self.addEventListener('fetch', event => {
  if (event.request.method !== 'GET' || !event.request.url.startsWith(self.registration.scope)) return;
  event.respondWith((async () => {
    const cache = await caches.open(bucket);
    return await cache.match(event.request, {ignoreSearch: true}) || fetch(event.request);
  })());
});
