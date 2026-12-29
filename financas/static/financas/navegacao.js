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

  // Folha de ações da tela Mês: segurar no item (celular), botão "⋯" ou clique direito (PC).
  (function iniciarAcoesDoMes() {
    var ROTULOS_TIPO = {
      fixo: "Gasto fixo",
      variavel: "Gasto variável",
      entrada: "Entrada fixa",
      parcela: "Gasto parcelado ou pontual",
    };
    var TEMPO_FEEDBACK_MS = 110;
    var TEMPO_SEGURAR_MS = 450;
    var TOLERANCIA_MOVIMENTO_PX = 10;

    var toqueAtivo = null;
    var timerFeedback = null;
    var timerSegurar = null;
    var bloqueioCliqueAte = 0;
    var itemBloqueado = null;
    var itemAtual = null;

    function cancelarToque() {
      clearTimeout(timerFeedback);
      clearTimeout(timerSegurar);
      timerFeedback = null;
      timerSegurar = null;
      if (toqueAtivo && toqueAtivo.item) {
        toqueAtivo.item.classList.remove("segurando");
      }
      toqueAtivo = null;
    }

    function obterDialog() {
      return document.getElementById("mes-acoes-dialog");
    }

    function mostrarEstagio(dialog, nome) {
      var menu = dialog.querySelector('[data-estagio="menu"]');
      var confirmar = dialog.querySelector('[data-estagio="confirmar"]');
      if (menu) menu.hidden = nome !== "menu";
      if (confirmar) confirmar.hidden = nome !== "confirmar";
    }

    function abrirFolha(item) {
      var dialog = obterDialog();
      if (!dialog || !item) return;

      itemAtual = {
        titulo: item.dataset.itemTitulo || "",
        tipo: item.dataset.itemTipo || "fixo",
        editarUrl: item.dataset.itemEditarUrl || "",
        desativarUrl: item.dataset.itemDesativarUrl || "",
        excluirUrl: item.dataset.itemExcluirUrl || "",
        mesesPagos: parseInt(item.dataset.itemMesesPagos || "0", 10) || 0,
        mes: item.dataset.itemMes || "",
      };

      var elTipo = dialog.querySelector("[data-folha-tipo]");
      var elTitulo = dialog.querySelector("[data-folha-titulo]");
      var elEditar = dialog.querySelector("[data-folha-editar]");
      var elDesativar = dialog.querySelector("[data-folha-desativar]");
      var elExcluir = dialog.querySelector("[data-folha-excluir]");
      var elBloqueio = dialog.querySelector("[data-folha-bloqueio]");

      if (elTipo) {
        elTipo.textContent = ROTULOS_TIPO[itemAtual.tipo] || "Gasto previsto";
      }
      if (elTitulo) elTitulo.textContent = itemAtual.titulo;
      if (elEditar) {
        elEditar.href = itemAtual.editarUrl || "#";
        elEditar.hidden = !itemAtual.editarUrl;
      }
      if (elDesativar) {
        elDesativar.hidden = !itemAtual.desativarUrl;
      }
      if (elExcluir) {
        elExcluir.hidden = !itemAtual.excluirUrl;
        elExcluir.textContent =
          itemAtual.tipo === "parcela" ? "Excluir" : "Excluir de vez";
      }
      if (elBloqueio) {
        elBloqueio.hidden = Boolean(itemAtual.excluirUrl);
      }

      mostrarEstagio(dialog, "menu");
      if (!dialog.open) {
        if (typeof dialog.showModal === "function") {
          dialog.showModal();
        } else {
          dialog.setAttribute("open", "");
        }
      }
    }

    function abrirConfirmacao(modo) {
      var dialog = obterDialog();
      if (!dialog || !itemAtual) return;

      var elMensagem = dialog.querySelector("[data-folha-mensagem]");
      var formAlt = dialog.querySelector("[data-folha-form-alternativo]");
      var btnAlt = dialog.querySelector("[data-folha-botao-alternativo]");
      var formPrin = dialog.querySelector("[data-folha-form-principal]");
      var btnPrin = dialog.querySelector("[data-folha-botao-principal]");

      dialog.querySelectorAll("[data-folha-mes]").forEach(function (campo) {
        campo.value = itemAtual.mes;
      });

      if (modo === "desativar") {
        if (elMensagem) {
          elMensagem.textContent =
            'Desativar "' +
            itemAtual.titulo +
            '"? Para de gerar nos próximos meses e remove o item aberto deste mês, mantendo o histórico.';
        }
        if (formAlt) formAlt.hidden = true;
        if (formPrin) formPrin.action = itemAtual.desativarUrl;
        if (btnPrin) {
          btnPrin.textContent = "Desativar";
          btnPrin.className = "botao-primario";
        }
      } else {
        if (itemAtual.tipo === "parcela") {
          if (elMensagem) {
            elMensagem.textContent =
              'Excluir "' +
              itemAtual.titulo +
              '"? Somente este item será apagado deste mês.';
          }
          if (formAlt) formAlt.hidden = true;
          if (btnPrin) btnPrin.textContent = "Excluir";
        } else if (itemAtual.mesesPagos > 0) {
          var qtd =
            itemAtual.mesesPagos === 1
              ? "1 mês"
              : itemAtual.mesesPagos + " meses";
          var verbo = itemAtual.tipo === "entrada" ? "marcada" : "pago";
          if (elMensagem) {
            elMensagem.textContent =
              "Este cadastro já foi " +
              verbo +
              " em " +
              qtd +
              ". Excluir de vez apaga o cadastro e todo o histórico. Para manter o histórico, escolha Só desativar.";
          }
          if (formAlt && itemAtual.desativarUrl) {
            formAlt.action = itemAtual.desativarUrl;
            formAlt.hidden = false;
            if (btnAlt) btnAlt.textContent = "Só desativar";
          } else if (formAlt) {
            formAlt.hidden = true;
          }
          if (btnPrin) btnPrin.textContent = "Excluir de vez";
        } else {
          if (elMensagem) {
            elMensagem.textContent =
              'Excluir "' +
              itemAtual.titulo +
              '" de vez? O cadastro e este item do mês serão apagados.';
          }
          if (formAlt) formAlt.hidden = true;
          if (btnPrin) btnPrin.textContent = "Excluir de vez";
        }
        if (formPrin) formPrin.action = itemAtual.excluirUrl;
        if (btnPrin) {
          btnPrin.className = "folha-acao folha-acao-perigo-solido";
        }
      }

      mostrarEstagio(dialog, "confirmar");
    }

    function fecharFolha() {
      bloqueioCliqueAte = 0;
      itemBloqueado = null;
      var dialog = obterDialog();
      if (!dialog) return;
      if (dialog.open) {
        if (typeof dialog.close === "function") {
          dialog.close();
        } else {
          dialog.removeAttribute("open");
        }
      }
    }

    // Long-press nos itens da lista do Mês.
    document.addEventListener(
      "pointerdown",
      function (evento) {
        if (evento.button && evento.button !== 0) return;
        var alvo = evento.target;
        if (!alvo || !alvo.closest) return;
        if (alvo.closest("button, a, input, .variavel-valor-form")) return;
        var item = alvo.closest("li[data-acoes-item]");
        if (!item) return;

        cancelarToque();
        toqueAtivo = {
          item: item,
          x: evento.clientX,
          y: evento.clientY,
        };
        timerFeedback = setTimeout(function () {
          if (toqueAtivo && toqueAtivo.item === item) {
            item.classList.add("segurando");
          }
        }, TEMPO_FEEDBACK_MS);
        timerSegurar = setTimeout(function () {
          if (!toqueAtivo || toqueAtivo.item !== item) return;
          cancelarToque();
          bloqueioCliqueAte = Date.now() + 450;
          itemBloqueado = item;
          if (navigator.vibrate) {
            try {
              navigator.vibrate(12);
            } catch (_) {}
          }
          abrirFolha(item);
        }, TEMPO_SEGURAR_MS);
      },
      { passive: true }
    );

    document.addEventListener(
      "pointermove",
      function (evento) {
        if (!toqueAtivo) return;
        var dx = evento.clientX - toqueAtivo.x;
        var dy = evento.clientY - toqueAtivo.y;
        if (Math.hypot(dx, dy) > TOLERANCIA_MOVIMENTO_PX) {
          cancelarToque();
        }
      },
      { passive: true }
    );

    document.addEventListener("pointerup", cancelarToque, { passive: true });
    document.addEventListener("pointercancel", cancelarToque, {
      passive: true,
    });
    window.addEventListener("scroll", cancelarToque, { passive: true });

    // Bloqueia o click que o navegador dispara ao soltar o dedo após segurar,
    // evitando marcar o checkbox "Pago" por acidente.
    document.addEventListener(
      "click",
      function (evento) {
        if (Date.now() < bloqueioCliqueAte && itemBloqueado) {
          var alvo = evento.target;
          if (
            alvo &&
            alvo.closest &&
            !alvo.closest("button[data-abrir-acoes-item]") &&
            alvo.closest("li[data-acoes-item]") === itemBloqueado
          ) {
            evento.preventDefault();
            evento.stopImmediatePropagation();
            bloqueioCliqueAte = 0;
            itemBloqueado = null;
          }
        }
      },
      true
    );

    // Clique direito no PC e long-press nativo no celular abrem a nossa folha.
    document.addEventListener("contextmenu", function (evento) {
      var alvo = evento.target;
      if (!alvo || !alvo.closest) return;
      if (alvo.closest("input, textarea")) return;
      var item = alvo.closest("li[data-acoes-item]");
      if (!item) return;
      evento.preventDefault();
      cancelarToque();
      abrirFolha(item);
    });

    // Botões da folha e botão discreto "⋯".
    document.addEventListener("click", function (evento) {
      var alvo = evento.target;
      if (!alvo || !alvo.closest) return;

      var btnAbrir = alvo.closest("button[data-abrir-acoes-item]");
      if (btnAbrir) {
        var item = btnAbrir.closest("li[data-acoes-item]");
        if (item) abrirFolha(item);
        return;
      }

      var dialog = obterDialog();
      if (!dialog || !dialog.open) return;

      if (alvo === dialog) {
        fecharFolha();
        return;
      }
      if (alvo.closest("[data-folha-fechar]")) {
        fecharFolha();
        return;
      }
      if (alvo.closest("[data-folha-voltar]")) {
        mostrarEstagio(dialog, "menu");
        return;
      }
      if (alvo.closest("[data-folha-desativar]")) {
        abrirConfirmacao("desativar");
        return;
      }
      if (alvo.closest("[data-folha-excluir]")) {
        abrirConfirmacao("excluir");
        return;
      }
      if (alvo.closest("[data-folha-editar]")) {
        fecharFolha();
      }
    });

    // Envia a exclusão ou desativação via HTMX no #painel-mes (sem reload).
    document.addEventListener(
      "submit",
      function (evento) {
        var form = evento.target;
        if (!form || !form.matches || !form.matches(".folha-acoes-form"))
          return;
        var url = form.getAttribute("action");
        if (!url) {
          evento.preventDefault();
          return;
        }
        if (!window.htmx || typeof window.htmx.ajax !== "function") {
          fecharFolha();
          return;
        }
        evento.preventDefault();
        evento.stopImmediatePropagation();
        var dialog = obterDialog();
        var campoCsrf =
          form.querySelector('input[name="csrfmiddlewaretoken"]') ||
          (dialog && dialog.querySelector("[data-mes-csrf]"));
        var campoMes = form.querySelector('input[name="mes"]');
        var valores = {};
        if (campoCsrf) valores.csrfmiddlewaretoken = campoCsrf.value;
        if (campoMes && campoMes.value) valores.mes = campoMes.value;

        fecharFolha();
        limparCache();
        window.htmx.ajax("POST", url, {
          target: "#painel-mes",
          swap: "outerHTML",
          values: valores,
        });
      },
      true
    );
  })();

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
