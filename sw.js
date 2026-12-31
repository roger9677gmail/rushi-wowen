'use strict';

const prefix = 'rushi-wowen-';
const APP_VERSION = '1.8.0';
const version = prefix + APP_VERSION;
const files = [
  './', './index.html', './style.css', './journal.js', './app.js', './manifest.webmanifest',
  './data/four.js', './data/zhuyin.js', './data/FOUR-SOURCES.md', './data/pypinyin-LICENSE.txt',
  './data/more.js', './data/MORE-SOURCES.md', './assets/more-covers.webp',
  './data/canon-index.js', './data/canon.js', './data/canon-zhuyin.js', './assets/canon-covers.webp',
  './data/FAHUA-GOLDEN-SOURCES.md', './data/HUAYAN-SOURCES.md',
  './assets/lotus.svg', './assets/temple.webp', './assets/covers.webp',
  './assets/icon-180.png', './assets/icon-192.png', './assets/icon-512.png', './assets/iphone.png',
  './assets/sutra.woff2', './assets/extra.woff2',
  './assets/rare.woff2', './assets/rare-LICENSE.txt',
  './assets/OFL.txt', './assets/extra-OFL.txt'
];

self.addEventListener('message', event => {
  if (event.data?.type === 'APP_VERSION') event.ports[0]?.postMessage({ version: APP_VERSION });
});

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(version);
    await cache.addAll(files.map(path => new Request(new URL(path, self.registration.scope), { cache: 'reload' })));
    // During a rollout the CDN might still serve the previous app bundle.
    const app = await cache.match('./app.js');
    if (!app || !(await app.text()).includes(`const APP_VERSION = '${APP_VERSION}';`)) {
      await caches.delete(version);
      throw new Error('App and service worker versions differ');
    }
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter(key => key.startsWith(prefix) && key !== version).map(key => caches.delete(key)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET' || !request.url.startsWith(self.registration.scope)) return;
  event.respondWith((async () => {
    const cache = await caches.open(version);
    const cached = await cache.match(request, { ignoreSearch: true });
    return cached || fetch(request);
  })());
});
