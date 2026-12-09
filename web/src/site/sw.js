// Service worker: makes the app start offline once it has been opened.
// __VERSION__ and __PRECACHE__ are filled in by web/build.mjs.
//
// Two rules keep it from ever making things worse than having no worker at all:
//  - A response from the network is passed on as it is. Storing a copy happens on the side, so a
//    full or broken cache cannot turn a successful request into a failed one.
//  - A page from the network is not stored. It may belong to a newer deployment whose files this
//    worker does not have, so offline the page saved at install time is used: every file it
//    needs was saved with it.

const PREFIX = 'wakaba-drive-';
const CACHE = `${PREFIX}__VERSION__`;
const PRECACHE = __PRECACHE__;
// Vehicle models are large and rarely change: they are stored as they are used, in a cache that
// outlives a deployment. __MODELS__ lists the files the current build knows.
const MODELS = `${PREFIX}models`;
const MODEL_FILES = new Set(__MODELS__);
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
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith(PREFIX) && k !== CACHE && k !== MODELS).map((k) => caches.delete(k))))
      .then(() => caches.open(MODELS))
      .then((cache) => cache.keys().then((reqs) => Promise.all(reqs.filter((r) => !MODEL_FILES.has(r.url.split('/').pop())).map((r) => cache.delete(r)))))
      .catch(() => {})
      .then(() => self.clients.claim()),
  );
});

/** Store a copy on the side and hand the response back untouched. */
function keep(event, request, response) {
  // Addresses with a query are never stored, so the cache cannot be grown from outside.
  if (response.ok && response.type === 'basic' && !new URL(request.url).search) {
    const copy = response.clone();
    event.waitUntil(
      caches
        .open(CACHE)
        .then((cache) => cache.put(request, copy))
        .catch(() => {}),
    );
  }
  return response;
}

/** The copy saved by this version; with `anyVersion`, also one a newer worker has fetched. */
async function stored(request, anyVersion = false) {
  try {
    const own = await (await caches.open(CACHE)).match(request);
    if (own || !anyVersion) return own;
    for (const key of await caches.keys()) {
      if (key.startsWith(PREFIX) && key !== CACHE) {
        const hit = await (await caches.open(key)).match(request);
        if (hit) return hit;
      }
    }
  } catch {
    // Cache storage is unavailable: behave as if nothing was stored.
  }
  return undefined;
}

/** The page saved at install time for an address, if any. */
async function savedPage(request) {
  const url = new URL(request.url);
  url.search = '';
  url.hash = '';
  url.pathname = url.pathname.replace(/index\.html$/, '');
  const hit = await stored(url.href);
  if (hit || url.pathname.endsWith('/')) return hit;
  // "/en" is "/en/": send the browser there, or the page's relative addresses would break.
  return (await stored(`${url.href}/`)) ? Response.redirect(`${url.href}/`, 302) : undefined;
}

// Pages: always from the network when it answers; offline, the page saved at install time.
// A network that takes for ever is treated like none, as long as there is a saved page.
async function page(request) {
  const net = fetch(request);
  net.catch(() => {});
  try {
    const first = await Promise.race([net, new Promise((resolve) => setTimeout(resolve, 5000, null))]);
    return first || (await savedPage(request)) || (await net);
  } catch {
    return (await savedPage(request)) || (await stored(new URL('404.html', SCOPE).href)) || Response.error();
  }
}

// Files with a content hash in their name never change, so any stored copy will do, including
// one that a newer worker has downloaded while this one is still in charge.
async function immutable(event) {
  return (await stored(event.request, true)) || keep(event, event.request, await fetch(event.request));
}

// Everything else (images, icons, manifests): the stored copy at once, refreshed for next time.
async function refresh(event) {
  const hit = await stored(event.request);
  const fresh = fetch(event.request).then((response) => keep(event, event.request, response));
  if (hit) {
    event.waitUntil(fresh.catch(() => {}));
    return hit;
  }
  try {
    return await fresh;
  } catch (e) {
    // Offline, and this picture was never fetched at this size: another size will do.
    const m = /^(.*-)(?:640|960|1280)(\.webp)$/.exec(event.request.url);
    for (const size of m ? [640, 960, 1280] : []) {
      const other = await stored(`${m[1]}${size}${m[2]}`);
      if (other) return other;
    }
    throw e;
  }
}

// Model files carry a content hash too. A failed store never fails the request.
async function model(event) {
  const request = event.request;
  try {
    const hit = await (await caches.open(MODELS)).match(request);
    if (hit) return hit;
  } catch {
    // no cache storage: straight to the network
  }
  const response = await fetch(request);
  if (response.ok && response.type === 'basic' && !new URL(request.url).search) {
    const copy = response.clone();
    event.waitUntil(
      caches
        .open(MODELS)
        .then((cache) => cache.put(request, copy))
        .catch(() => {}),
    );
  }
  return response;
}

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin || !url.pathname.startsWith(SCOPE.pathname)) return;
  if (request.mode === 'navigate') event.respondWith(page(request));
  else if (url.pathname.startsWith(`${SCOPE.pathname}assets/`)) event.respondWith(immutable(event));
  else if (url.pathname.startsWith(`${SCOPE.pathname}m/`)) event.respondWith(model(event));
  else event.respondWith(refresh(event));
});
