const CACHE_NAME = '__CACHE_VERSION__';
const CORE_URLS = __CORE_URLS__;
const ASSET_URLS = __ASSET_URLS__;

async function broadcast(message) {
  const clients = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
  for (const client of clients) {
    client.postMessage(message);
  }
}

async function precacheInBatches(cache, urls, batchSize = 8) {
  let done = 0;
  const total = CORE_URLS.length + ASSET_URLS.length;

  for (const url of CORE_URLS) {
    try {
      const resp = await fetch(url, { cache: 'no-cache' });
      if (resp && resp.ok) {
        await cache.put(url, resp);
      }
    } catch (_) {}
    done += 1;
    await broadcast({ type: 'PRECACHE_PROGRESS', done, total });
  }

  for (let i = 0; i < ASSET_URLS.length; i += batchSize) {
    const chunk = ASSET_URLS.slice(i, i + batchSize);
    await Promise.all(
      chunk.map(async (url) => {
        try {
          const existing = await cache.match(url, { ignoreSearch: true });
          if (!existing) {
            const resp = await fetch(url);
            if (resp && resp.ok) {
              await cache.put(url, resp);
            }
          }
        } catch (_) {}
        done += 1;
      })
    );
    await broadcast({ type: 'PRECACHE_PROGRESS', done, total });
  }
}

self.addEventListener('install', (event) => {
  event.waitUntil(
    (async () => {
      const cache = await caches.open(CACHE_NAME);
      await precacheInBatches(cache, [...CORE_URLS, ...ASSET_URLS]);
      await self.skipWaiting();
    })()
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      const keys = await caches.keys();
      await Promise.all(
        keys.filter((k) => k.startsWith('mcmurdo-map-') && k !== CACHE_NAME).map((k) => caches.delete(k))
      );
      await self.clients.claim();
      const cache = await caches.open(CACHE_NAME);
      const allUrls = [...CORE_URLS, ...ASSET_URLS];
      let cachedCount = 0;
      for (const u of allUrls) {
        if (await cache.match(u, { ignoreSearch: true })) cachedCount += 1;
      }
      await broadcast({ type: 'CACHE_STATUS', ready: cachedCount === allUrls.length, cached: cachedCount, total: allUrls.length });
    })()
  );
});

self.addEventListener('message', (event) => {
  const msg = event.data || {};
  if (msg.type === 'CHECK_CACHE_STATUS') {
    event.waitUntil(
      (async () => {
        const cache = await caches.open(CACHE_NAME);
        const allUrls = [...CORE_URLS, ...ASSET_URLS];
        let cachedCount = 0;
        for (const u of allUrls) {
          if (await cache.match(u, { ignoreSearch: true })) cachedCount += 1;
        }
        await broadcast({ type: 'CACHE_STATUS', ready: cachedCount === allUrls.length, cached: cachedCount, total: allUrls.length });
      })()
    );
  } else if (msg.type === 'REFRESH_PRECACHE') {
    event.waitUntil(
      (async () => {
        const cache = await caches.open(CACHE_NAME);
        await precacheInBatches(cache, [...CORE_URLS, ...ASSET_URLS]);
      })()
    );
  }
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  event.respondWith(
    (async () => {
      const cache = await caches.open(CACHE_NAME);
      const cached = await cache.match(req, { ignoreSearch: true });
      if (cached) return cached;

      if (req.mode === 'navigate') {
        const shell = await cache.match('./index.html');
        if (shell) return shell;
      }

      try {
        const netResp = await fetch(req);
        if (netResp && netResp.ok) {
          await cache.put(req, netResp.clone());
        }
        return netResp;
      } catch (err) {
        if (req.mode === 'navigate') {
          const fallback = await cache.match('./index.html');
          if (fallback) return fallback;
        }
        throw err;
      }
    })()
  );
});
