/* ============================================================
   sw.js  ·  微雨窗前 Service Worker
   Strategy:
     · App Shell  → Cache First (fast loads)
     · CWA API    → Network First, fallback to cache
     · Assets     → Stale-While-Revalidate
   ============================================================ */

const CACHE_VERSION   = 'v1.0.0';
const SHELL_CACHE     = `weather-shell-${CACHE_VERSION}`;
const DATA_CACHE      = `weather-data-${CACHE_VERSION}`;
const ASSETS_CACHE    = `weather-assets-${CACHE_VERSION}`;

// App Shell – these are cached at install time
const SHELL_URLS = [
  '/',
  '/index.html',
  '/manifest.json',
  '/icons/icon-192x192.png',
  '/icons/icon-512x512.png',
];

// ── Install ──────────────────────────────────────────────────────────────────
self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(SHELL_CACHE)
      .then(cache => cache.addAll(SHELL_URLS))
      .then(() => self.skipWaiting())
  );
});

// ── Activate ─────────────────────────────────────────────────────────────────
self.addEventListener('activate', event => {
  const keep = [SHELL_CACHE, DATA_CACHE, ASSETS_CACHE];
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(
        keys.filter(k => !keep.includes(k)).map(k => caches.delete(k))
      ))
      .then(() => self.clients.claim())
  );
});

// ── Fetch ─────────────────────────────────────────────────────────────────────
self.addEventListener('fetch', event => {
  const { request } = event;
  const url = new URL(request.url);

  // 1. CWA / opendata API  →  Network First
  if (url.hostname.includes('opendata.cwa.gov.tw') ||
      url.hostname.includes('api.cwa.gov.tw')) {
    event.respondWith(networkFirst(request, DATA_CACHE));
    return;
  }

  // 2. App Shell  →  Cache First
  if (SHELL_URLS.includes(url.pathname) ||
      url.pathname === '/' ||
      url.pathname.endsWith('.html')) {
    event.respondWith(cacheFirst(request, SHELL_CACHE));
    return;
  }

  // 3. Static assets (fonts, images, JS, CSS)  →  Stale-While-Revalidate
  if (/\.(png|jpg|webp|svg|ico|woff2?|ttf|js|css)$/i.test(url.pathname)) {
    event.respondWith(staleWhileRevalidate(request, ASSETS_CACHE));
    return;
  }

  // 4. Everything else  →  Network with cache fallback
  event.respondWith(networkFirst(request, DATA_CACHE));
});

// ── Strategies ────────────────────────────────────────────────────────────────

async function cacheFirst(request, cacheName) {
  const cached = await caches.match(request);
  if (cached) return cached;
  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(cacheName);
      cache.put(request, response.clone());
    }
    return response;
  } catch {
    return offlineFallback();
  }
}

async function networkFirst(request, cacheName) {
  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(cacheName);
      cache.put(request, response.clone());
    }
    return response;
  } catch {
    const cached = await caches.match(request);
    return cached || offlineFallback();
  }
}

async function staleWhileRevalidate(request, cacheName) {
  const cache  = await caches.open(cacheName);
  const cached = await cache.match(request);
  const fetchPromise = fetch(request).then(response => {
    if (response.ok) cache.put(request, response.clone());
    return response;
  }).catch(() => null);
  return cached || await fetchPromise || offlineFallback();
}

function offlineFallback() {
  return new Response(
    `<!DOCTYPE html>
<html lang="zh-TW">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>微雨窗前 · 離線中</title>
  <style>
    body { margin:0; min-height:100vh; display:flex; flex-direction:column;
           align-items:center; justify-content:center;
           background:#0f1e46; color:#c8e0ff; font-family:sans-serif; text-align:center; }
    h1   { font-size:3rem; margin-bottom:.5rem; }
    p    { opacity:.7; font-size:1.1rem; }
    .dot { animation:blink 1.4s infinite both; }
    .dot:nth-child(2) { animation-delay:.2s; }
    .dot:nth-child(3) { animation-delay:.4s; }
    @keyframes blink { 0%,80%,100%{opacity:0} 40%{opacity:1} }
  </style>
</head>
<body>
  <h1>🌧️</h1>
  <p>目前處於離線狀態</p>
  <p>請確認網路連線後重新整理<span class="dot">.</span><span class="dot">.</span><span class="dot">.</span></p>
</body>
</html>`,
    { headers: { 'Content-Type': 'text/html; charset=utf-8' }, status: 200 }
  );
}

// ── Background Sync (weather data refresh) ───────────────────────────────────
self.addEventListener('sync', event => {
  if (event.tag === 'weather-refresh') {
    event.waitUntil(refreshWeatherCache());
  }
});

async function refreshWeatherCache() {
  // Notify all clients that new data is available
  const clients = await self.clients.matchAll({ type: 'window' });
  clients.forEach(client => client.postMessage({ type: 'WEATHER_UPDATED' }));
}

// ── Push Notifications ────────────────────────────────────────────────────────
self.addEventListener('push', event => {
  if (!event.data) return;
  const data = event.data.json();
  event.waitUntil(
    self.registration.showNotification(data.title || '微雨窗前', {
      body:    data.body    || '氣象資訊已更新',
      icon:    '/icons/icon-192x192.png',
      badge:   '/icons/icon-96x96.png',
      tag:     'weather-alert',
      renotify: true,
      data:    { url: data.url || '/' },
    })
  );
});

self.addEventListener('notificationclick', event => {
  event.notification.close();
  const target = event.notification.data?.url || '/';
  event.waitUntil(
    self.clients.matchAll({ type: 'window' }).then(clients => {
      const existing = clients.find(c => c.url === target && 'focus' in c);
      if (existing) return existing.focus();
      return self.clients.openWindow(target);
    })
  );
});
