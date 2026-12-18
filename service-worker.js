// モジツール Service Worker
// オフラインでも主要ページを開けるよう、アプリの構成ファイルをキャッシュする。
const CACHE_NAME = 'mojitool-cache-v12';
const APP_SHELL = [
  './',
  './index.html',
  './about.html',
  './privacy.html',
  './contact.html',
  './usage.html',
  './faq.html',
  './manifest.json',
  './icon-192.png',
  './icon-512.png',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(APP_SHELL))
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key)))
    )
  );
  self.clients.claim();
});

// キャッシュ優先、なければネットワークから取得しつつキャッシュを更新する。
// ネットワークに繋がらない場合は、古いキャッシュがあればそれを返す。
self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') return;
  event.respondWith(
    caches.match(event.request).then((cached) => {
      const fetchPromise = fetch(event.request)
        .then((response) => {
          if (response && response.ok) {
            const clone = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone));
          }
          return response;
        })
        .catch(() => cached);
      return cached || fetchPromise;
    })
  );
});
