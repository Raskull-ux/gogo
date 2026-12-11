// GoGo offline cache. Network first so updates always win; cache is only the fallback.
const C='gogo-v8';
const FILES=['./','index.html','guide.html','manifest.json','icon-180.png','icon-192.png','icon-512.png'];
self.addEventListener('install',e=>{ self.skipWaiting(); e.waitUntil(caches.open(C).then(c=>c.addAll(FILES)).catch(()=>{})); });
self.addEventListener('activate',e=>{ e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==C).map(k=>caches.delete(k)))).then(()=>self.clients.claim())); });
self.addEventListener('fetch',e=>{
  const r=e.request; if(r.method!=='GET'||new URL(r.url).origin!==location.origin) return;
  e.respondWith(fetch(r).then(res=>{ const copy=res.clone(); caches.open(C).then(c=>c.put(r,copy)); return res; }).catch(()=>caches.match(r).then(m=>m||caches.match('index.html'))));
});
