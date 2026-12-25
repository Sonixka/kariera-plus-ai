const CACHE_NAME = "kariera-plus-ai-v5";

const APP_FILES = [
  "./",
  "./index.html",
  "./home.html",
  "./cv.html",
  "./cv-builder.html",
  "./ai-analysis.html",
  "./interview.html",
  "./login.html",
  "./register.html",
  "./change-password.html",
  "./style.css",
  "./script.js",
  "./auth.js",
  "./pwa.js",
  "./manifest.json",
  "./icons/icon.svg",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
];

// Instalace a uložení základních souborů
self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(APP_FILES);
    }),
  );

  self.skipWaiting();
});

// Aktivace a odstranění starých verzí cache
self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames
          .filter((name) => name !== CACHE_NAME)
          .map((name) => caches.delete(name)),
      );
    }),
  );

  self.clients.claim();
});

// Načítání stránek a statických souborů
self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);

  // Zpracováváme pouze požadavky GET ze stejného webu
  if (request.method !== "GET" || url.origin !== self.location.origin) {
    return;
  }

  // Stránky se pokusíme načíst nejdříve z internetu
  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request)
        .then((response) => {
          return response;
        })
        .catch(async () => {
          return (
            (await caches.match(request)) ||
            (await caches.match("./index.html"))
          );
        }),
    );

    return;
  }

  // Statické soubory: nejdřív ze sítě, z cache jen když jsi offline
  event.respondWith(
    fetch(request, { cache: "no-cache" })
      .then((response) => {
        if (response.ok) {
          const copy = response.clone();
          event.waitUntil(
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy)),
          );
        }
        return response;
      })
      .catch(() => caches.match(request)),
  );
});
