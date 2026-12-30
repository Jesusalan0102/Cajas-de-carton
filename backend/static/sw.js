// Guarda solo archivos estáticos; nunca datos ni respuestas de la API.
self.addEventListener('fetch', ev => {
  const u = new URL(ev.request.url);
  if (ev.request.method !== 'GET' || !(u.pathname.startsWith('/static/') || u.pathname === '/app/planta')) return;
  ev.respondWith(fetch(ev.request).then(r => { const c = r.clone(); if (r.ok) caches.open('v1').then(x => x.put(ev.request, c)); return r; })
    .catch(() => caches.match(ev.request)));
});
