// Navegação com HTMX (hx-boost): feedback imediato no toque e barra discreta de carregamento.
(function () {
  var raiz = document.documentElement;

  function fecharMenusAbertos() {
    document
      .querySelectorAll(
        "details.ajustes[open], details.mais[open], details.adicionar-menu[open]"
      )
      .forEach(function (menu) {
        menu.open = false;
      });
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

  function encerrarCarregamento() {
    raiz.classList.remove("carregando");
  }

  document.addEventListener("htmx:beforeRequest", function (evento) {
    var origem = evento.detail && evento.detail.elt;
    raiz.classList.add("carregando");
    marcarAbaAtiva(origem);
    fecharMenusAbertos();
  });

  document.addEventListener("htmx:afterSettle", encerrarCarregamento);
  document.addEventListener("htmx:responseError", encerrarCarregamento);
  document.addEventListener("htmx:sendError", encerrarCarregamento);
  document.addEventListener("htmx:abort", encerrarCarregamento);
  document.addEventListener("htmx:historyRestore", encerrarCarregamento);
})();
