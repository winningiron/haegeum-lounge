/* 해금 초견 라운지 — Service Worker (독립 PWA · 2026-12-24)
   · HTML·JSON(악보 타임라인 data/tl/*.json 포함): 네트워크 우선 — 온라인이면 항상 최신,
     오프라인이면 캐시된 것으로 대체.
   · 정적 자산(CSS·JS): 캐시 우선 + 뒤에서 조용히 갱신.
   · 아이콘·피아노 샘플 같은 미디어: 캐시 우선(개수 상한으로 오래된 것부터 밀어내기).
   · 같은 출처 https://winningiron.github.io 의 /haegeum-lounge/ 아래 GET만 다룬다. */
const CACHE = 'haegeum-lounge-v1';
const CACHE_MAX = 700;

const SCOPE_PATH = new URL(self.registration.scope).pathname;   // '/haegeum-lounge/'

/* 앱 셸 — 첫 설치 때 받아 두는 최소 파일 (index.html 이 실제로 부르는 주소 그대로) */
const PRECACHE = [
  './',
  './index.html',
  './manifest.json',
  './assets/style.css?v=28',
  './assets/app.js?v=30',
  './assets/player.js?v=21',
  './data/pieces.js?v=31',
  './data/practice.js?v=4',
  './assets/icons/icon-192.png',
  './assets/icons/icon-512.png',
  './assets/icons/icon-192-maskable.png',
  './assets/icons/icon-512-maskable.png',
  './assets/icons/apple-touch-icon.png',
  './assets/icons/favicon-32x32.png',
  './assets/icons/favicon-16x16.png',
  './assets/piano/A3.mp3',
  './assets/piano/A4.mp3',
  './assets/piano/A5.mp3',
  './assets/piano/C4.mp3',
  './assets/piano/C5.mp3',
  './assets/piano/C6.mp3',
  './assets/piano/Ds4.mp3',
  './assets/piano/Ds5.mp3',
  './assets/piano/Fs4.mp3',
  './assets/piano/Fs5.mp3'
];

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    // 한 파일이 실패해도 나머지는 받아 둔다 (네트워크 glitch 로 설치 전체가 막히지 않게)
    await Promise.all(PRECACHE.map((u) => cache.add(new Request(u, { cache: 'reload' })).catch(() => {})));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)));
    await self.clients.claim();
  })());
});

self.addEventListener('message', (event) => {
  if (event.data === 'SKIP_WAITING') self.skipWaiting();
});

function cacheable(url) {
  if (url.origin !== self.location.origin) return false;
  if (!url.pathname.startsWith(SCOPE_PATH)) return false;
  return true;
}

function shellKey(u) {
  return new URL(u, self.registration.scope).href;
}
const KEEP = new Set(PRECACHE.map(shellKey));

async function trimCache() {
  const cache = await caches.open(CACHE);
  const keys = await cache.keys();
  if (keys.length <= CACHE_MAX) return;
  let overflow = keys.length - CACHE_MAX;
  for (const req of keys) {
    if (overflow <= 0) break;
    const u = new URL(req.url);
    if (KEEP.has(req.url) || KEEP.has(u.origin + u.pathname)) continue;
    await cache.delete(req);
    overflow--;
  }
}

async function networkFirst(req) {
  const cache = await caches.open(CACHE);
  try {
    const res = await fetch(req);
    if (res && res.ok && res.type === 'basic') cache.put(req, res.clone()).catch(() => {});
    return res;
  } catch (e) {
    const hit = await cache.match(req, { ignoreSearch: true });
    if (hit) return hit;
    return new Response('오프라인 상태입니다.', { status: 503, statusText: 'Offline', headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
  }
}

async function staleWhileRevalidate(req) {
  const cache = await caches.open(CACHE);
  const hit = await cache.match(req);
  const net = fetch(req).then((res) => {
    if (res && res.ok && res.type === 'basic') cache.put(req, res.clone()).catch(() => {});
    return res;
  }).catch(() => null);
  if (hit) return hit;
  const res = await net;
  if (res) return res;
  return new Response('', { status: 504, statusText: 'Offline' });
}

async function cacheFirst(req) {
  const cache = await caches.open(CACHE);
  const hit = await cache.match(req);
  if (hit) return hit;
  try {
    const res = await fetch(req);
    if (res && res.ok && res.type === 'basic') {
      cache.put(req, res.clone()).then(trimCache).catch(() => {});
    }
    return res;
  } catch (e) {
    return new Response('', { status: 504, statusText: 'Offline' });
  }
}

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  let url;
  try { url = new URL(req.url); } catch (e) { return; }
  if (!cacheable(url)) return;
  if (req.headers.has('range')) return;                    // 오디오 Range 요청은 브라우저에 맡긴다

  // 1) 화면 이동(HTML) — 네트워크 우선, 오프라인이면 캐시된 문서 → 앱 셸
  if (req.mode === 'navigate') {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE);
      try {
        const res = await fetch(req);
        if (res && res.ok) cache.put(req, res.clone()).catch(() => {});
        return res;
      } catch (e) {
        const hit = await cache.match(req, { ignoreSearch: true });
        if (hit) return hit;
        const shell = (await cache.match('./index.html')) || (await cache.match('./'));
        if (shell) return shell;
        return new Response('오프라인 상태입니다.', { status: 503, statusText: 'Offline', headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
      }
    })());
    return;
  }

  // 2) JSON (manifest.json · pieces.json · data/tl/*.json) — 네트워크 우선
  if (/\.json$/i.test(url.pathname)) {
    event.respondWith(networkFirst(req));
    return;
  }

  // 3) 정적 코드·스타일 (CSS·JS) — 캐시 우선 + 뒤에서 갱신
  if (/\.(?:css|js|mjs)$/i.test(url.pathname)) {
    event.respondWith(staleWhileRevalidate(req));
    return;
  }

  // 4) 아이콘·이미지·피아노 샘플·폰트 — 캐시 우선 (개수 상한으로 밀어내기)
  if (/\.(?:png|jpe?g|webp|gif|svg|ico|mp3|m4a|ogg|wav|woff2?|ttf|otf|pdf)$/i.test(url.pathname)) {
    event.respondWith(cacheFirst(req));
    return;
  }

  // 그 밖의 같은 출처 GET — 네트워크 우선
  event.respondWith(networkFirst(req));
});
