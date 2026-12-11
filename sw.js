// GoGo offline cache. Network first so updates always win; cache is only the fallback.
const C='gogo-v11';
const FILES=['./','index.html','guide.html','manifest.json','icon-180.png','icon-192.png','icon-512.png'];
self.addEventListener('install',e=>{ self.skipWaiting(); e.waitUntil(caches.open(C).then(c=>c.addAll(FILES)).catch(()=>{})); });
self.addEventListener('activate',e=>{ e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==C).map(k=>caches.delete(k)))).then(()=>self.clients.claim())); });
self.addEventListener('fetch',e=>{
  const r=e.request; if(r.method!=='GET'||new URL(r.url).origin!==location.origin) return;
  e.respondWith((async()=>{
    // only keep good answers, so a 404 or an error page never replaces the saved app
    const net=fetch(r).then(res=>{ if(res.ok){ const copy=res.clone(); caches.open(C).then(c=>c.put(r,copy)); } return res; });
    const saved=await caches.match(r,{ignoreSearch:r.mode==='navigate'});
    // offline with nothing saved: only a page visit gets the app; a missing picture or file just fails
    if(!saved) return net.catch(()=>r.mode==='navigate' ? caches.match('index.html').then(m=>m||Response.error()) : Response.error());
    // weak signal (parking lot, basement): if the network hangs, open the saved copy after 4 seconds
    return Promise.race([net.catch(()=>saved), new Promise(ok=>setTimeout(()=>ok(saved),4000))]);
  })());
});
