// Bộ nhớ đệm để ứng dụng chạy offline khi được cài từ địa chỉ HTTPS.
const CACHE = "ss-mobile-v1.3.1-2";
const FILES = ["./", "index.html", "app.css", "app.js", "omr.js", "layout.js", "icons.js", "manifest.webmanifest",
               "icons/icon-192.png", "icons/icon-512.png", "icons/maskable-512.png"];
self.addEventListener("install", e => e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES)).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.pathname.includes("/api/")) return;
  e.respondWith(caches.match(e.request).then(r => r || fetch(e.request)));
});
