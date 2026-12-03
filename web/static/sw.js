/* mathcoach 离线壳：只缓存前端静态资源，API 请求始终走网络。 */

const CACHE_NAME = "mathcoach-shell-v1";
const SHELL_FILES = [
  "/",
  "/static/styles.css",
  "/static/app.js",
  "/static/manifest.webmanifest",
  "/static/vendor/katex/katex.min.css",
  "/static/vendor/katex/katex.min.js",
  "/static/vendor/marked/marked.umd.js",
  "/static/vendor/dompurify/purify.min.js",
  "/static/icons/icon-192.png",
  "/static/icons/icon-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      // 单个资源失败不应导致整个安装失败
      Promise.all(
        SHELL_FILES.map((url) =>
          cache.add(url).catch(() => undefined),
        ),
      ),
    ).then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key)),
      ),
    ).then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // API 不缓存，避免拿到过期答案或设置。
  if (url.pathname.startsWith("/api/")) return;

  // 页面导航：网络优先，断网时回退缓存的首页。
  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request).catch(() =>
        caches.match("/").then((cached) => cached || Response.error()),
      ),
    );
    return;
  }

  // 静态资源：缓存优先，后台更新。
  if (url.pathname.startsWith("/static/")) {
    event.respondWith(
      caches.match(request).then((cached) => {
        const network = fetch(request)
          .then((response) => {
            if (response.ok) {
              const clone = response.clone();
              caches.open(CACHE_NAME).then((cache) => cache.put(request, clone));
            }
            return response;
          })
          .catch(() => cached);
        return cached || network;
      }),
    );
  }
});
