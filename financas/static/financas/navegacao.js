// Navegação instantânea e fluidez (2026-12-16):
// - Troca apenas `<main id="conteudo-principal">`, mantendo topo e barra inferior intactos.
// - Cache em memória (SWR) das páginas visitadas na sessão (nunca grava em localStorage).
// - Prefetch por intenção (pointerdown/touchstart e hover no desktop) com deduplicação.
// - UI otimista (0ms) nos checks de Mês e Rotina + delegação do valor inline em variáveis.
// - Registro do Service Worker exclusivo para estáticos (`/sw.js`).
(function () {
  var raiz = document.documentElement;
  var cachePaginas = new Map();
  var emVoo = new Map();
  var LIMITE_CACHE = 12;
  var TEMPO_FRESCO_MS = 12000;
  var TEMPO_STALE_MS = 60000;
  var ocultaDesde = 0;
  var timerHover = null;
  var idNavegacao = 0;

  function fecharMenusAbertos() {
    document
      .querySelectorAll(
        "details.ajustes[open], details.mais[open], details.adicionar-menu[open]"
      )
      .forEach(function (menu) {
        menu.open = false;
      });
  }

  function chaveDaUrl(urlObj) {
    return urlObj.pathname + urlObj.search;
  }

  function limparCache() {
    cachePaginas.clear();
  }

  function guardarNoCache(chave, entrada) {
    if (cachePaginas.has(chave)) {
      cachePaginas.delete(chave);
    } else if (cachePaginas.size >= LIMITE_CACHE) {
      var maisAntiga = cachePaginas.keys().next().value;
      cachePaginas.delete(maisAntiga);
    }
    cachePaginas.set(chave, entrada);
  }

  function extrairEstadoDaNav(doc) {
    var nav = doc.querySelector(".navegacao");
    if (!nav) return { hrefAtivo: "", ajustesAtivo: false, maisAtivo: false };
    var linkAtivo = nav.querySelector('a[aria-current="page"], a.ativo');
    var ajustes = nav.querySelector("details.ajustes > summary.ativo");
    var mais = nav.querySelector("details.mais > summary.ativo");
    return {
      hrefAtivo: linkAtivo ? linkAtivo.getAttribute("href") || "" : "",
      ajustesAtivo: Boolean(ajustes),
      maisAtivo: Boolean(mais),
    };
  }

  function aplicarEstadoDaNav(estado) {
    var nav = document.querySelector(".navegacao");
    if (!nav || !estado) return;

    nav.querySelectorAll(".ativo").forEach(function (el) {
      el.classList.remove("ativo");
    });
    nav.querySelectorAll('[aria-current="page"]').forEach(function (el) {
      el.removeAttribute("aria-current");
    });

    if (estado.hrefAtivo) {
      var alvo = nav.querySelector(
        'a[href="' + CSS.escape(estado.hrefAtivo) + '"]'
      );
      if (alvo) {
        alvo.classList.add("ativo");
        alvo.setAttribute("aria-current", "page");
      }
    }
    if (estado.ajustesAtivo) {
      var resumoAjustes = nav.querySelector("details.ajustes > summary");
      if (resumoAjustes) {
        resumoAjustes.classList.add("ativo");
        resumoAjustes.setAttribute("aria-current", "page");
      }
    }
    if (estado.maisAtivo) {
      var resumoMais = nav.querySelector("details.mais > summary");
      if (resumoMais) {
        resumoMais.classList.add("ativo");
      }
    }
  }

  function marcarAbaAtiva(origem) {
    if (!origem || !origem.closest) return;
    var nav = origem.closest(".navegacao");
    if (!nav) return;

    nav.querySelectorAll(".ativo").forEach(function (el) {
      el.classList.remove("ativo");
    });

    var menuSuspenso = origem.closest("details.mais, details.ajustes");
    if (menuSuspenso) {
      var resumo = menuSuspenso.querySelector("summary");
      if (resumo) resumo.classList.add("ativo");
    } else if (origem.matches("a")) {
      origem.classList.add("ativo");
    }
  }

  function extrairEntradaDeDocumento(doc, manterMensagens) {
    var main = doc.getElementById("conteudo-principal");
    if (!main) return null;
    var mainHtml;
    if (!manterMensagens && main.querySelector("ul.mensagens")) {
      var clone = main.cloneNode(true);
      clone.querySelectorAll("ul.mensagens").forEach(function (el) {
        el.remove();
      });
      mainHtml = clone.innerHTML;
    } else {
      mainHtml = main.innerHTML;
    }
    return {
      mainHtml: mainHtml,
      mainClass: main.className,
      title: doc.title || document.title,
      nav: extrairEstadoDaNav(doc),
      ts: Date.now(),
    };
  }

  function iniciarCarregamento() {
    raiz.classList.add("carregando");
  }

  function encerrarCarregamento() {
    raiz.classList.remove("carregando");
  }

  function aplicarEntrada(entrada, opcoes) {
    var main = document.getElementById("conteudo-principal");
    if (!main || !entrada) return false;

    main.className = entrada.mainClass;
    main.innerHTML = entrada.mainHtml;
    document.title = entrada.title;
    aplicarEstadoDaNav(entrada.nav);

    if (window.htmx && typeof window.htmx.process === "function") {
      // Processa só elementos realmente HTMX e formulários; evita varrer centenas
      // de links <a> de listagens (que já são interceptados pelo navegacao.js).
      main
        .querySelectorAll(
          "form, [hx-get], [hx-post], [hx-put], [hx-delete], [hx-patch], [hx-boost]"
        )
        .forEach(function (el) {
          window.htmx.process(el);
        });
    }

    if (opcoes && opcoes.animar) {
      main.classList.remove("pagina-entrando");
      void main.offsetWidth;
      main.classList.add("pagina-entrando");
    }

    if (opcoes && opcoes.rolar) {
      var hash = opcoes.hash;
      if (hash) {
        var alvoHash = document.getElementById(hash.slice(1));
        if (alvoHash) {
          alvoHash.scrollIntoView({ behavior: "auto" });
        } else {
          window.scrollTo(0, 0);
        }
      } else {
        window.scrollTo(0, 0);
      }
    }
    return true;
  }

  function usuarioEditandoNoMain() {
    var ativo = document.activeElement;
    if (!ativo || !ativo.closest) return false;
    if (!ativo.closest("#conteudo-principal")) return false;
    if (ativo.matches("input, textarea, select")) return true;
    return Boolean(
      document.querySelector("#conteudo-principal details.form-novo[open]")
    );
  }

  function buscarPagina(urlObj, manterMensagens) {
    var chave = chaveDaUrl(urlObj);
    if (emVoo.has(chave)) {
      return emVoo.get(chave);
    }

    var promessa = fetch(urlObj.href, {
      method: "GET",
      credentials: "same-origin",
      headers: {
        "X-Requested-With": "XMLHttpRequest",
      },
    })
      .then(function (resposta) {
        if (!resposta.ok) {
          return { fallback: true, url: urlObj.href };
        }
        var urlFinal = new URL(resposta.url, window.location.origin);
        if (
          urlFinal.origin !== window.location.origin ||
          urlFinal.pathname.indexOf("/login") === 0
        ) {
          return { fallback: true, url: urlFinal.href };
        }
        return resposta.text().then(function (html) {
          var parser = new DOMParser();
          var doc = parser.parseFromString(html, "text/html");
          var entradaLimpa = extrairEntradaDeDocumento(doc, false);
          if (!entradaLimpa) {
            return { fallback: true, url: urlFinal.href };
          }
          var chaveFinal = chaveDaUrl(urlFinal);
          guardarNoCache(chaveFinal, entradaLimpa);
          if (chaveFinal !== chave) {
            guardarNoCache(chave, entradaLimpa);
          }
          var temMensagens =
            manterMensagens &&
            Boolean(doc.querySelector("#conteudo-principal ul.mensagens"));
          var entradaParaUso = temMensagens
            ? extrairEntradaDeDocumento(doc, true)
            : entradaLimpa;
          return {
            fallback: false,
            entrada: entradaParaUso,
            urlFinal: urlFinal,
            chaveFinal: chaveFinal,
          };
        });
      })
      .catch(function () {
        return { fallback: true, url: urlObj.href };
      })
      .finally(function () {
        emVoo.delete(chave);
      });

    emVoo.set(chave, promessa);
    return promessa;
  }

  function linkElegivel(link) {
    if (!link || link.tagName !== "A") return null;
    if (link.hasAttribute("download")) return null;
    var target = link.getAttribute("target");
    if (target && target !== "_self") return null;
    if (link.closest('[hx-boost="false"]')) return null;
    if (
      link.hasAttribute("hx-get") ||
      link.hasAttribute("hx-post") ||
      link.hasAttribute("hx-delete") ||
      link.hasAttribute("hx-put")
    ) {
      return null;
    }
    var href = link.getAttribute("href");
    if (!href || href.charAt(0) === "#" || href.indexOf("javascript:") === 0) {
      return null;
    }
    var urlObj;
    try {
      urlObj = new URL(link.href, window.location.origin);
    } catch (_) {
      return null;
    }
    if (urlObj.origin !== window.location.origin) return null;
    if (
      urlObj.pathname.indexOf("/admin") === 0 ||
      urlObj.pathname.indexOf("/login") === 0 ||
      urlObj.pathname.indexOf("/logout") === 0
    ) {
      return null;
    }
    return urlObj;
  }

  function podePreCarregar() {
    var conn = navigator.connection;
    if (conn && conn.saveData) return false;
    return true;
  }

  function preCarregar(link) {
    if (!podePreCarregar()) return;
    var urlObj = linkElegivel(link);
    if (!urlObj) return;
    var chave = chaveDaUrl(urlObj);
    var atual = window.location.pathname + window.location.search;
    if (chave === atual) return;
    var emCache = cachePaginas.get(chave);
    if (emCache && Date.now() - emCache.ts < TEMPO_FRESCO_MS) return;
    buscarPagina(urlObj, false);
  }

  function navegarPara(urlObj, opcoes) {
    var chave = chaveDaUrl(urlObj);
    var atual = window.location.pathname + window.location.search;
    var seq = ++idNavegacao;

    // Mesmo documento, apenas ancora diferente
    if (chave === atual && urlObj.hash) {
      if (!opcoes.popstate) {
        history.pushState({ financasNav: true }, "", urlObj.href);
      }
      var alvo = document.getElementById(urlObj.hash.slice(1));
      if (alvo) alvo.scrollIntoView({ behavior: "auto" });
      return;
    }

    var emCache = cachePaginas.get(chave);
    var idade = emCache ? Date.now() - emCache.ts : Infinity;

    if (emCache && idade < TEMPO_STALE_MS) {
      if (!opcoes.popstate) {
        history.pushState({ financasNav: true }, "", urlObj.href);
      }
      aplicarEntrada(emCache, {
        animar: !opcoes.popstate,
        rolar: !opcoes.popstate,
        hash: urlObj.hash,
      });
      encerrarCarregamento();

      // Stale-While-Revalidate: se passou do tempo fresco, atualiza silenciosamente.
      if (idade >= TEMPO_FRESCO_MS) {
        buscarPagina(urlObj, false).then(function (res) {
          if (seq !== idNavegacao || !res || res.fallback) return;
          if (chaveDaUrl(window.location) !== res.chaveFinal) return;
          if (usuarioEditandoNoMain()) return;
          if (res.entrada.mainHtml !== emCache.mainHtml) {
            aplicarEntrada(res.entrada, { animar: false, rolar: false });
          }
        });
      }
      return;
    }

    iniciarCarregamento();
    buscarPagina(urlObj, true).then(function (res) {
      if (seq !== idNavegacao) return;
      encerrarCarregamento();
      if (!res || res.fallback) {
        window.location.href = (res && res.url) || urlObj.href;
        return;
      }
      if (!opcoes.popstate) {
        history.pushState({ financasNav: true }, "", res.urlFinal.href);
      }
      aplicarEntrada(res.entrada, {
        animar: !opcoes.popstate,
        rolar: !opcoes.popstate,
        hash: res.urlFinal.hash,
      });
    });
  }

  // Semeia o cache com a página atual (sem mensagens flash).
  (function semearAtual() {
    if (!history.state) {
      history.replaceState({ financasNav: true }, "", window.location.href);
    }
    var entrada = extrairEntradaDeDocumento(document, false);
    if (entrada) {
      guardarNoCache(chaveDaUrl(window.location), entrada);
    }
  })();

  // Intercepta cliques em links internos GET antes do hx-boost para usar cache SWR / prefetch.
  document.addEventListener(
    "click",
    function (evento) {
      if (evento.defaultPrevented) return;
      if (evento.button !== 0) return;
      if (evento.metaKey || evento.ctrlKey || evento.shiftKey || evento.altKey) {
        return;
      }
      var link = evento.target && evento.target.closest && evento.target.closest("a");
      var urlObj = linkElegivel(link);
      if (!urlObj) return;

      evento.preventDefault();
      evento.stopImmediatePropagation();
      fecharMenusAbertos();
      marcarAbaAtiva(link);
      navegarPara(urlObj, { popstate: false });
    },
    true
  );

  // Prefetch no toque/clique (ganha 100-150ms no celular) e no hover do desktop.
  document.addEventListener(
    "pointerdown",
    function (evento) {
      if (evento.button && evento.button !== 0) return;
      var link = evento.target && evento.target.closest && evento.target.closest("a");
      if (link) preCarregar(link);
    },
    { passive: true }
  );

  document.addEventListener(
    "pointerover",
    function (evento) {
      if (evento.pointerType !== "mouse") return;
      var link = evento.target && evento.target.closest && evento.target.closest("a");
      if (!link) return;
      clearTimeout(timerHover);
      timerHover = setTimeout(function () {
        preCarregar(link);
      }, 60);
    },
    { passive: true }
  );

  document.addEventListener(
    "focusin",
    function (evento) {
      var link = evento.target && evento.target.closest && evento.target.closest("a");
      if (link) preCarregar(link);
    },
    { passive: true }
  );

  // Botão voltar/avançar do navegador com troca só do <main>.
  // Se o estado foi empurrado pelo próprio HTMX (ex.: hx-push-url em Rotina/Mês),
  // deixa o HTMX restaurar sem competir.
  window.addEventListener("popstate", function (evento) {
    if (evento.state && evento.state.htmx) return;
    fecharMenusAbertos();
    navegarPara(new URL(window.location.href), { popstate: true });
  });

  // Qualquer mutação POST limpa o cache em memória para manter os números sempre frescos.
  document.addEventListener(
    "submit",
    function (evento) {
      var form = evento.target;
      if (form && (form.method || "").toLowerCase() === "post") {
        limparCache();
      }
    },
    true
  );

  // Delegação global para gasto variável (abrir/fechar caixa inline de valor pago)
  // e UI otimista (0ms) nos checks de Mês e Rotina.
  document.addEventListener("change", function (evento) {
    var alvo = evento.target;
    if (!alvo || alvo.tagName !== "INPUT" || alvo.type !== "checkbox") return;

    // 1. Gasto variável em aberto: abre/fecha o campo inline de valor pago.
    if (alvo.dataset && alvo.dataset.abrirValor) {
      var box = document.getElementById(alvo.dataset.abrirValor);
      if (!box) return;
      if (alvo.checked) {
        box.hidden = false;
        var campo = box.querySelector('input[name="valor_pago"]');
        if (campo) {
          campo.focus();
          campo.select();
        }
      } else {
        box.hidden = true;
      }
      return;
    }

    // 2. Check otimista em Mês (gasto fixo, entrada ou desmarcar pago).
    var formMes = alvo.closest("#painel-mes form.previsto-check");
    if (formMes) {
      var itemMes = formMes.closest("li.previsto");
      if (itemMes) {
        itemMes.classList.toggle("pago", alvo.checked);
        itemMes.classList.add("salvando");
      }
      return;
    }

    // 3. Check otimista em Rotina (concluir / reabrir tarefa).
    var formRotina = alvo.closest("#painel-rotina form.check-tarefa");
    if (formRotina) {
      var itemRotina = formRotina.closest("li.tarefa");
      if (itemRotina) {
        itemRotina.classList.toggle("tarefa-concluida", alvo.checked);
        if (alvo.checked) {
          itemRotina.classList.remove("tarefa-atrasada");
        }
        itemRotina.classList.add("salvando");
      }
    }
  });

  document.addEventListener("click", function (evento) {
    var btn =
      evento.target &&
      evento.target.closest &&
      evento.target.closest("button[data-fechar-valor]");
    if (!btn) return;
    var box = document.getElementById(btn.dataset.fecharValor);
    var check = document.getElementById(btn.dataset.check);
    if (box) box.hidden = true;
    if (check) {
      check.checked = false;
      check.focus();
    }
  });

  // Ao voltar para o app após mais de 30s em segundo plano, limpa cache para ver dados da outra pessoa.
  document.addEventListener("visibilitychange", function () {
    if (document.hidden) {
      ocultaDesde = Date.now();
    } else if (ocultaDesde && Date.now() - ocultaDesde > 30000) {
      limparCache();
      ocultaDesde = 0;
    }
  });

  // Integração com HTMX (painéis parciais de Mês/Rotina e formulários POST via hx-boost).
  document.addEventListener("htmx:beforeRequest", function (evento) {
    var detalhe = evento.detail || {};
    var origem = detalhe.elt;
    var verbo =
      detalhe.requestConfig && detalhe.requestConfig.verb
        ? String(detalhe.requestConfig.verb).toUpperCase()
        : "GET";
    if (verbo !== "GET") {
      limparCache();
    }
    iniciarCarregamento();
    marcarAbaAtiva(origem);
    fecharMenusAbertos();
  });

  document.addEventListener("htmx:afterSettle", function () {
    encerrarCarregamento();
    // Atualiza o cache da página atual após swap parcial (ex.: check em Mês ou Rotina).
    var entrada = extrairEntradaDeDocumento(document, false);
    if (entrada) {
      guardarNoCache(chaveDaUrl(window.location), entrada);
    }
  });
  document.addEventListener("htmx:responseError", encerrarCarregamento);
  document.addEventListener("htmx:sendError", encerrarCarregamento);
  document.addEventListener("htmx:abort", encerrarCarregamento);
  document.addEventListener("htmx:historyRestore", encerrarCarregamento);

  // Service Worker minimalista (cache-first exclusivo para estáticos em /static/financas/).
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/sw.js").catch(function () {});
    });
  }
})();
