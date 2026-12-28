'use strict';

const prefix = 'rushi-wowen-';
const version = prefix + '1.1.0';
const files = [
  './', './index.html', './style.css', './app.js', './manifest.webmanifest',
  './data/four.js', './data/zhuyin.js', './data/FOUR-SOURCES.md', './data/pypinyin-LICENSE.txt',
  './assets/lotus.svg', './assets/temple.webp', './assets/covers.webp',
  './assets/icon-180.png', './assets/icon-192.png', './assets/icon-512.png', './assets/iphone.png',
  './assets/sutra.woff2', './assets/extra.woff2',
  './assets/OFL.txt', './assets/extra-OFL.txt'
];

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(version);
    await cache.addAll(files.map(path => new Request(new URL(path, self.registration.scope), { cache: 'reload' })));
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
