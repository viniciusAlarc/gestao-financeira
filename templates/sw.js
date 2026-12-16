// Service Worker minimalista do PWA (2026-12-16).
// Faz cache APENAS de arquivos estáticos públicos em `/static/financas/`.
// Nunca guarda HTML, JSON nem qualquer dado financeiro em disco.
const CACHE_NOME = "financas-estaticos-2026-12-16b";

self.addEventListener("install", function () {
  self.skipWaiting();
});

self.addEventListener("activate", function (evento) {
  evento.waitUntil(
    caches
      .keys()
      .then(function (chaves) {
        return Promise.all(
          chaves
            .filter(function (chave) {
              return chave.indexOf("financas-estaticos-") === 0 && chave !== CACHE_NOME;
            })
            .map(function (chave) {
              return caches.delete(chave);
            })
        );
      })
      .then(function () {
        return self.clients.claim();
      })
  );
});

self.addEventListener("fetch", function (evento) {
  const req = evento.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  // Somente assets estáticos versionados do app (CSS, JS, ícones, manifest).
  if (url.pathname.indexOf("/static/financas/") !== 0) return;

  evento.respondWith(
    caches.open(CACHE_NOME).then(function (cache) {
      return cache.match(req).then(function (emCache) {
        if (emCache) return emCache;
        return fetch(req).then(function (resposta) {
          if (resposta && resposta.ok) {
            cache.put(req, resposta.clone());
          }
          return resposta;
        });
      });
    })
  );
});
