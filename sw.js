const VERSION = 'portfoy-v23';
const SHELL = ['./', './index.html', './stil.css', './hesap.js', './uygulama.js', './yazi/archivo-latin.woff2', './yazi/archivo-ext.woff2', './manifest.webmanifest', './icon-192.png', './icon-512.png', './apple-touch-icon.png'];
const CDN = ['www.gstatic.com'];
const NEVER = ['firebaseio.com', 'googleapis.com', 'frankfurter.app', 'frankfurter.dev', 'workers.dev']; // canlı veri: asla önbellekleme

self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  // aynı adreste başka uygulamalar da var (MAG); yalnızca kendi eski önbelleğini sil
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith('portfoy-') && k !== VERSION).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (NEVER.some(h => url.hostname.endsWith(h))) return;
  if (url.origin === location.origin) {
    // uygulama kabuğu: önce ağ, olmazsa önbellek (güncellemeler hemen gelsin)
    e.respondWith(fetch(req).then(r => { const cp = r.clone(); if (r.ok) caches.open(VERSION).then(c => c.put(url.origin + url.pathname, cp)); return r; })
      .catch(() => caches.match(url.origin + url.pathname).then(r => r || caches.match('./index.html'))));
  } else if (CDN.includes(url.hostname)) {
    // Firebase SDK: önbellekten ver, arkada yenile
    e.respondWith(caches.open(VERSION).then(c => c.match(req).then(hit => {
      const net = fetch(req).then(r => { if (r.ok) c.put(req, r.clone()); return r; }).catch(() => hit);
      return hit || net;
    })));
  }
});

self.addEventListener('push', e => {
  let d = {}; try { d = e.data.json(); } catch (x) {}
  e.waitUntil(self.registration.showNotification(d.baslik || 'Portföy', { body: d.metin || '', icon: './icon-192.png', tag: d.etiket || undefined, silent: !!d.sessiz, data: { yol: d.yol || '#ozet' } }));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const adres = new URL('./' + (e.notification.data && e.notification.data.yol || ''), self.registration.scope).href;
  e.waitUntil(clients.matchAll({ type: 'window', includeUncontrolled: true }).then(L => {
    const p = L.find(x => x.url.startsWith(self.registration.scope));
    return p ? p.navigate(adres).then(x => (x || p).focus()).catch(() => p.focus()) : clients.openWindow(adres);
  }));
});
