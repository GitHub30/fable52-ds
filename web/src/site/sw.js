// Service worker: makes the app start offline once it has been opened.
// __VERSION__ and __PRECACHE__ are filled in by web/build.mjs.

const CACHE = 'wakaba-drive-__VERSION__';
const PRECACHE = __PRECACHE__;
const SCOPE = new URL('./', self.location.href);

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE).then((cache) => cache.addAll(PRECACHE.map((path) => new Request(new URL(path, SCOPE), { cache: 'reload' })))),
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith('wakaba-drive-') && k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

async function put(request, response) {
  if (response && response.ok && response.type === 'basic') {
    const cache = await caches.open(CACHE);
    await cache.put(request, response.clone());
  }
  return response;
}

// Pages: fresh from the network when possible, the cached copy when offline.
async function page(request) {
  try {
    return await put(request, await fetch(request));
  } catch {
    const cache = await caches.open(CACHE);
    return (await cache.match(request, { ignoreSearch: true })) || (await cache.match(SCOPE.href)) || Response.error();
  }
}

// Files with a content hash in their name never change.
async function immutable(request) {
  const cache = await caches.open(CACHE);
  return (await cache.match(request)) || put(request, await fetch(request));
}

async function refresh(event) {
  const request = event.request;
  const cache = await caches.open(CACHE);
  const hit = await cache.match(request);
  const fresh = fetch(request)
    .then((res) => put(request, res))
    .catch(() => hit || Response.error());
  if (hit) event.waitUntil(fresh);
  return hit || fresh;
}

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin || !url.pathname.startsWith(SCOPE.pathname)) return;
  if (request.mode === 'navigate') event.respondWith(page(request));
  else if (url.pathname.startsWith(`${SCOPE.pathname}assets/`)) event.respondWith(immutable(request));
  else event.respondWith(refresh(event));
});
