// Versioned static assets only. Requests for API results, query strings,
// participant data, audio and other origins must never enter this cache.
const prefix='sada-static-'
const current=prefix+'6.0.0'
const shell=[
  '/', '/index.html','/app.js','/style.css','/audio.js','/capture.js','/icons.js',
  '/mark.svg','/icon-192.png','/icon-512.png','/manifest.webmanifest',
  '/communication.js','/cloud.js','/dashboard.js','/sound.js','/visual.js','/avatar.js',
  '/vendor/three.module.min.js','/vendor/three.core.min.js'
]
self.addEventListener('install',event=>{
  event.waitUntil((async()=>{
    const cache=await caches.open(current)
    await cache.addAll(shell.map(path=>new Request(path,{cache:'reload'})))
  })())
})
self.addEventListener('activate',event=>{
  event.waitUntil((async()=>{
    const names=await caches.keys()
    await Promise.all(names.filter(k=>k!==current && k.startsWith(prefix)).map(k=>caches.delete(k)))
    await self.clients.claim()
  })())
})
self.addEventListener('fetch',event=>{
  const req=event.request
  const url=new URL(req.url)
  if(req.method!=='GET' || url.origin!==self.location.origin || url.search || !shell.includes(url.pathname)) return
  event.respondWith(fetch(req).catch(async error=>{
    const cached=await (await caches.open(current)).match(url.pathname)
    if(cached) return cached
    throw error
  }))
})
