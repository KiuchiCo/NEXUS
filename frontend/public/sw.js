// NEXUS service worker. Caches only the app shell (HTML, hashed JS/CSS, icons) so the app opens offline and shows
// a clear "no connection" state. It never caches /api: memories, chats and documents never sit in a device cache.
const CACHE = 'nexus-shell-v1'

self.addEventListener('install', () => self.skipWaiting())
self.addEventListener('activate', e => e.waitUntil(
  caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())))

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url)
  if (e.request.method !== 'GET' || url.origin !== location.origin || url.pathname.startsWith('/api')) return
  if (e.request.mode === 'navigate') {  // always try the network first so a new version shows immediately
    e.respondWith(fetch(e.request).then(r => {
      if (r.ok) { const copy = r.clone(); caches.open(CACHE).then(c => c.put('/', copy)) }
      return r
    }).catch(() => caches.match('/')))
    return
  }
  if (url.pathname.startsWith('/assets/') || /\.(png|svg|webmanifest)$/.test(url.pathname)) {  // hashed or static files
    e.respondWith(caches.match(e.request).then(hit => hit || fetch(e.request).then(r => {
      if (r.ok) { const copy = r.clone(); caches.open(CACHE).then(c => c.put(e.request, copy)) }
      return r
    })))
  }
})

self.addEventListener('push', e => {
  let d = {}
  try { d = e.data.json() } catch { d = { title: 'NEXUS', body: e.data && e.data.text() } }
  e.waitUntil(self.registration.showNotification(d.title || 'NEXUS', {
    body: d.body || '', icon: '/icon-192.png', badge: '/icon-192.png', data: { url: d.url || '/' }, tag: d.url || 'nexus',
  }))
})

self.addEventListener('notificationclick', e => {
  e.notification.close()
  const target = new URL(e.notification.data?.url || '/', location.origin).href
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(list => {
    const open = list.find(c => c.url.startsWith(location.origin))
    if (open) { open.focus(); return open.navigate(target) }
    return self.clients.openWindow(target)
  }))
})
