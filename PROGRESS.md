# gestao-financeira — Progresso

> Memória oficial do projeto (guardrail G5). Toda mudança de código entra aqui, na mesma
> resposta que a produziu. Mais recente no topo.

## 2026-12-29 — Ações por item na tela Mês (segurar no celular + botão `⋯`, editar e excluir)

- **Decisões do Vinícius (29/12/2026):** (1) permitir **Excluir de vez** para gasto fixo, gasto variável e entrada fixa (apagando cadastro e previstos), avisando e oferecendo **Só desativar** quando já houve meses pagos (bloqueado se houver `Movimento` antigo vinculado); (2) abrir o menu tanto ao **segurar o item no celular** (long-press ~450 ms) quanto pelo **botão discreto `⋯`** no canto da linha (e clique direito no PC); (3) para gasto parcelado/pontual, permitir **Editar** e **Excluir** só aquela parcela.
- **Backend** (`financas/forms.py`, `financas/urls.py`, `financas/views.py`): adicionado `PrevistoAvulsoEdicaoForm` e as rotas/views `excluir_gasto_fixo`, `desativar_entrada_fixa`, `excluir_entrada_fixa`, `editar_previsto` e `excluir_previsto`, além do helper `_responder_acao_mes` com suporte a HTMX no `#painel-mes` (e `desativar_gasto_fixo` atualizado para o mesmo fluxo). `_contexto_mes` anota `meses_pagos` e `tem_movimento_vinculado` na mesma consulta única (zero queries extras: mantém 6 queries no GET completo e 5 no HTMX parcial).
- **Interface, estilo e interação** (`templates/_painel_mes.html`, `templates/editar_previsto.html`, `templates/cadastros.html`, `templates/editar_gasto_fixo.html`, `templates/editar_entrada_fixa.html`, `templates/base.html`, `templates/sw.js`, `financas/static/financas/mes.css`, `financas/static/financas/navegacao.js`): botão discreto `⋯` (44×44 px), gesto de segurar com feedback visual leve e bloqueio do clique subsequente para não disparar o check "Pago" por acidente, clique direito no PC e `<dialog id="mes-acoes-dialog">` (bottom sheet no celular, modal compacto no desktop, sem anti-patterns do G19) em dois estágios (menu → confirmação contextual com aviso de histórico e envio via HTMX sem reload). Cadastros e telas de edição ganharam **Excluir** (e **Desativar** em entrada fixa). Cache-busters e Service Worker atualizados para `2026-12-29a`.
- **Verificação:** `manage.py check` e `makemigrations --check --dry-run` limpos (sem migração). 10 novos testes em `financas/test_acoes_mes.py`; 82/82 testes direcionados passaram; na suíte completa com hash rápido de teste, passou de 544/545 para **554/555** (mesma falha pré-existente em `test_rotina_usa_no_maximo_5_queries`). Conferido no Chromium headless a 375 px e 1280 px (zero erros JS, zero overflow, alvos ≥ 44 px, long-press sem marcar checkbox, aviso de histórico com "Só desativar" e exclusão via HTMX em 1 POST).
- **Falta conferir na vila** no celular e rodar `collectstatic --noinput` + Reload após deploy.

## 2026-12-26 — Recategorização de lançamentos pelo Muse na gestão

- Decisões do Vinícius (26/12/2026): liberar em `/api/muse/management/` (aproveitando o `GET ?resource=lancamentos&month=AAAA-MM` e o fluxo de prévia assinada + `confirmation`), alterando **apenas `categoria`**, para **lançamentos ativos manuais e importados** (inclusive já categorizados; cancelados continuam fora).
- Adicionada a operação `_lancamento` em `financas/muse_operacoes.py` (`recurso: "lancamento"`, `id` obrigatório, `campos: {"categoria": <id>}`). A consulta filtra `cancelado=False` (G9, 404 para cancelado/inexistente), exige categoria ativa do mesmo `tipo` exceto “Não categorizado” (400 caso contrário), rejeita criação e qualquer outro campo, inclui lançamento e categoria de destino (`entra_no_gasto`) na prévia assinada (409 se algo mudar antes da confirmação) e grava com `update_fields=["categoria"]`. Funciona para os dois Muses sem cruzar confirmação.
- Atualizado o guia `docs-dev/guias/muse-gestao.md` com as novas regras e a linha `lancamento` na tabela de POST. Sem migração (`makemigrations --check --dry-run` e `manage.py check` limpos).
- Testes: 5 novos testes (4 em `financas/test_muse_gestao.py` e 1 em `financas/test_muse_duplo.py`). Os 45 testes do Muse passaram (`OK`); na suíte completa com hash rápido de teste, passou de 539/540 para **544/545**, com a mesma falha pré-existente em `test_rotina_usa_no_maximo_5_queries` (6 em vez de 5).
- **Falta conferir na vila** após publicar e atualizar as instruções do Muse (P2-29).

## 2026-12-26 — Opção de gasto nas categorias

- Cadastro e edição ocultam a opção de gasto nas receitas. A lista reserva “fora do gasto” às despesas. Editar receitas preserva o valor anterior. Cálculos mantidos.
- Chromium a 375 px confirmou a alternância entre os tipos. Passaram os 15 testes de categorias. Com hash de teste acelerado, a suíte passou de 537/538 para 539/540, com a mesma falha na Rotina.
- Falta conferir na vila.

## 2026-12-26 — Segundo Muse com credenciais próprias

- Vinícius confirmou o funcionamento da gestão principal (P2-27). Reproduzido 401 nas quatro rotas com as variáveis secundárias antes da correção.
- Autenticação comum reconhece os quatro tokens com sufixo `_2` e mantém os originais. Recusa credenciais repetidas e de outro serviço. `MUSE_ROUTINE_USER_ID_2` define a rotina padrão da segunda pessoa sem fallback. Os dois perfis reais continuam selecionáveis. Confirmações de gestão e exclusão de tarefa são específicas de cada integração.
- Sem migração. Seis novos testes passaram. A suíte com hash rápido de testes passou de 532 para 538 com a mesma falha anterior no orçamento de consultas da rotina (6 em vez de 5).
- **Falta conferir na vila** após publicação e vínculo da segunda integração (P2-28).

## 2026-12-26 — Gestão pelo Muse e sugestões com aprovação

- Vinícius escolheu a opção B. O Muse consulta lançamentos e mantém a categorização dos pendentes pelo conector específico. Sugestões próprias aguardam autorização na conversa. Pedidos diretos seguem o guia, com confirmação adicional para exclusões, desativações, saldo inicial e operações em massa.
- GET e POST em `/api/muse/management/` com credencial exclusiva. Contas, categorias, recorrências, parcelas, destinações, planos, nomes de perfis e metas anuais quando instaladas. Previsto aberto → ignorado registra o check e o valor variável. Ignorado → aberto limpa o valor. Pago vinculado a lançamento fica bloqueado.
- Prévia assinada por dez minutos. O Muse verifica o consentimento no WhatsApp. A API valida o pedido assinado e o estado incluído na prévia. Nenhuma escrita em Movimento pelo novo conector.
- Suíte com hash rápido para teste passou de 524 para 532 testes, com a mesma falha anterior de consultas da rotina (6 em vez de 5). Oito testes novos passaram. Pacote isolado sobre f296c7e com 521 testes aprovados e um de metas omitido por ausência do recurso.
- **Falta conferir na vila** após publicação e configuração do conector (P2-27).

## 2026-12-26 — Metas anuais na tela de rotina

- Adicionado o modelo `MetaAnual` (`financas/models.py`) e a migration `financas/migrations/0015_metaanual.py` (aplicada no `db.sqlite3` local em 26/12 com autorização do dono; falta aplicar no servidor).
- Decisões confirmadas com o usuário: metas **por perfil real** (os dois perfis podem gerenciar; usuário técnico responde 404 — G9), **separadas por ano** (navegação por ano com `?ano_metas=AAAA`), com **título e descrição opcional**, check de concluída sem expirar nem zerar, edição e exclusão.
- Rotas, views (`criar_meta_anual`, `concluir_meta_anual`, `desfazer_conclusao_meta_anual`, `editar_meta_anual`, `excluir_meta_anual`), `MetaAnualForm`, `MetaAnualAdmin`, seção no final de `_painel_rotina.html`, `templates/editar_meta_anual.html` e estilos no `app.css` (seguindo G19).
- Suíte de rotina e metas anuais: 107 testes na linha de base, todos verdes; **117 testes passaram** após a entrega (incluindo os 10 novos em `financas/test_metas_anuais.py`). Conferido na vila pelo usuário em 26/12/2026.

## 2026-12-26 — Gasto pontual pela opção parcelada

- Vinícius decidiu retirar o cadastro avulso da aba Mês. Gasto parcelado abre com quantidade 1 e explica o uso para um único vencimento. Os avulsos existentes continuam na lista e nos totais.
- Suíte com hash rápido de teste passou de 513 para 514 testes, incluindo o mês seguinte à parcela única e a validação acessível. Falta conferir na vila.

## 2026-12-26 — Pluggy multi-conta validada em produção e rotina 4x ao dia

**Pedido do dono:** concluir a integração da Pluggy para as duas contas (Vinícius e Kethlen) em produção, publicar a branch na `main` para ativar o GitHub Actions e aumentar a frequência da rotina automática para 4x por dia.

**Mudou:**
- **Publicação na `main` (24/12, commit `1be1d40`):** merge fast-forward de `refatoracao/integracao-efi-bank` em `main` e push para o remoto, ativando `.github/workflows/importar-pluggy.yml` na branch padrão e removendo o workflow antigo do Efí; servidor PythonAnywhere atualizado para a `main` com migrations `0001`–`0014` aplicadas e `collectstatic` rodado (`P2-22` fechado).
- **Pluggy multi-conta em produção (25–26/12):** conexões liberadas no Pluggy Passport (Acesso via API) para os dois CPFs, `PLUGGY_CONEXOES` configurado no `.env` do PythonAnywhere, `--dry-run`, importação real, ajuste de `saldo_inicial` nas duas contas ativas e execução do workflow `Importar Pluggy` validada com sucesso (`P2-23` fechado).
- **Rotina 4x/dia e diagnóstico de erro (`.github/workflows/importar-pluggy.yml`):** cron ajustado de `0 10,19 * * *` (2x/dia) para `0 1,10,15,20 * * *` (07:00, 12:00, 17:00 e 22:00 BRT) e `curl -fsS` trocado por `curl --fail-with-body -sS` para exibir o JSON de erro no log do Actions caso alguma execução falhe.
- **Docs:** `PENDENCIAS.md`, `AGENTS.md` e `docs-dev/a-codar/03-deploy-pythonanywhere.md` atualizados com o novo agendamento e o fechamento de `P2-22` e `P2-23`.

**Conferido na vila pelo usuário em 26/12/2026.**

## 2026-12-26 — Contas e gastos parcelados

- Início soma os saldos exibidos das contas ativas. Lançamentos mostra a conta ao lado da autoria.
- Vinícius decidiu em 25/12 que a primeira parcela pertence ao mês aberto. O cadastro cria N previstos avulsos numerados, um por mês, junto aos fixos. Em mês curto vence no último dia e depois volta ao dia escolhido.
- Aberta → paga retira a parcela de Falta pagar. Paga → aberta a inclui novamente. Ambas preservam o planejado, o saldo e as demais parcelas.
- Suíte com hash rápido apenas em testes. 509 passaram antes e 513 depois. Sem migração. Falta conferir na vila.
- Auditoria de regras de 26/12. Corrigidas as instruções antigas do Efí. Referências históricas dos planos antigos preservadas. Próxima auditoria em 26/01/2027.

## 2026-12-25 — Rotina do Muse nos dois perfis

- Vinícius confirmou os testes da integração anterior e autorizou gerenciar tarefas nos dois perfis reais. O perfil configurado continua como padrão. Hoje e qualquer dia passado válido aceitam marcar e desmarcar. Reproduzido o bloqueio de ontem (400) antes de corrigir.
- GET lista perfis e cadastros. POST cria e edita com TarefaForm. Excluir tarefa e histórico exige prévia assinada de dez minutos e o Muse deve aguardar confirmação explícita na conversa. Desmarcar preserva o cadastro e os demais dias.
- Testes com dados fictícios passaram antes (504) e depois (509), incluindo os dez da rotina do Muse.
- **Falta conferir na vila** após atualizar o servidor e o Muse (P2-25). Sem migração.

## 2026-12-23 — Categorização pelo Muse

- Vinícius aprovou a opção A. O Muse pode consultar descrição, valor, data e tipo dos pendentes, classificar casos claros e perguntar sobre dúvidas. A decisão de confiança fica no conector.
- GET e POST em `/api/muse/categorization/` com `MUSE_CATEGORY_TOKEN` exclusivo. Segue a tela de categorização de importados ativos e só altera a categoria enquanto continuar “Não categorizado”. Sem migração.
- Os 499 testes iniciais e os 504 finais passaram. Os cinco novos usam dados fictícios.
- **Falta conferir na vila** após publicação e configuração do Muse (P2-26).

## 2026-12-23 — Consulta e conclusão da rotina pelo Muse

- GET e POST em `/api/muse/routine/` com token próprio e perfil fixado no servidor. A consulta usa `detalhe_do_dia`, inclusive para datas futuras. A conclusão em lote usa a mesma chave tarefa/data do app e valida todo o lote antes de gravar.
- Escopo inicial de escrita limitado a hoje no fuso do app, com data explícita para evitar que uma resposta tardia marque o dia seguinte. Sem migração.
- Os 494 testes iniciais e os 499 finais passaram, incluindo cinco novos de rotina pelo Muse.
- **Falta conferir na vila** com o conector e o agendamento do Muse (P2-25).

## 2026-12-16 — Performance da tela de Lançamentos: paginação HTMX, `.values()` e troca de mês parcial

**Pedido do dono:** analisar por que a tela de Lançamentos ainda demorava para carregar e deixá-la no mínimo 2x mais rápida, aplicando os 4 itens propostos.

**Mudou:**
- **Backend enxuto e paginação de 40 em 40** (`financas/views.py`): `lancamentos` agora busca apenas as colunas necessárias via `.values(...)` em vez de instanciar `Movimento` + `Categoria` + `User` completos, pré-monta a URL de edição fora do loop (sem `{% url %}` por linha) e pagina em fatias de 40 lançamentos (`LANCAMENTOS_POR_PAGINA = 40`). O total "Gasto realizado" continua somando o mês inteiro (sem query extra quando o mês cabe nos primeiros 40 itens; 1 `Sum` agregado quando há mais).
- **Parciais HTMX na troca de mês e no "Carregar mais"** (`templates/_cabecalho_lancamentos.html`, `templates/_painel_lancamentos.html`, `templates/_lancamentos_itens.html`, `templates/lancamentos.html`): trocar de mês usa `hx-get` direto no `#painel-lancamentos` com cabeçalho atualizado via `hx-swap-oob="true"` (3 queries sem carregar `Conta`/`Categoria`/`MovimentoRapidoForm` nem `base.html`); o botão **Carregar mais** busca a próxima fatia de 40 itens em 3 queries sem repetir o cabeçalho do dia quando um dia continua na página seguinte (`.dia-continuacao`). Adicionado `Vary: HX-Request, HX-Target`.
- **Navegação e renderização no celular** (`financas/static/financas/navegacao.js`, `financas/static/financas/lancamentos.css`, `templates/base.html`, `templates/sw.js`): removida a clonagem/serialização duplicada de `<main>` quando não há `ul.mensagens`; `htmx.process()` agora processa apenas `form` e elementos com atributos `hx-*` em vez de varrer todos os links da lista; adicionado `content-visibility: auto` em `.lancamentos-lista .dia` e estilo do botão `.botao-carregar-mais` (44px, sem anti-patterns do G19). Cache-busters e `CACHE_NOME` do Service Worker atualizados para `2026-12-16c`.
- **Testes e medição** (`financas/test_performance.py`): 4 novos testes cobrindo paginação de 40 com total do mês preservado, "Carregar mais" via HTMX em 3 queries sem repetir cabeçalho do dia, troca de mês parcial com `hx-swap-oob` em 3 queries e página inválida. Benchmark local (banco em memória, 300 movimentos no mês): **24,7 ms → 5,0 ms** (~4,9x mais rápida) e HTML de **157 KB → 28 KB** (~5,6x menor); com 150 movimentos: **12,1 ms → 5,4 ms** (~2,25x mais rápida) e **85 KB → 28 KB**.

**Testes:** 494 testes executados (`manage.py test --parallel`), todos verdes (`OK`; linha de base: 490 + 4 novos); `makemigrations --check --dry-run` sem pendências.

**Falta conferir na vila:** abrir Lançamentos no celular/PC, navegar entre meses, testar o botão "Carregar mais" num mês cheio e, no PythonAnywhere após o deploy, rodar `collectstatic --noinput` e **Reload** para servir os novos `navegacao.js` e `lancamentos.css`.

## 2026-12-16 — Guia HTML interativo para configurar Pluggy multi-conta em produção

**Pedido do dono:** consolidar onde a configuração da Pluggy (duas contas: Vinícius e Kethlen) parou, conferir se havia alguma pendência de código e gerar um documento HTML com o passo a passo completo para executar em produção.

**Mudou:**
- `docs-dev/guias/configurar-pluggy-producao.html`: criado guia operacional autocontido (paleta Verde profundo do `DESIGN.md`, sem anti-patterns do G19 e sem segredos — G13), com 15 passos em 5 etapas, checkboxes persistidos em `localStorage`, barra de progresso, botões de copiar para o molde do `.env` e comandos (PC, merge na `main` e PythonAnywhere) e tabela de solução rápida de erros.

**Testes:** 490 testes executados antes da criação do guia, todos verdes (`OK`); `makemigrations --check` sem pendências.

**Falta conferir na vila:** abrir o guia `docs-dev/guias/configurar-pluggy-producao.html` e executar as 5 etapas (`P2-22` e `P2-23`).

## 2026-12-16 — Velocidade e fluidez: navegação instantânea, Mês sem reload, SQLite em RAM e Service Worker

**Pedido do dono:** deixar o app 5x mais rápido e fluído (tanto na troca de telas quanto nas interações diárias no celular/PythonAnywhere).

**Diagnóstico e o que mudou:**
- **Troca instantânea de telas sem recarregar topo/barra inferior** (`templates/base.html`, `financas/static/financas/navegacao.js`): `<main id="conteudo-principal">` agora é o único bloco trocado na navegação GET; cabeçalho, barra inferior e sprite SVG permanecem intactos no DOM. Entrou cache em memória (SWR, 12s fresco / 60s stale, limpo automaticamente em qualquer POST ou após 30s em segundo plano — nunca grava dados financeiros em `localStorage`) e prefetch por intenção (`pointerdown`/toque no celular e hover/foco no desktop) com deduplicação de requisições (`emVoo`), evitando desperdício no worker único do PythonAnywhere.
- **Tela Mês 100% sem full-page reload e com UI otimista** (`templates/_painel_mes.html`, `templates/previstos.html`, `financas/views.py`, `financas/static/financas/navegacao.js`): extraído o fragmento `#painel-mes` (no padrão de `_painel_rotina.html`), substituindo `onchange="this.form.submit()"` (que furava o `hx-boost` e fazia POST + 302 + reload completo) por `hx-post`/`hx-get` direto no `#painel-mes` (1 único round-trip, preservando a rolagem). Checks de **Mês** e **Rotina** agora aplicam o estado visual imediatamente (0ms) antes da confirmação do servidor, com delegação global do campo inline de gasto variável; seletor de perfis da **Rotina** (`templates/_painel_rotina.html`) também passa a usar HTMX parcial. Adicionado `Vary: HX-Request, HX-Target` nas rotas com resposta mista.
- **SQLite e queries enxutas no backend** (`config/settings.py`, `financas/apps.py`, `financas/forms.py`, `financas/rotina.py`, `financas/views.py`):
  - `CONN_MAX_AGE = 60` e `timeout = 20` no SQLite + PRAGMAs seguros para local e NFS/PythonAnywhere (`temp_store=MEMORY`, `cache_size=-16000` [16 MB em RAM], `synchronous=NORMAL`, `foreign_keys=ON`).
  - `inicio`: unificadas as consultas de saldo, gasto do mês e existência de movimentos numa única agregação; pula `top_categorias` quando o gasto do mês é zero.
  - `previstos`: eliminadas as 6 consultas repetidas de `Categoria` (agora 1 consulta abastece todos os formulários via `categorias_prontas`), unificada a leitura e os totais de `Previsto` do mês em 1 consulta (caiu de ~12 queries para 6 no GET completo e 5 no HTMX parcial).
  - `lancamentos`: 1 consulta única de categorias ativas e `select_related` enxuto (`categoria`, `criado_por`).
  - `rotina`: reaproveita `perfis_reais()` e o mapa `conclusoes_do_mes()` entre a lista do dia e o calendário, removendo a subquery `Exists` e a busca duplicada de usuários.
- **Fluidez tátil e Service Worker do PWA** (`financas/static/financas/navegacao.css`, `templates/sw.js`, `financas/urls.py`, `financas/views.py`): `touch-action: manipulation` e feedback `:active` imediato em todos os controles interativos, micro-transição GPU-only (`opacity` + `translateY`) respeitando `prefers-reduced-motion: reduce`, e Service Worker em `/sw.js` com cache-first exclusivo para `/static/financas/` (zero HTML ou dado financeiro em cache persistente). Cache-busters de `navegacao.css` e `navegacao.js` atualizados para `2026-12-16b`.
- **Testes** (`financas/test_performance.py`, `financas/test_uso_diario.py`): 12 novos testes cobrindo HTMX parcial do `#painel-mes` (fixo, variável com validação, reabrir e `Vary`), orçamento de queries (`assertNumQueries`) nas 4 telas principais, `/sw.js`, ativos de navegação/UI otimista e PRAGMAs do SQLite.

**Testes:** 490 testes, todos verdes (linha de base: 478 + 12 novos).

**Conferido na vila pelo usuário em 16/12/2026** (no servidor PythonAnywhere, rodar `collectstatic --noinput` e **Reload** após o `git pull` para servir os novos `navegacao.js` e `navegacao.css`).

## 2026-12-16 — Correção do zoom no gasto variável e nome de exibição na rotina

**Pedido e decisão do dono:**
1. No celular, ao marcar o check de um gasto variável e abrir o campo de valor pago, o navegador dava zoom forte e não voltava ao normal.
2. Na aba **Rotina**, o usuário aparecia com o login `viniciusapps`; o dono escolheu permitir editar o nome de exibição direto no app (salvando em `first_name`) e incluir uma migration de dados que já preenche `"Vinícius"` quando o nome está vazio.

**Mudou:**
- `financas/static/financas/mes.css` e `templates/base.html`: `.campo-valor-inline` agora usa `font: inherit; font-size: 1rem;` (16px, impedindo o auto-zoom do Safari/mobile ao focar), com borda, fundo, padding e foco no padrão do app; cache-buster de `mes.css` atualizado para `2026-12-16a`.
- `financas/forms.py`, `financas/urls.py`, `financas/views.py` e `templates/_painel_rotina.html`: adicionado `NomePerfilForm`, rota `POST /rotina/perfil/<int:pk>/nome/` (`alterar_nome_perfil`, restrita a `perfis_reais()` com 404 para usuário técnico ou inexistente — G9) e bloco discreto **Alterar nome** no painel da Rotina; ao salvar, atualiza `first_name` e limpa `last_name` para exibir exatamente o nome curto escolhido.
- `financas/migrations/0014_nome_exibicao_vinicius.py`: migration de dados idempotente (`RunPython`) que preenche `first_name="Vinícius"` para `username="viniciusapps"` quando `first_name` e `last_name` estão vazios.
- `financas/test_mes.py` e `financas/test_rotina.py`: 7 novos testes cobrindo `font-size: 1rem` no campo inline, alteração de nome (próprio e do outro perfil), nome vazio recusado, 404 para usuário técnico/inexistente, login/POST obrigatórios e a migration `0014`.

**Testes:** 478 testes, todos verdes (linha de base: 471 + 7 novos).

**Conferido na vila pelo usuário em 16/12/2026** (migration `0014_nome_exibicao_vinicius` aplicada no PC; resta aplicar `0012`, `0013` e `0014` no servidor após o deploy, `P2-22`).

## 2026-12-16 — Botão "Atualizar agora" removido do Início

**Pedido do dono:** tirar o botão "Atualizar agora" da tela inicial. A Pluggy atualiza sozinha
(rotina 2x ao dia) e não há como forçar a atualização antes.

**Mudou:**
- `templates/inicio.html`: o formulário do botão saiu da seção do saldo.
- `financas/static/financas/inicio.css`: removidos os estilos do botão no saldo e a grade de duas
  colunas que só existia para ele; `templates/base.html` sobe a versão do `inicio.css` para `2026-12-16a`.
- A rota `POST /atualizar-pluggy/` (`atualizar_pluggy`) continua no código, sem botão que a chame
  (o pedido foi só tirar o botão).
- `financas/test_inicio.py`: teste novo garante que o Início não mostra o botão.
- Docs: `AGENTS.md`, `03-deploy-pythonanywhere.md`, `OPERACAO.md` e P2-23 do `PENDENCIAS.md` deixam
  de citar o botão.

**Falta conferir na vila:** abrir o Início e ver o bloco do saldo sem o botão.

## 2026-12-16 — Rotina com seleção de data e atualização em tempo real (HTMX)

**Pedido e decisão do dono:**
1. Permitir selecionar qualquer data passada (ex.: ontem) na tela de **Rotina** e marcar/desmarcar tarefas daquela data em tempo real, atualizando a lista, o resumo e a cor/fração daquele dia no calendário sem recarregar a página.
2. Unificar em **lista única guiada pela data selecionada** (hoje por padrão, ou qualquer dia anterior via seletor de data / setas `<` `>` / toque no calendário), eliminando o bloco duplicado `#detalhe-dia` abaixo do calendário.
3. Manter a regra de exibir em dias passados apenas as tarefas que já existiam naquela data (`criada_em <= dia`) e valiam naquele dia da semana.

**Mudou:**
- `financas/views.py`: criado `_eh_htmx_painel_rotina` (diferencia requisições HTMX do painel `#painel-rotina` da navegação `hx-boost`) e `_contexto_rotina` (compartilhado por `rotina`, `concluir_tarefa` e `desfazer_conclusao_tarefa`). A lista principal consulta conclusões para `dia_selecionado` (padrão `hoje`), calcula setas de dia anterior/seguinte, bloqueia futuro, mantém o destaque `Atrasada` apenas para `hoje`, e devolve o fragmento `_painel_rotina.html` em tempo real quando a requisição vem do HTMX (preservando redirect com mensagens para fallback sem HTMX).
- `templates/_painel_rotina.html` e `templates/rotina.html`: extraído o painel `#painel-rotina` com barra de seleção de data (rótulo `Hoje` / `Ontem` / dia da semana + `DD/MM/AAAA`, setas `<` `>`, `<input type="date" max="hoje">` e link `Voltar para hoje`), checkboxes com `hx-post` + `hx-trigger="change"` + `hx-target="#painel-rotina"` (atualizando lista, contador e cor do calendário de uma vez) e cliques no calendário e setas de mês também via `hx-get`. Removido o bloco separado `#detalhe-dia`.
- `financas/static/financas/app.css` e `templates/base.html`: estilos da barra de data (`.rotina-data-barra`, `.rotina-data-input`, `.mes-seta.desabilitada`, alvo de toque ≥ 44px, sem filete colorido — G19), remoção das regras órfãs de `.detalhe-dia` e atualização do cache-buster de `app.css` para `2026-12-16a`.
- `financas/test_historico_rotina.py`, `financas/test_horario_tarefa.py` e `financas/test_dias_da_tarefa.py`: adaptados para a lista unificada + 6 novos testes cobrindo seletor de data, atualização em tempo real via HTMX (lista + cor/fração no calendário ao concluir e desmarcar), troca de data parcial, preservação do `hx-boost` completo e recusa 400 para data futura/inválida via HTMX.

**Testes:** 470 testes, todos verdes (linha de base: 464 + 6 novos).

**Falta conferir na vila:** abrir `/rotina/` no celular e no desktop, trocar a data pelas setas, pelo campo de data e clicando num dia do calendário, e marcar/desmarcar tarefas de ontem conferindo a atualização imediata da cor no calendário.

## 2026-12-15 — Unificação de gastos fixos e gastos variáveis como gastos previstos

**Pedido e decisão do dono:**
1. Tratar gastos variáveis também como gastos previstos, na mesma lista única da aba **Mês** (diferenciados pela tag **Variável**) e entrando no **"Falta pagar"** do **Início**.
2. Cadastro de gasto variável com nome próprio, categoria, valor estimado e dia de vencimento opcional (em vez de um teto por categoria).
3. Ao clicar no check de um gasto variável (1 check por mês), abrir campo inline para informar o valor real pago, gravar `valor_pago` no previsto do mês e riscar o item (sem criar `Movimento`, igual ao gasto fixo, para evitar duplicidade com a Pluggy); desmarcar limpa `valor_pago` e restaura o valor estimado.
4. Preservar as tabelas antigas (`Destinacao` e `PlanoDestinacao`) no banco sem `DROP TABLE` (G3), apenas deixando de exibi-las nas telas.

**Mudou:**
- `financas/models.py` e `financas/migrations/0013_gasto_variavel_previsto.py`: adicionados `NaturezaGasto` (`fixo` / `variavel`), campo `natureza` em `GastoFixo` e `Previsto`, `valor_pago` em `Previsto` (com constraint `previsto_valor_pago_so_quando_resolvido`), `dia_vencimento` e `vencimento` opcionais, ordenação com `nulls_last=True` e propriedades `eh_variavel` e `valor_efetivo`.
- `financas/gastos_fixos.py` e `financas/forms.py`: geração/atualização mensal de `Previsto` preservando `natureza` e vencimento opcional; novos formulários `GastoVariavelForm` e `ValorPagoForm`.
- `financas/views.py` e `financas/muse_api.py`: `inicio`, `previstos`, `cadastros`, `editar_gasto_fixo`, `desativar_gasto_fixo`, `ignorar_previsto`, `reabrir_previsto` e `montar_resumo_financeiro` atualizados para a lista única de gastos previstos (com grupo **Sem data**), cálculo de `Livre no mês` usando `Coalesce("valor_pago", "valor")` nos variáveis e fluxo simétrico de check/desmarcar (G10).
- `templates/previstos.html`, `templates/inicio.html`, `templates/cadastros.html`, `templates/editar_gasto_fixo.html`, `financas/static/financas/app.css`, `financas/static/financas/mes.css` e `templates/base.html`: lista única **Gastos previstos**, tag **Variável**, título riscado quando pago, formulário inline de `valor_pago` ao clicar no check do variável e seção **Gastos variáveis** em Cadastros.
- Testes: atualizados `test_inicio.py`, `test_muse_api.py`, `test_destinacoes.py` e `test_mes.py` + 5 testes novos em `GastoVariavelPrevistoTests` cobrindo criação sem data, check com validação de `valor_pago` sem criar `Movimento`, reabrir limpando `valor_pago`, edição em Cadastros e constraint do banco.

**Testes:** 464 testes, todos verdes (linha de base: 461).

**Falta conferir na vila:** aplicar a migration `0013_gasto_variavel_previsto` no PC e no servidor (P2-22), recadastrar os gastos variáveis desejados com nome próprio e testar o check com campo de valor na aba Mês.

## 2026-12-15 — Endpoint somente leitura para consulta e resumo semanal via Muse (WhatsApp)

**Pedido e decisão do dono:**
1. Expor um endpoint somente leitura em JSON para o conector do **Muse** (WhatsApp), permitindo tanto o resumo semanal automático quanto consultas em tempo real (saldo, livre no mês, gastos fixos em aberto e gastos por categoria).
2. Aprovada a exposição dos totais do mês ao Muse (regra 2 do projeto) usando token exclusivo somente leitura (`MUSE_TOKEN` no `.env`), sem reaproveitar `IMPORT_TOKEN`.

**Mudou:**
- `financas/muse_api.py`: criados `validar_token_muse`, `interpretar_mes` e `montar_resumo_financeiro`, reaproveitando exatamente as mesmas regras da tela Início (saldo só de contas ativas, planejado do mês, gasto realizado só de categorias com `entra_no_gasto=True`, gastos fixos em aberto com status `overdue`/`due_today`/`pending` e gastos por categoria com percentual e `planned`/`remaining` quando há destinação ativa). Valores monetários vão como strings decimais (`"1234.56"`) e datas em ISO 8601.
- `financas/views.py` e `financas/urls.py`: adicionada a rota `GET /api/muse/financial-summary/` (`muse_financial_summary`), autenticada por `Authorization: Bearer <token>` via `secrets.compare_digest`, com `Cache-Control: no-store` e suporte opcional a `?month=AAAA-MM` e `?section=pending|categories`.
- `financas/test_muse_api.py`: 11 testes cobrindo autenticação (sem header, token inválido, sem prefixo Bearer, `MUSE_TOKEN` ausente), `POST` bloqueado (405), cálculos completos batendo com a tela Início, status dos pendentes, filtros `?section=` e `?month=` (sem criar previstos retroativos em meses passados) e entradas inválidas (400).
- `.env.example` e `PENDENCIAS.md`: documentada a variável `#MUSE_TOKEN=` e aberta a pendência `P2-24` para publicar e ativar no PythonAnywhere + Muse.

**Testes:** 461 testes, todos verdes (linha de base: 450 + 11 novos).

**Falta conferir na vila:** publicar no PythonAnywhere, definir `MUSE_TOKEN` no `.env` do servidor, testar o `GET /api/muse/financial-summary/` em produção e concluir o cadastro no Muse (P2-24).

## 2026-12-15 — Revisão de interface para celular e desktop

- Mantida a direção Verde profundo. O cabeçalho reúne marca, navegação e “+ Lançar”, liberando a área das listas. A barra inferior continua no celular. Escape fecha menus e devolve o foco ao controle.
- Início e Mês compartilham o cálculo visual do valor livre, com parcelas alinhadas. O Início distingue contas vencidas e futuras. O Relatório exibe o total primeiro e mostra a participação de cada categoria. Corrigida a largura das barras com percentuais decimais em pt-BR.
- Lançamentos, Rotina, Cadastros e Categorias aproveitam duas colunas quando há espaço. A criação de categorias fica recolhida com abertura em caso de erro. Contas, detalhes, formulários de edição e login receberam ajustes de contraste, espaçamento e foco. O login permite mostrar a senha.
- Verificação local com dados inventados e SQLite em memória. Os 450 testes passaram com hash de senha acelerado para testes. No Chromium, 23 telas e estados em 11 larguras entre 320 e 1280 px, sem extrapolar a largura. Exercitados os menus, o fechamento por Escape, a expansão dos formulários e do relatório e o controle da senha. A verificação foi em navegador, sem aparelho físico ou publicação.

## 2026-12-14 — Suporte a múltiplas conexões Pluggy (conta Vinícius e conta Kethlen)

**Pedido e decisão do dono:**
1. Retomar a integração com a Pluggy (Meu Pluggy) suportando **duas contas bancárias de CPFs diferentes** (Vinícius e Kethlen). Como o Meu Pluggy gratuito é individual por CPF, cada pessoa usa seu próprio login/credencial da Pluggy (Opção B) e cada banco importa para sua própria conta no app (Opção A; saldo somado no Início).
2. Manter credenciais só no `.env` (sem migration nova no banco), via lista `PLUGGY_CONEXOES` + prefixo `PLUGGY_<NOME>_*`, preservando compatibilidade com o modo de 1 conta (`IMPORT_CONTA`).

**Mudou:**
- `financas/pluggy_api.py`: adicionados o dataclass `ConexaoPluggy` e a função `ler_conexoes_pluggy()` que lê `PLUGGY_CONEXOES` (ex.: `vinicius,kethlen`) e as variáveis `PLUGGY_<NOME>_CLIENT_ID`, `PLUGGY_<NOME>_CLIENT_SECRET`, `PLUGGY_<NOME>_ITEM_ID`, `PLUGGY_<NOME>_CONTA` e o opcional `PLUGGY_<NOME>_CONTA_ID` — validando campos faltantes sem expor segredos (G13) e mantendo fallback para o modo legado (`IMPORT_CONTA`).
- `financas/management/commands/importar_pluggy.py`: `--conta` passou a ser opcional e entrou `--conexao <nome>`. Sem `--conta` nem `--conexao`, o comando importa todas as conexões de `PLUGGY_CONEXOES` em sequência; se uma falhar, continua para as demais e encerra com erro listando as falhas.
- `financas/views.py`: extraído `_executar_importacao_pluggy(desde)` usado por `atualizar_pluggy` (botão "Atualizar agora") e `importar_pluggy_tarefa` (GitHub Actions). No modo múltiplas conexões, uma conta não trava a outra: o botão mostra mensagem de sucesso e/ou erro por conexão, e o endpoint da rotina devolve `conexoes` (200) ou `atualizadas` + `erros` (500 em falha parcial/total).
- Testes: 16 testes novos em `financas/test_pluggy_api.py` (6), `financas/test_importacao_pluggy.py` (6), `financas/test_atualizar_pluggy.py` (2) e `financas/tests.py` (2), cobrindo leitura por prefixo, validação sem vazar segredo, modo legado, `--conexao`, importação de todas as conexões e falha parcial no comando, botão e endpoint.
- Documentação: atualizados `.env.example`, `docs-dev/guias/OPERACAO.md`, `docs-dev/a-codar/03-deploy-pythonanywhere.md` e `PENDENCIAS.md` (aberta P2-23).

**Testes:** 450 testes, todos verdes (linha de base: 434 + 16 novos).

**Falta conferir na vila:** conectar as duas contas no Meu Pluggy (Vinícius e Kethlen), criar a conta da Kethlen no app, preencher `PLUGGY_CONEXOES` no `.env` (PC e servidor), testar `.venv/bin/python manage.py importar_pluggy --dry-run` e validar o botão **"Atualizar agora"** após o deploy (P2-23).

## 2026-12-08 — Horário opcional nas tarefas da rotina

**Pedidos do dono:**
1. Permitir definir um horário ao criar (e editar) tarefas da rotina, de forma opcional (tarefas já criadas continuam sem horário).
2. Ordenar as tarefas por horário primeiro (ordem cronológica) e deixar as sem horário no final na ordem de criação.
3. Destacar visualmente na lista de hoje quando uma tarefa com horário já passou da hora local atual sem estar concluída.

**Mudou:**
- `financas/models.py` e `financas/migrations/0012_tarefa_horario.py`: adicionado o campo `Tarefa.horario` (`TimeField`, `null=True, blank=True`) e atualizado `Meta.ordering` para `[models.F("horario").asc(nulls_last=True), "id"]`. Migration gerada e aplicada no banco do PC em 08/12 com autorização do dono (G3).
- `financas/forms.py` e `financas/admin.py`: `TarefaForm` passou a incluir `"horario"` com rótulo `"Horário (opcional)"`, widget `<input type="time">` (`format="%H:%M"`) e `aria-describedby` em erro; `TarefaAdmin.list_display` passou a exibir `"horario"`.
- `financas/views.py` e `financas/rotina.py`: a view `rotina` e `detalhe_do_dia` ordenam as tarefas com `F("horario").asc(nulls_last=True), "id"`. Na lista de hoje, a view calcula `atrasada_hoje` comparando `timezone.localtime().time() > tarefa.horario` quando a tarefa tem horário e não está concluída.
- `templates/rotina.html`, `templates/editar_tarefa.html` e `financas/static/financas/app.css`: exibido o campo de horário nos formulários de criação e edição, mostrado `HH:MM` na lista de hoje, em "Outros dias" e no detalhe do dia do histórico, e aplicado o destaque de atraso (`.tarefa-atrasada .tarefa-horario` + badge `.estado.estado-atraso` com o texto "Atrasada", sem filete colorido em aresta; G19).
- `financas/test_horario_tarefa.py`: 8 testes novos cobrindo criação opcional, validação de horário inválido, pré-preenchimento `HH:MM` e remoção na edição, ordenação nas três listas (hoje, "Outros dias" e detalhe do histórico) e destaque de atraso.

**Testes:** 434 testes, todos verdes (linha de base: 426 + 8 novos).

**Falta conferir na vila:** testar no app local (criar/editar uma tarefa com horário e outra sem, e conferir a ordenação e o destaque "Atrasada" após passar do horário) e aplicar a migration `0012_tarefa_horario` no servidor após o deploy.

## 2026-12-08 — Retorno à Pluggy (Meu Pluggy) e remoção do código do Efí Bank

**Decisão do dono:** descontinuar o Efí Bank (conta bloqueada sem aviso prévio) e voltar para a **Pluggy / Meu Pluggy** (Open Finance, uso pessoal gratuito, contas CPF), mantendo todas as evoluções feitas depois (reestruturação de UX, navegação com HTMX, performance e rotina editável em dias anteriores). Escopo fechado: 1 conta CPF (`PLUGGY_ITEM_ID` + `IMPORT_CONTA`), botão **"Atualizar agora"** chamando a Pluggy direto do app, rotina automática 2x/dia no GitHub Actions e remoção do código do Efí preservando `Origem.EFI` no modelo e o histórico no banco (G3).

**Mudou:**
- Restaurados do histórico (`ebc3d7d~1`): `financas/pluggy_api.py`, `financas/importacao_pluggy.py`, `financas/management/commands/importar_pluggy.py`, `financas/test_pluggy_api.py`, `financas/test_importacao_pluggy.py` e `.github/workflows/importar-pluggy.yml`.
- `financas/views.py`, `financas/urls.py` e `templates/inicio.html`: restaurado `POST /tarefas/importar-pluggy/` (`importar_pluggy_tarefa`, autenticado por `X-Import-Token`) e trocado o botão **"Atualizar agora"** para `POST /atualizar-pluggy/` (`atualizar_pluggy`), rodando `importar_pluggy` direto do app (últimos 7 dias, sem precisar de `GITHUB_TOKEN`).
- `financas/rotina.py`: `USUARIOS_TECNICOS` voltou a importar `USUARIO_TECNICO` de `importacao_pluggy`, mantendo `"Efí"` e `"Inter"` excluídos do seletor de perfis.
- `financas/tests.py` e `financas/test_atualizar_pluggy.py`: restaurada `ImportarPluggyTarefaTests` e criados 4 testes para o botão `atualizar_pluggy` (login, `IMPORT_CONTA` ausente, sucesso e erro).
- Removidos: `financas/efi_api.py`, `financas/importacao_efi.py`, `financas/management/commands/importar_efi.py`, `scripts/efi_coletor.py`, `.github/workflows/importar-efi.yml`, `financas/test_atualizar_efi.py`, `financas/test_coletor_efi.py` e `financas/test_importacao_efi.py`. `Movimento.Origem.EFI` e a migration `0010` permanecem intactos para preservar o histórico no banco (G3).
- Documentação atualizada: `.env.example`, `AGENTS.md`, `PENDENCIAS.md`, `docs-dev/guias/OPERACAO.md` e `docs-dev/a-codar/03-deploy-pythonanywhere.md`.

**Testes:** 426 testes, todos verdes (linha de base antes da troca: 453; saíram os testes do Efí e voltaram os da Pluggy + os 4 novos do `atualizar_pluggy`).

**Falta conferir na vila:** preencher `PLUGGY_CLIENT_ID`, `PLUGGY_CLIENT_SECRET`, `PLUGGY_ITEM_ID` e `IMPORT_CONTA` no `.env` (local e PythonAnywhere), rodar `importar_pluggy --dry-run` no PC e testar o botão **"Atualizar agora"** no Início após o deploy.

## 2026-12-02 — Navegação com HTMX (hx-boost), feedback imediato no celular e cache mensal

**Pedido do dono:** ao trocar de aba no menu pelo celular em produção, a navegação ainda parecia meio lenta; aplicar a Etapa 1 (HTMX `hx-boost`, feedback imediato de toque e cache mensal em memória).

**Mudou:**
- `financas/static/financas/htmx.min.js`: adicionado HTMX 2.0.4 self-hosted (sem CDN externo).
- `financas/static/financas/navegacao.js` e `templates/base.html`: ativado `hx-boost="true"` no `<body>` das telas autenticadas (com `hx-boost="false"` nos formulários de logout) e movido o listener de clique fora dos `<details>` para o `<head>` para não duplicar entre trocas. Ao tocar no menu (`htmx:beforeRequest`), a aba tocada já fica destacada como ativa, os menus suspensos fecham e uma barrinha discreta de carregamento aparece no topo (`html.carregando`).
- `financas/static/financas/navegacao.css`: adicionado `touch-action: manipulation`, estado `:active` imediato nos itens da navegação e no FAB, e a `.barra-carregando` (2px, cor sólida `var(--verde)`, animada só com `transform` e `opacity`, sem gradiente/sombra conforme `DESIGN.md`).
- `financas/gastos_fixos.py`, `financas/destinacoes.py` e `financas/apps.py`: cache em memória por competência para `garantir_previstos_do_mes` e `garantir_planos_do_mes` (gravado via `transaction.on_commit`), invalidado automaticamente pelos signals `post_save`/`post_delete` de `GastoFixo`, `EntradaFixa`, `Previsto`, `Destinacao`, `PlanoDestinacao` e `Categoria`.
- `financas/test_navegacao.py`: 5 testes novos (`HtmxNavegacaoTests` e `CacheGeracaoMensalTests`) cobrindo `hx-boost`, logout sem boost, arquivos estáticos/CSS de feedback e 0 queries na segunda chamada mensal + invalidação automática.

**Testes:** 453 testes, todos verdes (linha de base: 448 + 5 novos).

**Falta conferir na vila:** após o deploy no PythonAnywhere (lembrando de rodar `collectstatic` por causa de `htmx.min.js`, `navegacao.js` e `navegacao.css`), testar a troca de abas no celular e conferir se o toque responde na hora e se a navegação ficou mais fluida.

## 2026-12-01 — Rotina editável em dias anteriores e otimização de performance

**Pedidos do dono:**
1. Poder marcar e desmarcar tarefas da rotina em dias anteriores (quando fez mas esqueceu de marcar).
2. Exibir "Vinícius" em vez de "viniciusapps" na seção de rotinas.
3. Otimizar a performance da navegação.

**Mudou:**
- `financas/views.py` e `templates/rotina.html`: o detalhe do dia no calendário do histórico (`#detalhe-dia`) ganhou o mesmo checkbox interativo da lista de hoje, enviando `dia=AAAA-MM-DD`. `concluir_tarefa` e `desfazer_conclusao_tarefa` passaram a aceitar o `dia` opcional no POST (recusando data futura ou inválida), mantêm o detalhe aberto na volta e exibem a data na mensagem quando não é hoje.
- `financas/gastos_fixos.py` e `financas/destinacoes.py`: `garantir_previstos_do_mes` e `garantir_planos_do_mes` deixaram de fazer `get_or_create` dentro de um loop (N+1 a cada abertura do Início e do Mês) e agora consultam só o que falta via `exclude(...)` + `bulk_create(ignore_conflicts=True)`.
- `financas/views.py`, `financas/destinacoes.py`, `financas/models.py` e `financas/rotina.py`:
  - Filtros mensais de `Movimento` trocados de `data__year`/`data__month` para faixa `data__gte`/`data__lt`, liberando os índices de data no SQLite.
  - Queries de `Previsto` consolidadas em um único `aggregate` no Início e no Mês; `lancamentos` soma `total_despesas` em memória sem segunda query; `contas` pré-calcula os saldos em 1 query (eliminando N+1); `rotina` reaproveita as tarefas já carregadas no calendário e no detalhe.
- `config/settings.py` e `templates/base.html`: ativado `GZipMiddleware` (compressão de HTML na rede), adicionado `?v=2026-12-01a` em `destinacoes.css` e `speculationrules` com `prefetch` moderado nos links de navegação (`.navegacao a`, `.mes-controle a`, `.seletor-perfil a`).
- `financas/test_historico_rotina.py`: 5 testes novos (`AlterarDiaAnteriorTests`) cobrindo checkbox no detalhe, concluir e desmarcar dia anterior, recusa de dia futuro/inválido e preservação do perfil visto.

**Sobre o nome "Vinícius" na Rotina:** `_nome_de_perfil` já usa `usuario.get_full_name() or usuario.get_username()`. Aparece `viniciusapps` porque o campo `first_name` do usuário está vazio no banco; basta preencher "Primeiro nome" = `Vinícius` no `/admin/` (ou via comando no banco, aguardando o "pode" do dono — G3).

**Testes:** 448 testes, todos verdes (linha de base: 443 + 5 novos).

**Falta conferir na vila:** tocar num dia anterior do calendário da Rotina, marcar/desmarcar uma tarefa e conferir a velocidade de navegação no celular.

## 2026-12-01 — Limpeza de pendências defasadas

**Decisão do dono:** encerrar todas as pendências abertas no `PENDENCIAS.md` por estarem defasadas.

**Encerradas:**
- **P3-13** e **P3-16** (conferências visuais no celular da Rotina, direção C e UX F1–F6).
- **P4-8** (generalizar `GastoFixo` e `EntradaFixa`) e **P4-9** (self-host da fonte Fraunces).
- Atualizadas as linhas de Rotina e UI/UX na tabela de estado do `PENDENCIAS.md` para remover referências antigas a esses IDs.

## 2026-11-29 — Menus do topo fecham ao clicar fora

**Pedido do dono:** abrir o menu e clicar fora não o fechava; tem que fechar no celular e no
computador.

**Causa:** os menus são `<details>` nativos, e o navegador só os fecha pelo próprio summary; não
existe fechamento por clique fora no HTML puro.

**Mudou:**
- `templates/base.html`: um script no fim do `<body>` escuta o clique no documento e fecha os
  `details` abertos de `.ajustes`, `.mais` e `.adicionar-menu` (o "+ Adicionar" do Mês) quando o
  alvo está fora do menu. Clicar no summary do próprio menu continua alternando pelo comportamento
  nativo, e os demais `details` da tela (formulários e expansores) não foram tocados.
- `financas/test_navegacao.py`: teste novo (`MenuSuspensoTests`) confere que o script entregue cobre
  os três menus e fecha o `details`.

**Testes:** a suíte inteira fechou em **439 testes, todos verdes** (o teste novo desta entrega
entra nessa contagem).

**Falta conferir na vila:** abrir Ajustes e "Mais" no celular e no computador, clicar fora e
confirmar que fecham (P3-16).

## 2026-11-29 — Celular: Relatório do "Mais" sem ícone

**Pedido do dono:** no celular o Relatório está sempre nos três pontinhos, então o ícone não faz
sentido.

**Mudou:**
- `templates/base.html`: o link "Relatório" do menu "Mais" ficou só texto, e o símbolo
  `i-relatorio` do sprite foi removido (não era usado em mais lugar nenhum).
- `financas/test_navegacao.py`: o teste do celular passou a conferir o link do "Mais" sem o ícone
  e a ausência do símbolo.
- `AGENTS.md`: o estado do Relatório no "Mais" ficou sem ícone.
- `PENDENCIAS.md`: a P3-16 deixou de pedir a conferência do ícone.

**Testes:** a suíte inteira fechou em **423 testes, todos verdes** (a outra sessão removeu os
testes da Pluggy no mesmo dia, no commit `ebc3d7d`; a contagem de 490 é anterior a isso).

**Falta conferir na vila:** abrir o "Mais" no celular e confirmar "Relatório" sem ícone (P3-16).

## 2026-11-29 — Correção: a Kethlen voltou ao seletor de perfis

**Sintoma:** a aba Rotina mostrava só "Minhas"; a rotina da Kethlen sumiu do seletor.

**Causa:** a `perfis_reais()` da rotina compartilhada (29/11) usava "tem senha utilizável" como
critério de pessoa real. A conta da Kethlen (id 2) foi criada ativa, mas ainda está sem senha
(P3-9), então caía no mesmo filtro do usuário técnico da importação.

**Correção:** `perfis_reais()` agora exclui os usernames técnicos conhecidos (`Efí`, `Pluggy` e o
legado `Inter`, com os dois primeiros vindos das constantes dos importadores) e lista todo usuário
ativo. A senha não decide mais quem é pessoa. Teste novo: conta ativa sem senha aparece no seletor
e abre a rotina dela.

**Testes:** 82 verdes na rotina (81 + 1); a suíte global segue a da outra sessão.

**Falta conferir na vila:** abrir a Rotina e confirmar "Kethlen" no seletor (P3-13).

## 2026-11-29 — Rotina compartilhada: só perfis reais e escrita dos dois lados

**Pedido do dono:** a aba Rotina estava trazendo usuários de serviço (como o Efí) e deveria trazer
só pessoas reais; além disso, poder criar rotina para a Kethlen e ela para ele, não apenas ver.

**Decisão do dono (29/11):** na rotina do outro perfil fica permitido criar, editar, excluir e
marcar o check — a rotina inteira é gerenciável dos dois lados.

**Mudou:**
- `financas/rotina.py`: `perfis_reais()` exclui os usernames técnicos dos importadores (Efí,
  Pluggy e o antigo Inter) e lista os demais perfis ativos. O critério não usa a senha porque a
  conta real da Kethlen está ativa e ainda sem senha (P3-9), e ela precisa aparecer.
- `financas/views.py`: o seletor e `?perfil=` só aceitam perfil real (o resto responde 404); a
  criação grava o `dono` no perfil visto; concluir, desfazer, editar e excluir valem para tarefa de
  qualquer perfil real e voltam para a rotina do dono dela. O modo somente leitura saiu.
- `templates/rotina.html`: formulário, check e Editar aparecem também na rotina do outro; o aviso
  agora diz "Você está na rotina de <nome>."; a aba ativa segue o perfil visto.
- `templates/editar_tarefa.html`: o "Voltar para a rotina" leva à rotina do dono da tarefa.
- `app.css`: CSS morto do `check-leitura` removido; `base.html` vai a `app.css?v=2026-11-29c`.
- `financas/test_rotina.py`: os testes de somente leitura e dos 404 nas ações do outro viraram
  testes de criação, check, edição e exclusão do outro perfil; 4 testes novos de perfil real,
  entre eles o que mantém a pessoa sem senha utilizável (a Kethlen) no seletor.
- `financas/test_dias_da_tarefa.py`: o "Outros dias" do outro perfil agora tem o Editar.

**Testes:** a rotina tem 82 verdes (24 dos dias + 26 do histórico + 31 da lista/check + 1 da
Kethlen sem senha). A suíte inteira fechou em **490 testes, todos verdes**; as 5 falhas antigas de
`test_importacao_efi` foram resolvidas pela outra sessão durante a rodada, e nenhuma falha nova
apareceu.

**Falta conferir na vila:** criar tarefa, marcar o check e editar na rotina do outro perfil no
celular (P3-13); aplicar a 0011 no servidor (P2-31).

## 2026-11-29 — Rotina: dias da semana por tarefa e seção "Outros dias"

**Pedido do dono:** ao criar a tarefa, escolher os dias em que ela deve ser executada (ex.: segunda
a sexta); fora desses dias ela não é pendência e o dia não fica vermelho no calendário.

**Decisão do dono (29/11):** a lista de hoje mostra só as tarefas do dia; as de outros dias ficam
na seção recolhida **"Outros dias"**, com os dias e o Editar, para uma tarefa de segunda não sumir
no fim de semana sem porta de edição.

**Mudou:**
- `Tarefa.dias_semana` (migration 0011, aplicada no PC em 29/11): dias ISO sem separador, default
  "0123456" para as tarefas antigas; `dias`, `dias_rotulo` e `acontece_em(dia)`, com validação de
  pelo menos um dia.
- `TarefaForm`: checkboxes de segunda a domingo, dias marcados na edição e "Escolha pelo menos um
  dia." quando vazio.
- `templates/_campo_dias_semana.html` (novo), incluído em `rotina.html` e `editar_tarefa.html`:
  chips de 44px, checkbox nativo e o marcado tingido; erro ligado por `aria-describedby`.
- `financas/views.py`: a lista de hoje só tem as tarefas que valem hoje; `outras_tarefas` alimenta
  a seção "Outros dias"; o resumo "X de Y" conta só as de hoje e o vazio diz "Nenhuma tarefa para
  hoje".
- `financas/rotina.py`: o calendário e o detalhe só contam as tarefas cujo dia da semana está
  marcado; o dia fora da tarefa fica sem-tarefas, sem link e não fica vermelho.
- `app.css`: `.campo-dias-semana` e `.outros-dias`, nos tokens da direção C; `DESIGN.md` registra a
  peça e `base.html` vai a `app.css?v=2026-11-29b`.
- `financas/test_dias_da_tarefa.py` (novo): 24 testes de modelo, formulário, lista, seção,
  calendário e detalhe; 2 testes de `test_rotina.py` atualizados para enviar os dias.

**Limite conhecido:** mudar os dias de uma tarefa recalcula o calendário dos dias passados; não há
retrato congelado por dia.

**Testes:** 24 novos, todos verdes; a rotina tem 81 verdes no estado atual (24 dos dias da tarefa,
26 do histórico e 31 da lista/check, 3 dos quais a outra sessão somou). A suíte global, medida em
486, teve 5 falhas em `test_importacao_efi`, da integração Efí em andamento em outra sessão, sem
relação com a rotina; registrado aqui e não piorado.

**Falta conferir na vila:** aplicar a 0011 no servidor (P2-31) e conferir no celular os chips de
dias, a seção "Outros dias" e o calendário sem os dias fora da tarefa (P3-13).

## 2026-11-30 — Pix recebido entra na categoria "Pix recebidos" e análise dos enviados

**Pedido do dono:** os Pix recebidos chegam sem dado nenhum; usar a categoria "Pix recebidos" que
ele criou, e explicar por que os enviados trazem o favorecido.

**Análise (documentação oficial):** o enviado vem de `GET /v2/gn/pix/enviados`, endpoint do próprio
Efí, que guarda o `favorecido` (nome, CPF, banco) porque foi o Efí quem iniciou o pagamento. O
recebido vem de `GET /v2/pix`, o dado do Pix/BACEN, que traz `endToEndId`, `txid`, `valor`, `chave`,
`horario`, `infoPagador` opcional e o código do banco do pagador; **nome e documento do pagador não
fazem parte do recebido**. Não é o QR code: o QR carrega o recebedor (o dono); quem pagou não vai na
liquidação. O payload real de 29/11 veio sem `infoPagador`, `txid` nem `pagador`.

**Mudou:**
- `financas/importacao_efi.py`: Pix recebido usa a categoria ativa de receita cujo nome começa com
  "Pix recebid" ("Pix recebido" ou "Pix recebidos") quando ela existe; sem ela, valem as regras por
  descrição e o `Não categorizado`. O enviado não usa essa categoria.
- 2 testes novos.

**Testes:** 2 novos; a suíte inteira está em **443 OK**.

**Falta conferir na vila:** os dois recebidos que já estão no banco (400,00 e 121,33) não são
recategorizados sozinhos; ajustar na tela de detalhe. As próximas entradas já vêm categorizadas.

## 2026-11-29 — Lançamento importado ganha categoria e descrição do dono

**Pedido do dono:** o Pix que entrou no Efí aparece como "Não categorizado" e a lista não diz nada
útil; refinar a tela de Lançamentos.

**Diagnóstico:** o payload real do `GET /v2/pix` trouxe só `endToEndId`, `valor`, `chave` e
`horario`. Sem `infoPagador` e sem o nome do pagador (a `chave` é a de recebimento, do próprio
dono), a API do Efí não entrega quem mandou; não há como descrever automaticamente.

**Mudou:**
- `financas/importacao_efi.py`: Pix recebido sem pagador vira "Pix recebido", enviado sem
  favorecido vira "Pix enviado" e a devolução vira "Devolução de Pix".
- `financas/forms.py` (`MovimentoCategorizacaoForm`) e `financas/views.py`
  (`categorizar_movimento`): o lançamento importado e ativo ganha categoria (só do tipo dele) e
  descrição; valor, data e conta continuam sendo do banco. O manual segue na edição completa.
- `templates/detalhe_movimento.html`: o formulário na tela de detalhe, com o motivo atualizado
  ("valor e data são do banco; ajuste a categoria e a descrição").
- `financas/urls.py`: rota `lancamentos/<pk>/categorizar/`.
- 8 testes novos (6 em `financas/test_categorizar.py` e 2 de descrição padrão no importador); 1
  teste do texto antigo atualizado.

**Ajuste de exibição (30/11):** na lista, a categoria só aparece na linha de baixo quando há
descrição; sem descrição, o título é a categoria e a meta mostra só "Lançado por". 2 testes novos.

**Pesquisa (30/11):** a consulta individual `GET /v2/pix/:e2eId` também não traz nome nem documento
do pagador. O **extrato de conciliação** aceita `dadosAdicionais` com `"nome"` para Pix recebido,
mas é um CSV por dia, com espera e colunas não documentadas; fica como caminho futuro (documento 04,
seção 12).

**Testes:** 10 novos; a suíte inteira está em **441 OK**.

**Falta conferir na vila:** abrir o Pix de 121,33 em Lançamentos, escolher a categoria e escrever a
descrição; e conferir no celular (P3-16).

## 2026-11-29 — Botão "Atualizar agora", saldo só com contas ativas e agendamento fora

**Pedido do dono:** trocar a atualização automática de 30 em 30 minutos por um botão no app, e
somar no saldo somente as contas ativas.

**Mudou:**
- `financas/views.py` (`atualizar_efi`, `inicio`): o botão pede ao GitHub para rodar o workflow do
  coletor (token em `GITHUB_TOKEN`, permissão só de Actions neste repositório); o saldo do Início
  passou a somar só `Conta.ativa=True`, no saldo inicial e nos movimentos.
- `financas/urls.py` e `templates/inicio.html`: rota `atualizar-efi/` e o botão "Atualizar agora"
  na seção do saldo, com o aviso de que os lançamentos chegam em até um minuto.
- `.github/workflows/importar-efi.yml`: o `schedule` saiu; a coleta roda pelo botão ou à mão.
- `.env.example`: `GITHUB_TOKEN`.
- 7 testes novos (5 do botão em `financas/test_atualizar_efi.py` e 2 do saldo em
  `financas/test_inicio.py`).

**Testes:** 7 novos; a suíte inteira está em **430 OK**.

**Falta conferir na vila:** criar o token fino do GitHub e colocá-lo no `.env` do servidor;
publicar e fazer o Reload. O saldo da conta antiga (desativada) sai do total.

## 2026-11-29 — Fase 5: Pluggy removida e coleta do Efí ativa no servidor

**Pedido do dono:** seguir com a remoção definitiva, para usar o app sem os valores atrasados da
Pluggy.

**Mudou:**
- Apagados `financas/pluggy_api.py`, `importacao_pluggy.py`, `importar_pluggy`, os dois arquivos de
  teste da Pluggy e `.github/workflows/importar-pluggy.yml`; removidos o endpoint
  `/tarefas/importar-pluggy/` e a rota. As regras por descrição migraram para `importacao_efi.py`;
  `rotina.py` mantém "Pluggy" e "Inter" como usernames históricos fora do seletor de perfis.
- `Origem.PLUGGY` fica no modelo; os movimentos importados pela Pluggy não foram tocados (G3).
- `.env.example` sem as variáveis da Pluggy; `docs-dev/guias/OPERACAO.md` e o guia de deploy
  atualizados para a coleta do Efí.

**Corte no servidor (29/11):** deploy da `main`, migrations 0007 a 0011, conta `efi_bank` com
0,00, `EFI_CONTA` e `EFI_DATA_CORTE` no `.env` do servidor; o workflow manual importou 1 Pix. O
dono conferiu o saldo de 121,33 no app.

**Abertura:** o agendamento do GitHub não disparou nenhuma execução automática em 7 horas; a
coleta por `workflow_dispatch` funciona (P2-32).

**Testes:** os testes da Pluggy saíram; a suíte inteira está em **423 OK**.

## 2026-11-29 — Corte do Efí: data mínima de importação e credencial de produção

**Pedido do dono:** "pode" para a migration 0010 e para o corte, com o saldo de 121,33.

**Mudou:**
- `EFI_DATA_CORTE`: o importador pula o que é anterior à data do corte. Sem isso, a rotina de 7
  dias reimportaria os dias anteriores ao corte, que já estão no saldo inicial, e o saldo dobraria.
- `importacao_efi.data_de_corte()` e o parâmetro `data_corte` em `importar_pix`; o comando
  `importar_efi` e o endpoint leem a variável; `.env.example` atualizada.
- 9 testes novos (Pix e enviado antes do corte, devolução depois do corte, data inválida, endpoint
  e comando com corte).
- Migration 0010 aplicada no banco do PC.
- Certificado de produção movido para `~/.config/efi/` e convertido para PEM; secret
  `EFI_CERT_P12_BASE64` trocado pelo `.p12` de produção; workflow em `EFI_AMBIENTE: producao`.

**Testes:** 9 novos; os módulos da Efí somam 89 verdes e a suíte inteira está em **486 OK**.

**Ensaio do corte no PC (29/11):** token de produção OK; hoje havia 1 Pix recebido e nenhum
enviado; o dry-run apontou 1 a criar; a importação real criou 1; a segunda execução criou 0 e pulou
1 (já importado). O saldo inicial da conta é 0,00, porque o saldo da conta era o próprio Pix, então
o saldo do app deve fechar em 121,33.

**Isolamento dos testes (29/11):** com o `.env` já apontando para o corte, os testes do comando e do
endpoint passaram a ler `EFI_DATA_CORTE` e pularam os dados inventados de 26/11 (5 falhas). A base
dos testes da Efí agora limpa a variável, e os 89 testes dos dois módulos voltaram a passar; a suíte
inteira está em 486 OK.

**Conferido na vila pelo usuário em 29/11:** o saldo da conta `efi_bank` ficou em 121,33 no app,
igual ao Efí. O corte real foi feito no servidor no mesmo dia.

**Publicação (29/11):** commit `d8aaf31` na `main` e a branch `refatoracao/integracao-efi-bank`
publicada; nada de segredo entrou no repositório.

**Próximo:** corte no servidor: puxar a `main` no PythonAnywhere, aplicar as migrations, criar a
conta `efi_bank` no admin de lá, definir `EFI_CONTA` e `EFI_DATA_CORTE` no `.env` do servidor e
disparar o coletor.

## 2026-11-29 — Credencial de homologação do Efí validada

**Pedido do dono:** colocar o certificado HML no lugar certo, cadastrar os secrets e preencher o
`.env`.

**Mudou:**
- Certificado `homologacao-969116-financas-HML.p12` movido de Downloads para `~/.config/efi/`,
  convertido para PEM (não tem senha) e com permissão `600` nos dois arquivos.
- `.env` local com `EFI_CLIENT_ID`, `EFI_CLIENT_SECRET`, `EFI_CERTIFICADO` e
  `EFI_AMBIENTE=homologacao`; nenhum valor de segredo passou pelo chat.
- GitHub: secrets `EFI_CERT_P12_BASE64`, `EFI_CLIENT_ID` e `EFI_CLIENT_SECRET` cadastrados (o
  `IMPORT_TOKEN` já existia).
- A conta de destino no app chama-se **`efi_bank`** (criada pelo dono, marcada como padrão, com a
  Itaú desativada).

**Verificação:** `POST /oauth/token` de homologação respondeu; saldo, Pix recebidos e Pix enviados
responderam (0 na janela de 7 dias); `importar_efi --conta efi_bank --dry-run` leu a janela e não
gravou nada. Nenhum segredo foi impresso.

**Falta conferir na vila:** trocar `EFI_CONTA` no `.env` de `Efí` para `efi_bank` (o endpoint usa
esse valor). Nada de tela.

**Próximo:** a Fase 3 completa depende de um Pix de teste na homologação ou do corte; a Fase 4 é o
corte.

## 2026-11-29 — Integração Efí, Fase 2: coletor no GitHub Actions e endpoint

**Pedido do dono:** seguimento do plano aprovado, depois de recuperar o admin local e criar a
conta "Efí".

**Mudou:**
- `financas/views.py` + `financas/urls.py`: `POST /tarefas/importar-efi/` com `X-Import-Token`
  (o mesmo `IMPORT_TOKEN`), conta de destino em `EFI_CONTA`, corpo
  `{"recebidos": [...], "enviados": [...]}` e resposta `{ok, criados, pulados, erros}`.
- `scripts/efi_coletor.py` (novo): lê o Efí dia a dia na janela de `EFI_JANELA_DIAS` (padrão 7)
  com o cliente da Fase 1 e POSTa no app; sai com 1 se o app recusar ou se algum Pix for recusado.
  O log do runner leva só contagens, porque o repositório é público.
- `.github/workflows/importar-efi.yml` (novo): a cada 30 minutos e sob demanda; monta o PEM a
  partir de `EFI_CERT_P12_BASE64` (e `EFI_CERT_SENHA`, se houver) e usa
  `EFI_AMBIENTE=homologacao` até o corte. O schedule só dispara a partir da branch padrão
  (`main`); até lá, roda por `workflow_dispatch`.
- `financas/test_importacao_efi.py`: 10 testes do endpoint.
- `financas/test_coletor_efi.py` (novo): 12 testes de janela, coleta, envio e saída do script.
- `.env.example`: `EFI_CONTA`, `APP_URL` e `EFI_JANELA_DIAS`.

**Testes:** 22 novos; os dois módulos da Efí somam 80 verdes e a suíte inteira está em **451 OK**.

**Falta conferir na vila:** nada de tela. A coleta real depende das credenciais (P2-26) e de
`EFI_CONTA` no `.env` do servidor (P2-30).

**Próximo:** Fase 3 (homologação ponta a ponta, quando as credenciais chegarem).

## 2026-11-28 — Integração Efí, Fase 1: cliente, importador, comando e migration

**Pedido do dono:** "VAI", depois de responder as conferências e decisões da conta Efí.

**Decisões do dono (registradas em `04-integracao-efi-bank.md`, seção 11):** conta MEI com menu
API; o dono e a esposa acessam a mesma conta; a API é usada só para ler (nenhum envio); uma chave
Pix aleatória; arquitetura A (GitHub Actions, dado pode transitar pelo runner em memória);
histórico da Pluggy fica; conta nova "Efí" no corte e contas antigas não são apagadas. Tarifas
conferidas: recebido de mesma titularidade é grátis, de outra são 30 por mês e 1,19% depois;
envio via API é tarifado, mas não usamos.

**Mudou:**
- `financas/efi_api.py` (novo): OAuth `client_credentials` com Basic Auth e certificado (mTLS) em
  toda chamada, saldo, Pix recebidos e enviados. Certificado só em PEM (`.p12` recusado com o
  comando de conversão); ambiente padrão homologação.
- `financas/importacao_efi.py` (novo): `endToEndId` como `id_externo`, recebido vira receita,
  enviado `REALIZADO` vira despesa, devolução `DEVOLVIDO` vira despesa com o `rtrId`, data no fuso
  de São Paulo, usuário técnico `Efí`, categoria `Não categorizado` com as regras por descrição
  que já existiam.
- `financas/management/commands/importar_efi.py` (novo): `--conta`, `--desde`, `--ate`,
  `--dry-run` e `--conferir-saldo`; consulta dia a dia porque a doc não informa o parâmetro de
  página.
- `financas/models.py`: `Movimento.Origem.EFI`; migration `0010_alter_movimento_origem` escrita à
  mão, ainda não aplicada (P2-29).
- `financas/test_importacao_efi.py` (novo, 58 testes): mapeamento, fuso, status, devolução,
  idempotência, dry-run, cliente com sessão falsa e comando com dublê.
- `.env.example`: variáveis da Efí (nomes, sem valor).

**Testes:** 58 novos; suíte inteira em **404 OK** (a F2 da outra sessão entrou no meio; nada dela
foi revertido).

**Falta conferir na vila:** nada de tela. A verificação real da chamada (Fase 3) espera as
credenciais de homologação (P2-26) e a migration 0010 no PC (P2-29).

**Próximo:** Fase 2 (coletor no GitHub Actions e endpoint `POST /tarefas/importar-efi/`).

## 2026-11-29 — Correção do celular: Relatório fora da barra e FAB abaixo do "Mais"

**Pedido do dono:** pelas imagens, no celular o Relatório aparecia na barra sem ícone e duplicado
no "Mais", e o "+ Lançar" cobria as opções do "Mais".

**Causa:** o `.topo` é sticky com `z-index: 10` e cria a pilha da barra/menu; o FAB estava com
`z-index: 15`, fora dessa pilha, então cobria o menu. O Relatório do topo é um `nav-completo` (link
de desktop) e, no CSS carregado pelo aparelho, o corte do celular não estava valendo; a barra
ficava com seis itens e o "Mais" repetia o link.

**Corrigido:**
- `navegacao.css`: `.navegacao .nav-completo { display: none; }` no corte de 719px; o Relatório
  fica só no "Mais", com o ícone `i-relatorio`.
- `navegacao.css`: o FAB desceu de `z-index: 15` para **5**, abaixo da pilha do topo (10), da
  barra (20) e do menu (30); o "Mais" aberto cobre o botão.
- `base.html`: `app.css` e `navegacao.css` em `?v=2026-11-29a`, para o PWA não servir o CSS antigo
  em cache.
- `test_navegacao.py`: 2 testes de regressão (Relatório só no "Mais" com ícone e FAB abaixo do
  topo).

**Revisão do celular:** a barra volta a cinco destinos (Início, Lançamentos, Mês, Rotina, Mais); o
Relatório, Categorias, Contas e Sair ficam no "Mais"; o Ajustes é só do desktop; os formulários
seguem atrás dos "+"; o calendário mantém as cores novas.

**Testes:** **453 OK** (451 + 2). A sessão da Efí segue em paralelo; nada dela foi revertido (G21).

**Falta conferir na vila:** recarregar o app no celular (o CSS mudou de versão) e conferir a barra
de cinco itens, o "Mais" com Relatório/ícone/Contas/Sair e o FAB sem cobrir o menu
(P3-13/P3-16).

## 2026-11-29 — F6: verificação final da reestruturação de UX

**Pedido do dono:** "pode fazer a f6".

**Verificado:**
- `manage.py check`: sem issues.
- Suíte completa: **451 OK** (a linha de base da F5 era 429; a sessão da Efí entrou com 80 testes
  no intervalo).
- Breakpoints: 360/375 (uma coluna, barra inferior), 680 (Lançamentos em duas colunas), 720 (topo),
  900 (Início em duas colunas), 1024 (Mês em duas colunas) e 1280; `body` com `overflow-x: clip`.
- PWA: `theme_color #1e3a28`, `background_color #f1eee6`, ícones 192/512; `app.css` em
  `?v=2026-11-28a`.
- Foco de teclado: o anel de 2px cobria `a`, `button`, `input`, `select` e `textarea`; a F6 incluiu
  `summary:focus-visible` (menus, "+ Adicionar", "+ Nova tarefa", "Adicionar descrição") e o teste
  de acessibilidade passou a cobrar o seletor.
- Correção de layout: o formulário de Lançamentos era escondido até 719px, mas a grade vira duas
  colunas em 680px; a faixa 680–719 ficava com uma coluna vazia. O corte do formulário foi para
  679px.
- `DESIGN.md` ganhou a seção 8 com os componentes da reestruturação (botão global, Início, Mês,
  Lançamentos, Ajustes/Contas, Rotina, breakpoints e foco).

**Não verificado pelo assistente:** a conferência visual e de toque no celular a 360/375px, que
fica com o dono em P3-13/P3-16. Nenhum dado real foi lido.

**Testes:** **451 OK**. A reestruturação F1 a F6 está concluída no código.

**Falta conferir na vila:** a conferência visual no celular (P3-13/P3-16), incluindo o calendário
da rotina, o "+ Lançar", o Ajustes/Mais e a Rotina.

## 2026-11-28 — F5 da reestruturação de UX: Contas, Ajustes e Rotina

**Pedido do dono:** "pode seguir para F5", com a recomendação da D-UX-6 (criar a tela de Contas).

**Mudou:**
- **Contas:** tela nova em `/contas/` (`financas/views.py`, `templates/contas.html`,
  `templates/editar_conta.html` e o parcial `_conta_form_campos.html`; `ContaForm` em
  `financas/forms.py`): listar, criar, editar e marcar a conta padrão; o saldo de hoje é calculado e
  o inicial aceita vírgula. "Tornar padrão" desmarca a outra; o formulário recusa padrão inativa.
  Os avisos de "sem conta padrão" em Lançamentos e Mês agora apontam para Contas, não para o admin.
- **Ajustes:** no desktop, Categorias, Contas e Sair viraram o menu **Ajustes** no topo (o link
  Categorias e o botão Sair soltos saíram); no celular, o "Mais" ganhou **Contas**. O CSS do menu
  está em `financas/static/financas/navegacao.css`.
- **Rotina:** o formulário "Nova tarefa" saiu do topo e ficou atrás de **"+ Nova tarefa"**, depois
  da lista; a lista vem primeiro (o calendário segue abaixo).
- **Início:** o primeiro passo do estado vazio agora leva a Contas e a Categorias.
- `financas/test_contas.py` (novo, 6 testes); o teste de navegação ganhou Contas; o teste de
  Categorias passou a cobrar o `aria-current` no summary do Ajustes.

**Relatório:** o subtítulo e a prévia no Início já tinham entrado na F1/F2; nada novo aqui.

**Testes:** **429 OK** (422 + 7: 6 de Contas + 1 de navegação). A sessão da Efí segue em paralelo;
nada dela foi revertido (G21).

**Falta conferir na vila:** no celular a 360/375px, o "Mais" com Contas, a tela de Contas (criar,
editar e tornar padrão) e o "+ Nova tarefa" na Rotina; no desktop, o menu Ajustes
(P3-16/P3-17).

**Próximo:** F6 (verificação final: 360/375/768/1280, teclado, contraste, PWA, `DESIGN.md` e o
checklist do G11).

## 2026-11-28 — Calendário da rotina: cores mais vivas

**Pedido do dono:** "preciso de cores mais vivas para compor o calendário da rotina, as cores estão
muito fracas".

**Mudou:** a escala de quatro níveis do calendário em `financas/static/financas/app.css`:
- nenhuma: fundo `#f4a08c`, borda `#c9604a`, texto `#4a160d`;
- parcial: fundo `#f2c14e`, borda `#b8861f`, texto `#43300a`;
- maioria: fundo `#a8d88f`, borda `#5f9e4a`, texto `#16351f`;
- todas: fundo `#1f7a4d`, borda `#145c39`, texto `#f8f6f0`.

A legenda usa os mesmos fundos; a fração perdeu a opacidade de 0,9; o `app.css` subiu para
`?v=2026-11-28a`. Contraste AA conferido: 7,26 / 7,51 / 8,24 / 4,92.

**Testes:** 63 de rotina/acessibilidade OK; a suíte completa fechou em 429 com a F5.

**Falta conferir na vila:** o calendário no celular a 360 e 375px (P3-13).

## 2026-11-28 — F4 da reestruturação de UX: o novo Lançamentos

**Pedido do dono:** "pode seguir", depois da F3.

**Mudou:**
- `templates/lancamentos.html`: a lista vem primeiro; o formulário só aparece com `?novo=1` no
  celular (no desktop, painel lateral). Os campos visíveis são **Valor, Categoria e Data**, e a
  descrição fica atrás de "Adicionar descrição". A linha inteira abre a edição/detalhe; as duas
  ações inline (Editar/Desfazer) saíram.
- `templates/detalhe_movimento.html` (novo): para o que não pode ser editado (importado, previsto
  pago ou lançamento desfeito), a tela explica o motivo e oferece o **Desfazer** quando existe.
- `templates/editar_movimento.html`: ganhou o Desfazer embaixo do formulário.
- `financas/views.py`: `mostrar_form` (`?novo=1`), total "Gasto realizado" filtrado por
  `categoria__entra_no_gasto` (D-UX-5, alinhado à home e ao Relatório) e a edição renderiza o
  detalhe em vez de redirecionar. Mensagens de importado passaram de "Inter" para "banco" (o Inter
  não é mais a fonte).
- `financas/static/financas/lancamentos.css` (novo): formulário escondido no celular, detalhes da
  descrição e linha clicável; o painel do desktop já era sticky no `app.css`.
- `templates/base.html`: o botão global aponta para `?novo=1#novo`.
- `financas/test_lancamentos.py` (novo, 8 testes); `test_navegacao.py`, `test_uso_diario.py` e
  `tests.py` atualizados para o novo alvo e o novo total.

**Testes:** **422 OK** (414 + 8 da F4). A sessão da Efí segue em paralelo; nada dela foi revertido
(G21).

**Falta conferir na vila:** no celular a 360/375px, a lista primeiro, o "+ Lançar" abrindo o
formulário de três campos, o detalhe de um importado/previsto pago e o Desfazer; no desktop, o
painel lateral (P3-16/P3-17).

**Próximo:** F5 (Relatório com subtítulo, Ajustes com Categorias/Contas/Sair e Rotina com lista
primeiro).

## 2026-11-28 — F3 da reestruturação de UX: o novo Mês

**Pedido do dono:** "pode seguir, tudo correto", depois da F2.

**Mudou:**
- `templates/previstos.html`: a tela passou a seguir a ordem **Entradas → Gastos fixos → Gastos
  variáveis → Livre no mês**. Os quatro cadastros saíram do scroll e ficaram atrás de um único
  **"+ Adicionar"**, que abre um formulário por vez por
  `?novo=fixo|variavel|entrada|avulso`. Os gastos fixos foram agrupados por urgência (Atrasadas,
  Esta semana, Mais tarde, Pagas). O rodapé fecha a conta com os mesmos números da home; o check
  "Pago" ganhou a ajuda "marcar como pago não lança o gasto" (D-UX-4).
- `templates/cadastros.html` (novo) e a view/rota `cadastros` (`/previstos/cadastros/`): a lista de
  gastos fixos e entradas fixas com editar/desativar saiu do corpo do Mês. O link "Gerenciar
  cadastros" fica no topo. Desativar a partir dela volta para ela (`voltar=cadastros`).
- `financas/views.py`: `form_aberto`, `grupos_despesa`, `entradas_planejadas_mes`,
  `compromissos_planejados_mes` e `livre`; a view `cadastros`; o desativar aceita `voltar`; as
  listas de cadastros saíram do contexto do Mês (o `total_fixos` do teste continua).
- `financas/static/financas/mes.css` (novo): menu do "+", grupos e o rodapé do livre; duas colunas
  no desktop a partir de 1024px.
- `templates/base.html`: carrega o `mes.css`.
- `financas/test_mes.py` (5 testes) e `financas/test_cadastros.py` (5 testes);
  `test_gastos_fixos.py` atualizado para o total do mês e o link para a tela de cadastros.

**Testes:** **414 OK** (404 + 10 da F3). A sessão da Efí segue em paralelo; nada dela foi
revertido (G21).

**Falta conferir na vila:** no celular a 360/375px, o "+ Adicionar" com as quatro escolhas, os
grupos por urgência, a tela de cadastros e o rodapé do livre; no desktop, as duas colunas
(P3-16/P3-17).

**Próximo:** F4 (Lançamentos: lista primeiro, "+ Lançar" abrindo o formulário de 3 campos e ações
na edição).

## 2026-11-28 — F2 da reestruturação de UX: o novo Início

**Pedido do dono:** "pode prosseguir", depois da F1.

**Mudou:**
- `templates/inicio.html`: a tela deixou de ter cinco blocos e nove números. Agora: saldo como
  herói; **"Livre no mês"** com a conta por extenso (entradas − gastos fixos − gastos variáveis);
  **"Falta pagar"** e **"Gasto realizado"** como duas linhas com link; prévia **"Para onde foi"**
  com as cinco maiores categorias (três no celular); no desktop, a lista das próximas cinco contas
  ao lado; cartão **"Primeiros passos"** quando não há dado. O bloco separado de gasto variável
  saiu.
- `financas/views.py` (`inicio`): contexto novo `top_categorias` (percentual sobre o gasto
  realizado), `proximas_contas` (cinco abertas por vencimento), `qtd_aberta` e `tem_dados`; o
  gasto passou a sair de uma consulta reaproveitada. Nenhum cálculo de negócio mudou.
- `financas/static/financas/inicio.css` (novo): grid de duas colunas no desktop, linhas de apoio,
  barras da prévia e estado vazio; sem filete colorido, gradiente ou sombra (G19).
- `templates/base.html`: carrega o `inicio.css`.
- `financas/test_inicio.py` (novo, 6 testes): conta do livre, cinco maiores categorias e
  percentual, próximas cinco contas, estado vazio e ausência do bloco separado.
- Testes de `TelaInicialTests` e `test_entrada_fixa` atualizados para a nova ordem e os novos
  rótulos; o teste do link do Relatório ganhou um lançamento para a prévia existir.

**Testes:** **404 OK**. A conta: 340 da F1 + 6 da F2 + 58 que a sessão da Efí adicionou em
paralelo (G21); nada da outra sessão foi revertido.

**Falta conferir na vila:** no celular a 360/375px, a nova ordem do Início, a prévia de três
categorias, as duas linhas e o cartão de primeiros passos; no desktop, a lista das próximas contas
ao lado (P3-16/P3-17).

**Próximo:** F3 (Mês: ordem entradas → gastos fixos → gastos variáveis → livre, um único "+" e
cadastros fora do scroll).

## 2026-11-28 — F1 da reestruturação de UX: linguagem, navegação e botão de lançar

**Pedido do dono:** "pode continuar de onde parou", depois das decisões D-UX-1 a D-UX-3 do
documento 06 (Rotina continua aba, nomes de 27/11 mantidos, saldo como herói).

**Mudou:**
- `templates/base.html` + `financas/static/financas/navegacao.css` (novo): botão flutuante
  **"+ Lançar"** em todas as telas autenticadas, de 48px, sem sombra, com `z-index` abaixo da
  barra inferior; aponta para `/lancamentos/#novo-lancamento`.
- `templates/lancamentos.html`: o formulário ganhou `id="novo-lancamento"` (alvo do botão).
- `templates/inicio.html`: "Gasto fixo" e "Gasto variável" sem os parênteses longos (as palavras
  "compromissos" e "destinações" ficam na nota), "Falta pagar" no lugar de "Gasto fixo em aberto",
  tag "resta" no bloco de gasto variável e o link **"Ver para onde foi →"** para o Relatório.
- `templates/previstos.html`: subtítulo "Plano do mês: entradas, gastos fixos e gastos variáveis."
  e as notas "(compromissos)" e "(destinações)".
- `templates/relatorio.html`: subtítulo "Para onde foi o dinheiro deste mês."
- `templates/editar_gasto_fixo.html` e `editar_entrada_fixa.html`: textos sem "previsto".
- `financas/views.py`: mensagens trocam "previsto" por "gasto fixo" ou "item"; nenhum cálculo,
  modelo, migration ou rota mudou.
- `financas/test_navegacao.py` (novo): 7 testes do botão global, dos subtítulos, dos rótulos do
  Início e do link para o Relatório.
- Testes que conferiam "Gasto fixo em aberto" e as mensagens antigas foram atualizados.

**Testes:** **340 OK** (333 + 7). Nenhum dado real foi lido.

**Falta conferir na vila:** no celular (360 e 375px), o botão "+ Lançar" acima da barra, o link
"Ver para onde foi" no Início e os subtítulos de Mês e Relatório (P3-16/P3-17).

**Próximo:** F2 (Início: herói, livre no mês, falta pagar, gasto realizado e prévia por
categoria).

## 2026-11-27 — Rotina: calendário do mês com o cumprimento de cada dia

**Pedido do dono:** "trazer mais funcionalidades à sessão de rotinas... poder ver o quanto estamos
cumprindo cada tarefa a cada dia, exibindo um calendário com cores... algo parecido com o que o
Daylio faz", para manter o histórico do cumprimento dos objetivos diários.

**Decisões fechadas com o dono (2026-11-27):** calendário **mensal agregado** (não grade por
tarefa); tocar no dia **abre o detalhe** com as tarefas concluídas e em aberto; **quatro níveis**
de cor (nenhuma, parcial, maioria, todas); o histórico mora **na própria aba Rotina**, abaixo da
lista, com setas de mês.

**Mudou:**
- `financas/rotina.py` (novo): `calendario_do_mes` monta as semanas de domingo a sábado e calcula,
  por dia, quantas tarefas que já existiam naquele dia (`Tarefa.criada_em` no fuso local) foram
  concluídas; `detalhe_do_dia` lista as tarefas daquele dia com o estado. Sem migration: o
  `ConclusaoTarefa` já guardava o histórico.
- `financas/views.py`: a view `rotina` aceita `?mes=AAAA-MM` e `?dia=AAAA-MM-DD` (o dia manda no
  mês; data inválida ou futura é ignorada), preserva `?perfil=` nos links e passa o calendário e o
  detalhe ao template.
- `templates/rotina.html`: calendário de sete colunas com número e fração "3/4" em cada dia,
  legenda de cinco estados, dia de hoje com contorno e o detalhe do dia abaixo. A cor não é o
  único sinal: a fração e o `aria-label` repetem o dado.
- `financas/static/financas/app.css`: peça `.calendario-rotina` com os quatro tons em tokens
  `--rotina-*` (contraste AA: 5,08 / 4,78 / 9,10 / 5,31), legenda, detalhe e destaque de
  hoje/selecionado; sem filete em aresta (G19). `docs-dev/guias/DESIGN.md` ganhou o princípio 9.
- `templates/base.html`: `app.css?v=2026-11-27a` para o PWA pegar o CSS novo.
- `financas/test_historico_rotina.py` (novo): 26 testes de níveis, fuso, escopo por perfil,
  navegação, detalhe, entradas inválidas e links.

**Limite conhecido:** excluir uma tarefa apaga o histórico dela (decisão já registrada em
`excluir_tarefa`), então o calendário dos dias passados é recalculado sem ela. O calendário não é
um retrato congelado do dia.

**Testes:** **333 OK** (307 + 26; linha de base rodada antes de mexer).

**Falta conferir na vila:** o calendário e o detalhe no celular, a 360 e 375px (P3-13).

## 2026-11-27 — Pesquisa de UX e plano de reestruturação (sem código)

**Pedido do dono:** "quero reestruturar todo o UX dessa aplicação, estou achando meio confuso de
utilizar... pesquise as principais soluções de gerenciamento de finanças do mercado e compare com
as telas do nosso app... montando um plano... pensando na interface desktop e mobile".

**Feito:** pesquisa de **20 apps** (10 internacionais e 10 brasileiros, com fontes), princípios de
UX (NN/g, Material 3, Apple HIG e Baymard) e auditoria dos 14 templates reais; plano em
`docs-dev/a-codar/06-reestruturacao-ux.md`, com comparação de mercado, diagnóstico de 12 problemas,
arquitetura proposta, glossário, wireframes, fases F0 a F6 e as decisões D-UX-1 a D-UX-6.
Nenhum código foi alterado.

**Decisões fechadas no mesmo dia (D-UX-1 a D-UX-3):** navegação com **Início, Lançamentos, Mês,
Rotina e Mais + "+ Lançar"** (o Relatório fica em "Mais", com prévia no Início); os nomes de 27/11
("gasto fixo" e "gasto variável") foram mantidos e serão uniformizados; o **saldo das contas**
continua como número herói do Início. D-UX-4 a D-UX-6 ficam para as fases F3, F4 e F5.

**Encaixe (G21):** o ajuste da tela Mês da sessão paralela de 27/11 (listagem primeiro e nomes
"gasto fixo/gasto variável") foi lido e incorporado; nada foi revertido. O plano parte dele e
aponta só o que continua faltando.

**Testes:** **307 OK** (linha de base rodada antes de escrever; nenhum código alterado).

**Falta conferir na vila:** o "pode" para começar a fase F1; o plano está em
`docs-dev/a-codar/06-reestruturacao-ux.md`.

## 2026-11-27 — Tela do Mês: listagem primeiro e nomenclatura gasto fixo/gasto variável

**Pedido do dono:** a tela estava confusa (clicar em Destinações abria um card enorme de cadastro
e a lista ficava embaixo); queria ênfase na listagem, botão simples para cadastrar e a
nomenclatura "gasto fixo (compromissos)" e "gasto variável (destinações)" para ficar entendível
para a esposa.

**Mudou:**
- `templates/previstos.html` reorganizado em três seções visíveis: **Gastos fixos**, **Gastos
  variáveis** e **Entradas**; cada uma mostra a lista primeiro e o cadastro atrás de um botão
  **"Adicionar ..."** recolhido (`details.form-novo`), que abre sozinho em caso de erro.
- **Gerenciar cadastros** recolhido no fim, com os cadastros de gasto fixo/entrada (editar e
  desativar); **Gasto fixo avulso** também recolhido.
- Entradas passaram a usar o check **"Recebido"** e o total **"A receber"**; a mensagem da ação
  muda para "Recebido" na receita.
- Início: **Gasto fixo (compromissos)**, **Gasto variável (destinações)**, **Gasto realizado** e
  **Gasto fixo em aberto**; o resumo de destinações virou **Gasto variável**.
- Mensagens e formulário: "Gasto variável" no cadastro/edição/remover/planejar; "Gasto fixo
  avulso" no previsto avulso; o texto de desativar diz que o previsto aberto será removido.
- No celular, o menu **Mais** ganhou o ícone de **Relatório** (`#i-relatorio` no sprite e o
  espaçamento em `.mais-menu a`, no `destinacoes.css`).
- `financas/static/financas/destinacoes.css`: `.secao-mes`, `.secao-cabecalho`, `.secao-titulo`,
  `.secao-nota`, `.secao-total` e `.form-novo` (títulos em serifa da direção C, cadastro
  recolhido). Não mexi no `app.css` da sessão de design (G21).
- Views: `previstos_despesa`/`previstos_receita`, `total_a_receber` e `qtd_a_receber`; o contexto
  `previstos` continua para os testes existentes.

**Testes:** **307 OK** (306 + 1 do "Recebido"/"A receber").

**Falta conferir na vila:** a 360/375px (P3-16) e a leitura da nova hierarquia; publicar no
servidor com a 0009 (P2-28).

## 2026-11-27 — Conversão dos 6 e remoção do fluxo "Virar destinação"

**Pedido do dono:** "transforma tudo que é pra ser destinação em destinação logo, e tira esse
botão de virar destinação, se eu quiser uma nova destinação eu crio, esse fluxo não deve
existir".

**Conversão (script único, em transação):** os 6 gastos fixos viraram **4 destinações**, porque
o modelo é uma destinação por categoria:
- **Moradia:** Cuidado da Pietra + limpeza casa.
- **Pets:** Ração Estrelinha + Ração Julieta.
- **Transporte:** Gasolina.
- **Saúde:** Terapia Kethlen.

O script criou a destinação (ou somou na já ativa da categoria), desativou o `GastoFixo`, apagou
o `Previsto` do mês corrente e atualizou o plano do mês. Meses passados ficaram. O Empréstimo
Cons. foi desativado; o previsto pago deste mês ficou no histórico. Nenhum valor foi impresso.

**Fluxo removido:** a view `virar_destinacao`, a rota, o template `virar_destinacao.html`, os
links em `previstos.html`/`editar_gasto_fixo.html` e os 3 testes do botão. Nova destinação é
criada pelo formulário **"Adicionar destinação"** na aba Mês; a ação **"Desativar"** do
compromisso continua.

**Testes:** **306 OK** (309 menos os 3 testes do fluxo removido).

**Falta conferir na vila:** conferir no celular (P3-16) e publicar no servidor com a 0009
(P2-28).

## 2026-11-27 — Migration 0009 aplicada no PC

**Pedido do dono:** "pode prosseguir com o plano".

**Feito:** `manage.py showmigrations` e `migrate` conferidos: a 0009 já estava aplicada no PC
(`[X]`) e o `migrate` não tinha nada a fazer. Nenhum dado financeiro foi lido ou alterado; as
tabelas `financas_destinacao` e `financas_planodestinacao` existem no banco local. O banco do
PC está em 0001–0009.

**Falta:** a conversão e a remoção do fluxo foram feitas no mesmo dia (entrada acima); falta
conferir no celular (P3-16) e publicar no servidor com a 0009 (P2-28).

## 2026-11-26 — Compromissos e destinações: a separação que faltava

**Pedido do dono:** "atualmente está misturado o que é gasto garantido (conta de internet,
120 por mês) com o que é destinação (Pietra, 400 por mês)... precisamos reestruturar"; depois
de pesquisar 9 apps, o dono fechou as decisões e pediu "pode seguir as recomendações e codar
tudo".

**Decisões (2026-11-26):** destinação = planejado mensal de uma categoria de despesa; cadastro
que repete, sem rollover; nomes "Compromissos" e "Destinações"; o compromisso continua com
vencimento e check "Pago", a destinação não tem data nem check. Plano em
`docs-dev/a-codar/05-compromissos-e-destinacoes.md`.

**O que mudou:**
- `financas/models.py`: `Destinacao` (categoria + valor mensal + ativa; uma ativa por
  categoria) e `PlanoDestinacao` (competência, valor, ativo; único por destinação/mês).
  Migration `0009_destinacao_planodestinacao_and_more` escrita, **não aplicada** no banco
  real (P2-28).
- `financas/destinacoes.py`: geração idempotente do plano do mês, atualização do mês corrente
  e `gastos_por_categoria()`, que soma os movimentos da categoria no mês **sem** os
  pagamentos de compromisso (`previsto__isnull=True`). Pagar em partes funciona; o número é
  planejado − gasto = resta.
- `financas/views.py` e `templates/previstos.html`: a aba "Previstos" virou **Mês** (a rota
  `previstos` ficou), com o bloco de destinações: planejado, gasto, resta, barra, "Remover do
  mês"/"Planejar este mês" e edição do cadastro.
- `templates/inicio.html` e `financas/views.py`: "Fixo do mês" virou **Planejado do mês**:
  entradas − compromissos − destinações = **Livre no mês**, mais o resumo das destinações. O
  `ignorado` (Pago) continua no planejado, porque o dinheiro foi resolvido.
- Ações novas: **Virar destinação** (confirmação, cria a destinação, desativa o gasto fixo e
  apaga o previsto do mês corrente; se estava pago, o movimento continua e passa a contar na
  destinação) e **Desativar** (desativa o gasto fixo e apaga o previsto aberto do mês).
- `templates/editar_destinacao.html`, `templates/virar_destinacao.html` e
  `financas/static/financas/destinacoes.css` (arquivo separado por causa da sessão de design
  C). O admin registra os dois modelos; `test_destinacoes.py` cobre modelo, geração, gasto
  parcial, formulário, tela, remover/planejar, conversão, desativação, início e login.

**Testes:** linha de base 288 OK; agora **309 testes OK** (21 novos de destinações + os
ajustes de `TelaInicialTests`, `TelaInicialFixoDoMesTests` e o rótulo "Mês" em
`test_acessibilidade.py`).

**Convivência com a sessão paralela (G21):** a sessão de design C reescrevia `app.css` e
`base.html` enquanto eu codava. Encaixei sem reverter: o CSS das destinações ficou em
`destinacoes.css`, o link entrou no `base.html` e o grid de quatro cartões respeita
`.fixo-grade-quatro`. A sessão de design adicionou os ícones e o layout dos cartões; os
templates de destinação não foram tocados por ela.

**Falta conferir na vila:** aplicar a 0009 no PC (G3), converter os 6 gastos fixos pela tela
(limpeza casa, Cuidado da Pietra, Terapia Kethlen, Gasolina, Ração Estrelinha e Ração
Julieta), desativar o Empréstimo Cons. e conferir a tela a 360/375px (P3-16).

## 2026-11-26 — Direção C: ícones removidos e CSS versionado

**Pedido do dono:** ao ver a tela inicial, perguntou "qual é o sentido dessas formas geométricas?".

**O que se descobriu:** o navegador do dono estava com o `app.css` da direção A em cache. Prova no
print: cartão único com divisórias, etiqueta com borda e o SVG no tamanho padrão (300×150,
preenchido de preto) porque o CSS em cache não tinha a regra do ícone. O `destinacoes.css` novo
carregava o grid de quatro colunas, o que misturou as duas versões.

**O que mudou:**
- `templates/base.html`: o link do `app.css` passou a ter versão (`?v=2026-11-26d`), então o
  navegador não reaproveita o CSS antigo; os quatro símbolos geométricos saíram do sprite.
- `templates/inicio.html`: os quatro `<svg>` dos cartões do planejado foram removidos, por decisão
  do dono. As formas eram decoração tirada do template e duas não diziam nada ("quadrado riscado"
  para destinações e "círculo" para livre).
- `financas/static/financas/app.css`: a regra `.fixo-icone` saiu. O cartão perdeu também o `min-height`
  e o alinhamento ao pé que só faziam sentido com o ícone: agora o conteúdo fica no topo e a altura
  vem do conteúdo (o `grid` iguala os quatro). O `.fixo-valor` zerou a margem do `<dd>`, que trazia
  40px de recuo do navegador e desalinhava o número do rótulo dentro do cartão.

**Testes:** os módulos de tela e acessibilidade rodaram 81, todos passando (a falha do rótulo "Mês"
que vinha da sessão paralela já não aparece). A suíte inteira rodou em seguida: **309 testes, OK**.

**Falta conferir na vila:** recarregar a tela inicial e confirmar os quatro cartões sem ícone e a
faixa verde com o CSS novo.

## 2026-11-26 — Direção C, "Verde profundo": aplicada no app

**Pedido do dono:** "perfeito. Pode aplicar", depois de comparar a amostra com a direção A.

**O que mudou:**
- `financas/static/financas/app.css` reescrito com os tokens da C (verde profundo, papel,
  creme, serifa em títulos e em todos os números), mantendo todos os nomes de classe. A faixa
  `.saldo` virou bloco verde que sangra até a borda e mantém o texto alinhado à coluna do
  `.container` por `padding-inline` calculado. O fixo virou cartões de linha fina com ícone de
  traço; listas e estados passaram a fio neutro, check quadrado e valor serifado.
- `templates/inicio.html`: quatro ícones geométricos nos cartões do planejado (uns triângulo
  para cima e para baixo, um quadrado riscado, um alvo pequeno).
- `templates/base.html`: `theme-color` para `#1e3a28` e quatro símbolos novos no sprite.
- `financas/static/financas/manifest.webmanifest`: `theme_color` `#1e3a28` e
  `background_color` `#f1eee6`.

**Convivência com a sessão paralela (G21):** enquanto eu trabalhava, outra sessão implementava
as destinações (modelo, views, `destinacoes.css`, templates novos) e mudou o rótulo do menu
"Previstos" para "Mês". Encaixei sem reverter nada: o CSS das destinações ficou no arquivo
dela, o grid de quatro cartões respeita `.fixo-grade-quatro` e o tamanho dos números só desce
para caber. Os templates dela (`previstos.html`, `virar_destinacao.html`,
`editar_destinacao.html`, `editar_gasto_fixo.html`) não foram tocados.

**Testes:** `manage.py test` rodou os 288. **287 passam e 1 falha, e a falha não é do design:**
`test_aria_current_marca_apenas_o_link_da_tela_atual` espera o rótulo "Previstos" no link ativo,
e o menu agora diz "Mês" (mudança da sessão paralela). O teste precisa acompanhar o rótulo novo;
não mexi nele para não decidir no lugar da outra sessão.

**Falta conferir na vila** a 375px e a 1280px: faixa verde do saldo alinhada à coluna, cartões do
planejado em quatro colunas no desktop, estados de previstos e a barra das destinações.

## 2026-11-26 — Direção C, "Verde profundo": amostra de design

**Pedido do dono:** melhorar o design do app. A referência inicial era um arquivo do Figma
("Modern product launch"), que não é acessível por fetch (403, exige sessão); o dono mandou então
um print de um template de Squarespace ("Kinsley Prep") e o CSS de campo do editor.

**O que foi lido:** o CSS de campo do template confirmou a paleta em HSL (`--lightAccent-hsl:
27,26%,93%` ≈ `#F2EDE9` de fundo; `--black-hsl: 124,25%,11%` ≈ `#152316` de texto) e a fonte do
texto (Inter 400, `line-height: 1.4em`). É a mesma família de cor da direção A; o print mostrou o
que a A não tem: faixa verde profunda no topo, serifa de alto contraste em títulos e números,
cartões de linha fina com muito ar e etiqueta pequena em caixa alta.

**Arquivos:** `docs-dev/design/amostras/direcao-c.html` (novo: amostra estática, sem rede, com
navegação, tela inicial, lançamentos e previstos, em 375px e 1280px), `docs-dev/guias/DESIGN.md`
(nova seção "C — Verde profundo", marcada como proposta sem decisão), `docs-dev/design/referencias/`
(pasta criada, vazia, para as referências do dono).

**Testes:** validação de estrutura do HTML por parser (`html.parser`): nenhuma tag desbalanceada.
Nenhum arquivo de `templates/`, `financas/` ou `app.css` foi alterado, então a suíte não foi rodada;
a linha de base segue em 288 testes.

**Falta conferir na vila** a amostra a 375px e a 1280px, e a decisão do dono sobre aplicar ou não a
direção C. Se aprovada, a implementação vai em branch própria (`design/direcao-c`), porque a atual
(`refatoracao/integracao-efi-bank`) tem o plano da Efí em andamento.

## 2026-11-26 — Plano da troca da Pluggy pela API do Efí Bank

**Pedido do dono:** "vamos deixar de utilizar o pluggy integrando com open finance e vamos utilizar
a api do efi bank"; criada a branch `refatoracao/integracao-efi-bank` e iniciado o planejamento.

**Achados (doc oficial da Efí, conferida em 2026-11-26):**
- A Efí tem API Pix (saldo, Pix recebidos e enviados), webhooks e extrato de conciliação (CSV por
  dia, D+1) e API Extratos (CNAB 240). Não há extrato completo em JSON documentado.
- Toda chamada exige OAuth2 + certificado mTLS **emitido pela própria Efí** (não é e-CNPJ).
- O webhook também exige mTLS de entrada.
- **Bloqueio:** o PythonAnywhere não faz certificado de cliente (resposta do suporte), então o app
  hospedado lá não consegue chamar a Efí nem receber webhook. O desenho pede coletor fora do
  servidor: GitHub Actions (grátis, atraso ~30 min), VPS própria (paga, tempo real) ou PC do dono
  (grátis, só com o PC ligado).
- Tarifa possível de 1,19% em Pix recebido com chave ligada a API/webhook; conferir na conta.

**Arquivos:** `docs-dev/a-codar/04-integracao-efi-bank.md` (novo: plano, fases, mapeamento,
suposições e o que depende do dono), `PENDENCIAS.md` (P2-24 a P2-27 e a linha da integração
bancária), `docs-dev/painel.json` (fase "Integração Efí Bank" a fazer e a entrega de hoje).

**Testes:** não se aplica, só documentação; a suíte segue na linha de base de 288.

**Aberto:** P2-24 a P2-26 (conferências, decisões e credenciais, do dono) destravam a P2-27
(implementação). Nenhum código da Pluggy foi removido ainda; a troca só acontece depois do corte.

Falta conferir na vila.

## 2026-11-25 — Migrations 0007 e 0008 aplicadas no banco do PC

**Pedido do dono:** "pode seguir", depois de o front responder
`OperationalError: no such column: financas_previsto.entrada_fixa_id`.

**Feito:**
- Backup do banco fora do repositório: `~/backups/gestao-financeira-2026-11-25.sqlite3`
  (mesmo tamanho do original, 229.376 bytes).
- `.venv/bin/python manage.py migrate financas` aplicou `0007_tarefa_conclusaotarefa` e
  `0008_entradafixa_previsto_entrada_fixa_and_more`; `showmigrations` mostra `[X]` nas duas.
- `manage.py check`: sem problemas. Nenhum código mudou; o front volta a abrir.

**Testes:** não se aplica (só banco); a suíte de 288 já estava verde.

**Aberto:** aplicar as mesmas migrations no servidor e publicar (P2-22 e P2-23).

Falta conferir na vila.

## 2026-11-25 — Direção A "Papel e tinta" implementada no app

**Pedido do dono (2026-11-25):** "gostei da amostra A, pode seguir o trabalho." A direção A foi
escolhida e a rodada 2, implementada.

**O que mudou:**
- `financas/static/financas/app.css`: tokens da direção (fundo `#F3EEE4`, superfície `#FBF8F1`,
  tinta `#211D16`, acento `#2F5D45`, positivo `#256B4E`, negativo `#A23B2A`, atenção `#8A5A12`),
  serifa nos títulos, raio de 2px, sem sombra, listas sem cartão, check redondo, estados "Pago",
  "Atrasado" e "Vence hoje", total do mês e formulários de papel.
- `templates/base.html`: sprite de ícones, navegação com cinco abas + "Mais" no celular
  (Relatório, Categorias e Sair no menu) e seis destinos no desktop; `theme-color` `#f3eee4`.
- `templates/inicio.html`: saldo em número, "Fixo do mês" em três partes (entra, sai, sobra) e o
  resumo gasto/previsto.
- `templates/lancamentos.html`: cabeçalho com o mês, formulário e lista em duas colunas no
  desktop, data e valor lado a lado e a categoria na linha de autoria.
- `templates/previstos.html`: lista única do mês com check redondo, estados, total "Falta pagar"
  (só despesas abertas) e o rodapé de pagos.
- `templates/relatorio.html`: mesmo cabeçalho de mês.
- `financas/views.py`: `hoje` no contexto do início e do previstos; `total_aberto`, `qtd_aberta` e
  `qtd_paga` no previstos.
- `financas/static/financas/manifest.webmanifest`: cores do PWA.
- `docs-dev/guias/DESIGN.md`: decisão A registrada; B fica como alternativa.
- `financas/test_uso_diario.py`: dois testes novos (Atrasado/Vence hoje/Pago e o total do mês).

**Testes:** 288, OK (linha de base: 286). `makemigrations --check`: sem mudanças.

**Aberto:** P3-16 (conferir a direção no celular), P4-9 (Fraunces self-hosted) e P2-22/P2-23
(migrations 0007 e 0008). A direção B fica como registro.

Falta conferir na vila.

## 2026-11-25 — Rodada do porão retomada: previstos do mês, entrada fixa, Fixo do mês e proposta visual

**Contexto:** a rodada `20261122-2330-ux-entrada-previstos` do porão caiu em 22/11 com as três
tarefas incompletas: a t1 tinha só a amostra A, a t2 tinha só o helper `_previstos_do_mes` e a t3
não tinha começado. As decisões do dono de 22/11 foram seguidas; o trabalho de 24/11 (rotina), que
mexeu na navegação e nos mesmos arquivos, foi integrado, não revertido.

**t2 — Previstos do mês (decisão de 2026-11-22):**
- `financas/views.py`: `previstos` filtra por `?mes=AAAA-MM` (fixo pela `competencia`, avulso pelo
  `vencimento`), com a navegação de mês de Lançamentos/Relatório. A lista é única e ordenada por
  vencimento: aberto e "Pago" juntos.
- "Pago" na tela é o status `ignorado` no modelo, sem migration; marcar não cria `Movimento`. O
  botão "paguei" não aparece; a rota `pagar_previsto` continua existindo.
- `inicio` soma só o previsto aberto do mês corrente (só despesas).
- `templates/previstos.html` e `app.css`: linha inteira como alvo de 44px, estado
  `.movimento-pago` (verde + check) e o rótulo visível `.estado-pago` ("Pago").
- Testes: `PrevistosDoMesTests` (6) e ajustes justificados em `IgnorarPrevistoTests`,
  `TelaInicialTests` e `GastosPrevistosTests`.

**t3 — Entrada fixa e Fixo do mês (decisão de 2026-11-22):**
- `financas/models.py`: `EntradaFixa` (descrição, valor, dia de recebimento, categoria de receita,
  conta, ativo) e `Previsto.entrada_fixa`, com restrição única `(entrada_fixa, competencia)`.
- `financas/migrations/0008_entradafixa_previsto_entrada_fixa_and_more.py`: escrita e **não
  aplicada** no banco real (P2-23).
- `financas/gastos_fixos.py`: `garantir_previstos_do_mes` gera um previsto de receita por entrada
  ativa e por mês, idempotente; `atualizar_previsto_da_entrada` acompanha a edição do mês aberto.
- Cadastro, edição e desativação de entrada fixa na tela de previstos, com categoria de receita
  exigida (despesa recusada). O previsto de receita entra na mesma lista e no mesmo check; não soma
  no gasto do mês nem no aberto de despesas.
- `templates/inicio.html`: ordem saldo → "Fixo do mês" (entra fixo, sai fixo, sobra fixa) → gasto
  do mês → previsto em aberto, com o texto de que fixo e gasto do mês não se somam.
- Testes: `financas/test_entrada_fixa.py` (19).

**t1 — Proposta visual (decisão de 2026-11-22):**
- `docs-dev/guias/DESIGN.md`: auditoria curta (hierarquia, abas de 10px, densidade, estados,
  leitura do mês, tema do PWA), as direções A "Papel e tinta" e B "Noturno de bolso" (paleta com
  hex, tipografia), princípios de componente e anti-patterns do G19.
- Amostras estáticas `docs-dev/design/amostras/direcao-a.html` (já existia) e `direcao-b.html`
  (nova), cada uma com navegação, tela inicial, lançamentos e previstos, sem rede nem CDN.
- A escolha da direção é do dono (P3-14) e a implementação é a rodada 2 (P3-15).
- **Não abri as amostras no navegador**: não há navegador headless instalado no WSL e instalar
  fora do repositório exige o "pode" (WSL limpo). A conferência a 360 e 1280px fica na vila.

**Testes:** 286, OK (linha de base desta sessão: 261). `makemigrations --check`: sem mudanças.

**Aberto:** P2-22 (0007), P2-23 (0008), P3-14/P3-15 (direção visual) e P4-8 (generalização futura).
A conferência visual das amostras e do uso no celular é do dono.

Falta conferir na vila.

## 2026-11-24 — Rotina diária: tarefas por pessoa, check que reinicia todo dia

**Pedido do dono (2026-11-22):** uma aba nova de gerenciamento de rotina (tarefas dele e da
esposa), cada perfil marca as próprias e pode consultar as do outro em somente leitura; as
tarefas reiniciam todo dia; simples, como as tarefas do iPhone.

**O que mudou (commit `78cb90b`):**
- `financas/models.py`: `Tarefa` (dono e título) e `ConclusaoTarefa` (uma linha por tarefa e
  dia, com par único no banco). Sem linha na data de hoje a tarefa aparece em aberto — é isso
  que faz o check reiniciar à meia-noite sem apagar o histórico.
- `financas/views.py` e `financas/urls.py`: `/rotina/` mostra minhas tarefas e o formulário de
  nova; `?perfil=<id>` abre a rotina do outro perfil em leitura (id inválido responde 404).
  Concluir e desfazer são idempotentes; editar e excluir só a própria tarefa — a do outro
  responde 404 (G9).
- `templates/rotina.html` e `templates/editar_tarefa.html`: lista com check que envia no
  `onchange` (com `<noscript>`), seletor de perfil, resumo "X de Y concluídas hoje" e zona de
  exclusão na edição.
- `templates/base.html` e `app.css`: a navegação passou a ter seis abas; no celular,
  "Lançamentos" vira "Lançar" para caber na barra inferior.
- `financas/forms.py` (formulário só com o título; o dono vem da sessão), `financas/admin.py`
  e `financas/migrations/0007_tarefa_conclusaotarefa.py` (escrita, **não aplicada** no banco).
- `financas/test_rotina.py`: 28 testes (reset diário, histórico preservado, leitura do outro
  perfil, escrita no perfil do outro bloqueada, título vazio e longo, POST obrigatório).
- `financas/test_acessibilidade.py`: o teste do link ativo conferia o HTML exato e quebrou com
  a sexta aba; passou a conferir o comportamento (href e rótulo do link com `aria-current`).

**Testes:** 261, OK (linha de base da sessão: 233).

**Aberto:** P2-22 (aplicar a migration 0007 no banco do PC e do servidor e publicar) e P3-13
(conferir a rotina e a barra de seis abas no celular).

Falta conferir na vila.

## 2026-11-20 — Os 3 itens P2 fechados: celular, migration 0006 e conta Inter→Itaú

**Pedido do dono (rodada do maestro):** fechar P2-9, P2-16 e P2-14, nesta ordem, com o "pode"
nomeando cada mudança.

**Feito:**
- **P2-9 (celular) — fechado como obsoleto (decisão do dono, 2026-11-20):** o item nasceu
  em 2026-11-05, quando o plano era hospedar a versão de produção no PC; a produção foi para
  o PythonAnywhere em 2026-11-17 e o uso diário não depende mais disso. A linha
  `DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,192.168.10.15` foi gravada no `.env` (as outras
  variáveis intactas, nenhum segredo impresso ou criado) e fica, inofensiva, para quando
  alguém rodar o app localmente; não há teste no celular a fazer.
- **P2-16 (migration):** `.venv/bin/python manage.py migrate financas` aplicou a 0006 no
  banco do PC; `showmigrations` mostra `[X] 0006_origem_pluggy`. A cópia de segurança não
  foi feita: o Bash da rodada bloqueia `cp` e o dono optou por seguir (a 0006 só muda
  `choices`, não altera dado). No servidor não se mexeu.
- **P2-14 (conta):** decisão do dono em 2026-11-20: renomear "Inter" para "Itaú". Comando
  via ORM aplicado (`Conta.objects.filter(nome='Inter').update(nome='Itaú')`), 1 conta
  renomeada; os lançamentos seguem ligados à conta, então o histórico foi junto.

**Testes:** 233 antes e depois, OK.

**Aberto:** nada no `PENDENCIAS.md`.

## 2026-11-20 — Pendências enxugadas a pedido do dono

**Decisões do dono:** P3-9 (verificação da fase 6) encerrada — o uso real a dois já está
ocorrendo no servidor. P3-10 (renovação mensal) e P3-12 (backup semanal) não são pendências:
são rotina recorrente, e foram para `docs-dev/guias/OPERACAO.md` na seção "Rotina recorrente".
P4-4 (conferi visual a 375px) e P4-6 (descartáveis da conferência) fechadas.

**Feito:** `PENDENCIAS.md` só tem agora os 3 itens P2 (P2-9, P2-14, P2-16). Removido
`config/settings_visual.py` (settings descartável da rodada de 05/11; nada o importa;
`/tmp/gestao-visual/` já não existia). Suíte conferida no fechamento: 233 testes passando
(linha de base commitada: 232; +1 vem de mudança não commitada de outra sessão na árvore).
Foco daqui em diante: os 3 itens P2.

## 2026-11-19 — Relatório expande os gastos de cada categoria

**Pedido do dono:** na tela de relatórios, expandir cada categoria e ver os gastos que a compõem.

**O que mudou:**
- `financas/views.py`: o relatório agora carrega os movimentos do mês por categoria, com
  `select_related("categoria")`, mantendo a soma e o percentual por categoria.
- `templates/relatorio.html`: cada categoria é um `<details>` nativo (abre e fecha sem JS), com a
  data, a descrição e o valor de cada gasto.
- `financas/static/financas/app.css`: resumo com alvo de toque, chevron que gira ao abrir e lista
  interna discreta.
- `financas/tests.py`: teste de expansão (categoria, descrição e valor presentes no HTML).

**Testes:** 232, OK.

**Aberto:** o deploy (`git pull`, `collectstatic` e Reload) e a conferência no celular.

## 2026-11-19 — Categorização e recategorização do histórico concluídas (P2-15 fechado)

**Resultado:** o `importar_pluggy` rodou sem `--dry-run` e recategorizou o histórico; o relatório do
mês deixou de mostrar "Não categorizado" e passou a exibir as categorias do app (Compras, Moradia,
Transporte, Alimentação etc.). As transferências e o investimento ficaram fora do gasto.

**O que ficou pronto:**
- Mapa das 23 categorias da Pluggy, regras por descrição e fallback.
- A recategorização dos movimentos em "Não categorizado"; os já categorizados à mão foram preservados.
- A rotina de 2x/dia aplica o mapa aos novos movimentos.

**Aberto:** P3-9 (uso real), P3-10 (renovação), P3-12 (backup), P2-14/P2-16 (banco do PC).

**Testes:** 231, OK.

## 2026-11-19 — Mapa completo de categorias implementado (P2-15 em fechamento)

**Pedido do dono:** ampliar o mapa com as 23 categorias do histórico e recategorizar.

**O que mudou:**
- `MAPA_CATEGORIAS_PLUGGY` completo: Alimentação (Food delivery, Groceries, Eating out), Compras
  (Electronics, Shopping, Clothing), Transporte (Gas stations, Parking), Saúde (Pharmacy, Dentist,
  Hospital), Pets, Moradia (Services, Telecommunications), Cartão de crédito, Impostos, Investimento
  (fora do gasto), Salário, Rendimentos, Lazer (Digital services) e Transferência (Transfer - PIX,
  Same person transfer, Transfers; fora do gasto).
- Testes do mapa completo, das receitas, do investimento e das transferências; a suíte está em 231.

**Falta:** o deploy e a recategorização do histórico com backup antes; depois o relatório confirma.

**Testes:** 231, OK.

## 2026-11-19 — Recategorização do histórico ficou parcial (P2-15 em andamento)

**Resultado:** o comando rodou, mas o relatório do mês continuou com a maior parte em "Não
categorizado" e só uma transação em "Alimentação".

**Causa:** o mapa foi montado com as 3 categorias dos últimos 7 dias (Food delivery, Income taxes,
Transfers); o histórico tem outras categorias da Pluggy, que caíram no fallback. As regras por
descrição não cobriram as descrições do histórico.

**Próximo:** rodar o dry-run sem `--desde` para listar todas as categorias da Pluggy do histórico,
ampliar o mapa/regras e recategorizar de novo (com backup antes). O P2-15 continua em andamento.

## 2026-11-19 — Categorização automática implementada (P2-15 em fechamento)

**Pedido do dono:** categorizar automaticamente, sem retrabalho.

**Decisões do dono:** `Food delivery` → Alimentação; `Transfers` → Transferência fora do gasto;
recategorizar os já importados.

**O que mudou:**
- `financas/importacao_pluggy.py`: mapa da `category` da Pluggy (`Food delivery` → Alimentação,
  `Income taxes` → Impostos, `Transfers` → Transferência com `entra_no_gasto=False`), regras por
  descrição (`ifood`/`rappi`/`uber eats`, `darf`/`receita federal`, `transferencia entre contas`/
  `ted`) e fallback `Não categorizado`.
- O importador atualiza a categoria dos movimentos existentes que estão em `Não categorizado`
  quando revê a transação; preserva os categorizados à mão. O relatório ganhou `Atualizados`.
- O comando mostra `Atualizados`/`Seriam atualizados`.
- Testes: 9 novos em `CategoriaMappingTests`; a suíte está em 227.

**Falta:** criar as categorias "Alimentação" (despesa) e "Transferência" (despesa e receita, fora
do gasto) no app; o deploy; rodar o `importar_pluggy` sem `--desde` com `--dry-run` e depois com o
"pode" (G3) para recategorizar o histórico. O backup vem antes.

**Testes:** 227, OK.

## 2026-11-19 — Rotina automática validada (P2-21 fechado)

**Resultado:** o workflow `Importar Pluggy` rodou à mão no GitHub Actions e o endpoint respondeu
`200`. O primeiro teste deu `404` porque o servidor ainda não tinha o `git pull` + Reload; depois
disso, a rotina funcionou sem criar duplicata (os movimentos já estavam importados).

**O que ficou pronto:**
- Endpoint `POST /tarefas/importar-pluggy/` com `IMPORT_TOKEN` e `IMPORT_CONTA` no `.env` do
  servidor; o secret `IMPORT_TOKEN` no GitHub.
- Workflow duas vezes por dia (10:00 e 19:00 UTC = 07:00 e 16:00 em Brasília), com
  `workflow_dispatch` para rodar à mão. O endpoint importa os últimos 7 dias para reduzir o consumo
  de CPU do plano grátis.
- O MeuPluggy atualiza a cada 24h; a rotina diária é o teto útil.

**Aberto:** P2-15 (categorias automáticas), P3-9 (uso real), P3-12 (backup), P2-14/P2-16 (banco do
PC).

**Testes:** 218, OK.

## 2026-11-18 — Rotina automática de importação (P2-21 implementado, falta o deploy)

**Escolha do dono:** GitHub Actions (R$ 0), em vez do PythonAnywhere Developer (US$ 10/mês).

**O que mudou:**
- `financas/views.py`: endpoint `importar_pluggy_tarefa` com token no header e conta em
  `IMPORT_CONTA`; dispara o comando via `call_command`.
- `financas/urls.py`: rota `tarefas/importar-pluggy/`.
- `.github/workflows/importar-pluggy.yml`: workflow diário (09:00 UTC) + `workflow_dispatch`.
- `.env.example`: `IMPORT_TOKEN` e `IMPORT_CONTA`.
- `financas/tests.py`: 4 testes do endpoint (sem token, token errado, token certo e conta vazia).
- `docs-dev/a-codar/03-deploy-pythonanywhere.md`: seção de operação da rotina.

**Testes:** 218, OK (214 + 4 novos).

**Aberto:** o deploy (commit/push, `.env` com o token e a conta, secret no GitHub, `git pull` +
Reload) e o primeiro disparo manual. O MeuPluggy atualiza a cada 24h; a rotina diária é o teto útil.
O mapeamento de categorias (P2-15) continua aberto.

## 2026-11-18 — P2-13 fechado: importação da Pluggy validada

**Resultado:** dry-run, importação real, idempotência (Criados: 0 na segunda execução) e fuso do
`date` conferidos em 2026-11-18. A importação da fase 7 está concluída.

**O que falta:**
- **P2-15 (categorias automáticas):** o dono quer que os movimentos entrem categorizados, sem
  retrabalho. O dry-run mostra as categorias da Pluggy; a categorização da Pluggy pode ser
  trial-only. A decisão é mapear as categorias da Pluggy + regras por descrição, com "Não
  categorizado" como fallback.
- **P2-21 (rotina automática):** o MeuPluggy atualiza a cada 24h, então o teto útil é uma rotina
  diária. Opções: endpoint no app + GitHub Actions (R$ 0) ou upgrade do PythonAnywhere
  (US$ 10/mês), além do manual.
- P2-14/P2-16 continuam no banco do PC; P3-12 (backup) e P3-9 (uso real) seguem.

**Testes:** 214, OK.

## 2026-11-18 — Importação real da Pluggy concluída (P2-13 em fechamento)

**Resultado:** o `importar_pluggy` rodou contra a conta real no servidor, com o período escolhido,
e gravou os movimentos. O dono confirmou que a importação funcionou.

**O que foi feito:**
- `python manage.py importar_pluggy --conta "..."` no console do PythonAnywhere, sem `--dry-run`,
  depois do dry-run validado.
- Os movimentos entram com `origem = pluggy`, `id_externo` da transação, autoria do usuário técnico
  `Pluggy` e categoria `Não categorizado`.
- O banco do PC não foi tocado.

**O que falta:** provar a idempotência rodando o comando de novo (Criados: 0) e conferir o fuso do
`date` em uma transação conhecida. A decisão das categorias continua no P2-15.

**Testes:** 214, OK.

## 2026-11-18 — Dry-run da Pluggy validado (P2-12 fechado, P2-13 em andamento)

**Pedido do dono:** seguir a integração com a Pluggy.

**O que foi feito:**
- O dono criou/preencheu a **Demo App** no dashboard da Pluggy e o item do **MeuPluggy**, e
  cadastrou `PLUGGY_CLIENT_ID`, `PLUGGY_CLIENT_SECRET` e `PLUGGY_ITEM_ID` no `.env` do servidor.
- O dry-run do `importar_pluggy` rodou contra a conta real no console do PythonAnywhere, sem gravar.
  A `api.pluggy.ai` está na allowlist do plano grátis e o `requests` usou o proxy.
- A aplicação em PRD foi enviada ao time de vendas; não é necessária para o uso pessoal. O Meu
  Pluggy continua após o trial de 15 dias.

**O que falta:** a importação real (P2-13), a conferência do fuso do `date` em uma transação
conhecida e a prova de idempotência rodando o comando de novo. A decisão das categorias segue no
P2-15; por ora, todo movimento importado cai em "Não categorizado".

**Testes:** 214, OK.

## 2026-11-18 — Pluggy está na allowlist do PythonAnywhere free (correção)

**Pergunta do dono:** se o plano atual permite a integração por API, inclusive com outra API ou
outro banco.

**Verificação:** a allowlist de saída do PythonAnywhere free
(`https://www.pythonanywhere.com/whitelist/`) inclui **`api.pluggy.ai`**. O cliente do projeto usa
`requests.Session()`, que aplica o proxy da conta automaticamente. Portanto a Pluggy **pode rodar no
plano grátis**. As entradas de 2026-11-17 que diziam o contrário estavam erradas: assumi que a API
não estava na lista sem conferir a allowlist completa.

**O que muda:** a P3-11 (Pluggy no plano grátis) deixa de existir. O que falta para a fase 7 é o
P2-12 (credenciais e `itemId` no `.env` do servidor) e o P2-13 (dry-run contra a conta real, agora
podendo rodar no próprio servidor).

**Não é preciso** trocar de banco nem de agregador: o bloqueio era o host, e a Pluggy já está
liberada nele. Outras APIs (Belvo, bancos) só funcionariam se estivessem na allowlist.

## 2026-11-18 — Lista de lançamentos mostra quem lançou

**Pedido do dono:** exibir o usuário que fez o lançamento.

**O que mudou:**
- `financas/views.py`: a lista de lançamentos passou a trazer `criado_por` no `select_related`,
  evitando uma consulta por lançamento.
- `templates/lancamentos.html`: cada item mostra "Lançado por <username>" abaixo da descrição e do
  valor.
- `financas/static/financas/app.css`: classe `.movimento-meta` discreta (texto suave, 12px).
- `financas/tests.py`: teste `test_lista_mostra_quem_lancou` em `DoisUsuariosTests`.

**Testes:** `.venv/bin/python manage.py test` → **214 testes, OK** (213 da base + 1 novo).

**Aberto:** a mudança ainda não está no servidor. Para aparecer em
https://viniciusapps.pythonanywhere.com é preciso commit, push, `git pull`, `collectstatic` (o CSS
mudou) e **Reload**.

## 2026-11-17 — Categorias e gastos fixos importados para o servidor (P2-20 fechado)

**Pedido do dono:** trazer as categorias e os gastos fixos do banco do PC para o MVP, em massa.

**O que foi feito:**
- Exportação no PC com `dumpdata financas.Conta financas.Categoria financas.GastoFixo --indent 2 >
  /tmp/iniciais.json`. A `Conta` entrou junto porque `GastoFixo.conta` é FK e a importação falharia
  sem ela. Movimentos e previstos ficaram de fora; o histórico fica no PC e o app gera o previsto do
  mês a partir dos gastos fixos.
- Conferência de que o banco do servidor estava vazio (0 contas, 0 categorias, 0 gastos) antes de
  importar.
- Upload do arquivo para `/home/viniciusapps/iniciais.json` (fora do repo) e `loaddata` no servidor.
- Ajustes no admin: nome da conta, saldo inicial, padrão/ativa, categorias e gastos fixos.
- Arquivos temporários apagados no servidor e no PC. O `db.sqlite3` do PC não foi tocado.

**Resultado:** conta, categorias e gastos fixos disponíveis no MVP; o lançamento rápido está
desbloqueado. A segunda conta de login e o uso real ficam na P3-9.

## 2026-11-17 — App no ar no PythonAnywhere (P2-18 e P2-19 fechados)

**Resultado:** o app está em **https://viniciusapps.pythonanywhere.com**, com HTTPS, tela de login
e CSS servido. O banco é novo (opção A, escolhida pelo dono depois de parar no passo 5 da opção B);
o `db.sqlite3` do PC não foi tocado.

**O que foi feito:**
- Repositório tornado público com `gh repo edit --visibility public`, porque o clone no
  PythonAnywhere falhou no privado. A varredura do histórico não achou `.env`, banco, certificado
  nem chave; o primeiro nome da segunda conta aparece nos documentos e em dois commits.
- Commit `3c71e26` com as configurações de produção (`STATIC_ROOT`,
  `SECURE_PROXY_SSL_HEADER`, cookies `Secure` e `CSRF_TRUSTED_ORIGINS`) enviado ao GitHub.
- No servidor: `git pull`, `.env` com `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS` e
  `DJANGO_CSRF_TRUSTED_ORIGINS`, `migrate` (banco novo, 0001-0006), `collectstatic` e o WSGI
  apontando para `config.settings`.
- O WSGI padrão foi colado com indentação e deu `IndentationError: unexpected indent`; corrigido
  apagando o arquivo e colando o código na coluna 1.
- A primeira tela de debug mostrou o `.env` ausente e o código antigo (`DEBUG=True`,
  `STATIC_ROOT=None`); o diagnóstico foi refeito com comandos de uma linha, porque o console
  embaralhou um bloco longo na colagem.

**Verificação externa:** `curl` em `/` → `/login/?next=/` **200**; `/static/financas/app.css`
**200**; HTML com manifest e ícones do PWA.

**Testes:** suíte local **213 OK** (sem mudança de código desde a última execução).

**Aberto:** cadastros iniciais no admin (P2-20), uso real a dois (P3-9), renovação mensal (P3-10),
backup semanal (P3-12) e a Pluggy no plano grátis (P3-11).

## 2026-11-17 — Publicação do MVP no PythonAnywhere (D6 revista, P3-3 fechado)

**Pedido do dono (2026-11-17):** publicar o MVP para a namorada usar, com solução básica e
acesso controlado; a ideia de um "link do Claude" foi descartada por não rodar Django.

**Decisão:** PythonAnywhere no plano Beginner (gratuito), registrada no dossiê D6
(`docs-dev/a-codar/02-decisao-d6-onde-roda.md`). Custo R$ 0; o app deixa de depender do PC de
casa. Limitações aceitas: web app expira a cada mês, 100 s de CPU/dia, 512 MB de disco e a API
da Pluggy não é acessível no plano grátis (allowlist de saída).

**Atualização (mesma data):** o dono criou a conta no PythonAnywhere (`viniciusapps`). Ele começou
pela opção B, parou no passo 5 e mudou para a **opção A (banco novo)**: o `migrate` no servidor cria
o banco do zero e o `db.sqlite3` do PC não é tocado. O deploy está em andamento (P2-18/P2-19).

**Repositório público (mesma data):** o repositório estava privado e o clone no PythonAnywhere
falhou; a pedido do dono, foi tornado público com `gh repo edit --visibility public`. A varredura do
histórico não encontrou `.env`, banco, certificado nem chave; o primeiro nome da segunda conta
aparece nos documentos e em dois commits.

**O que mudou:**
- `config/settings.py`: `STATIC_ROOT`, `SECURE_PROXY_SSL_HEADER`, cookies `Secure` quando
  `DEBUG=0` e `CSRF_TRUSTED_ORIGINS` vindo de `DJANGO_CSRF_TRUSTED_ORIGINS`.
- `.env.example`: as três variáveis de produção documentadas.
- `.gitignore`: `staticfiles/` (gerado pelo `collectstatic`).
- `docs-dev/a-codar/03-deploy-pythonanywhere.md` (novo): passo a passo completo, com banco A/B
  (G3), WSGI, estáticos, Force HTTPS, verificação, atualizações e backup.
- `docs-dev/guias/OPERACAO.md`: linha de produção na tabela "Subir", seção de produção e
  correção das menções ao Inter (agora Pluggy).
- `AGENTS.md`, `docs-dev/a-codar/01-plano-desenvolvimento.md` e `PENDENCIAS.md`: D6 revista,
  fase 8 decidida e itens novos (P2-17 a P2-19, P3-10 a P3-12).
- `docs-dev/painel.json`: fase de publicação em andamento e entrega de 2026-11-17.

**Arquivos:** `config/settings.py`, `.env.example`, `.gitignore`, `AGENTS.md`,
`docs-dev/a-codar/01-plano-desenvolvimento.md`, `docs-dev/a-codar/02-decisao-d6-onde-roda.md`,
`docs-dev/a-codar/03-deploy-pythonanywhere.md`, `docs-dev/guias/OPERACAO.md`, `PENDENCIAS.md`,
`docs-dev/painel.json`.

**Testes:** `.venv/bin/python manage.py test` → **213 testes, OK**. `collectstatic --noinput` →
131 arquivos. `check --deploy` com env de produção → só W004 (HSTS) e W008 (redirect), cobertos
pelo Force HTTPS do PythonAnywhere.

**Aberto:** executar o deploy na conta `viniciusapps` (P2-18), criar o banco novo pela opção A
(P2-19, G3), renovar o web app mensalmente (P3-10), backup semanal (P3-12) e a Pluggy no plano
grátis (P3-11). Nada publicado ainda: o deploy está em andamento.

## 2026-11-10 — Importação da Pluggy escrita e testada (P2-13)

**Pedido do dono (2026-11-10):** continuar o P2-13 com a doc da transação em mãos.

**O que mudou:**
- Doc oficial de `GET /v2/transactions` conferida: paginação por cursor (`next`),
  filtros `dateFrom`/`dateTo` (inclusivos, sobre a data da transação) e `amount` com
  sinal (saída negativa) acompanhando `type` (`DEBIT`/`CREDIT`).
- `financas/pluggy_api.py`: transações passam a usar `/v2/transactions` com cursor
  (`next`), no lugar do `/transactions` paginado por página (depreciado). Contas
  seguem no `/accounts?itemId`, por página.
- `financas/importacao_pluggy.py` (novo): mapeamento para `Movimento` — `id` vira
  `id_externo`; `date` vira `data`; `type` DEBIT/CREDIT vira despesa/receita;
  `abs(amount)` vira o valor; **só `POSTED` entra** (decisão do dono em 2026-11-10) e
  `PENDING` é pulado com motivo; descrição com `description` (reserva
  `descriptionRaw`); categoria `Não categorizado` do tipo; usuário técnico `Pluggy`;
  origem `pluggy`. O relatório conta as `category` da Pluggy para servir ao P2-15.
- `financas/management/commands/importar_pluggy.py` (novo): `--conta` (do app),
  `--pluggy-conta` (id; sem ele, usa a única conta `BANK` do item), `--desde`,
  `--ate`, `--dry-run`. Sai com erro quando alguma transação é recusada.
- `Movimento.Origem.PLUGGY` adicionado (`models.py` + migration `0006_origem_pluggy`).
  A migration **não foi aplicada** no banco real: o classificador de permissão exige
  um "pode" do dono nomeando a mudança no banco (P2-16).
- `.env.example`: `PLUGGY_ITEM_ID` documentado.
- Testes novos: `test_importacao_pluggy.py` (35) e `test_pluggy_api.py` ampliado; o
  comando é testado com o cliente trocado por dublê, sem rede.

**Arquivos:** `financas/models.py`, `financas/migrations/0006_origem_pluggy.py`,
`financas/pluggy_api.py`, `financas/importacao_pluggy.py`,
`financas/management/commands/importar_pluggy.py`, `financas/test_pluggy_api.py`,
`financas/test_importacao_pluggy.py`, `.env.example`, `PENDENCIAS.md`,
`docs-dev/painel.json`.

**Testes:** `.venv/bin/python manage.py test` → **213 testes, OK**.

**Aberto:** aplicar a migration 0006 (P2-16, do dono), credenciais e `itemId` da
Pluggy (P2-12, do dono), dry-run contra a conta real, mapeamento de categorias
(P2-15) e a conta "Inter" no app (P2-14). Nada commitado.

## 2026-11-09 — Cliente HTTP da Pluggy (P2-13, parte 1)

**Pedido do dono (2026-11-09):** continuar o P2-13 no que não depende de credencial.

**O que mudou:**
- `financas/pluggy_api.py` (novo): cliente da API com `POST /auth` (credenciais no corpo,
  chave no cabeçalho `X-API-KEY` e reaproveitada por 1h50), `GET /accounts?itemId=...` e
  `GET /transactions?accountId=...&from=...&to=...`, paginação por `page`/`pageSize`
  (500, o máximo que a API aceita) e `ErroPluggy` com status e mensagem da API. Caminhos e
  campos conferidos na documentação oficial em 2026-11-09: `/auth` → `apiKey`; contas com
  `id`, `type`, `balance`, `currencyCode`; transações com `id`, `description`, `amount`,
  `date`, `type` (DEBIT/CREDIT), `status` (PENDING/POSTED). O módulo não grava nada e não
  põe segredo em mensagem de erro (G13).
- `financas/test_pluggy_api.py` (novo, 15 testes): autenticação no corpo, `X-API-KEY` nas
  chamadas seguintes, cache e renovação da chave, paginação, filtros `from`/`to`, erro HTTP
  com status, erro de rede e segredo fora da mensagem. Nenhum teste chama a internet.

**Arquivos:** `financas/pluggy_api.py`, `financas/test_pluggy_api.py`, `PENDENCIAS.md`.

**Testes:** `.venv/bin/python manage.py test` → **178 testes, OK** (163 da base + 15 novos).

**Aberto:** a parte 2 do P2-13 (mapeamento para `Movimento` e comando `importar_pluggy`)
depende de: doc da transação (sinal do `amount` em conta bancária, semântica de
`from`/`to` e de `status`), decisão do dono sobre importar `PENDING` e a mudança de modelo
para `origem = pluggy` (G3). Nada commitado.

## 2026-11-09 — Inter descartado: a integração passa a ser Pluggy (Open Finance)

**Pedido do dono (2026-11-09):** importar saldo e extrato do banco para o app, sem exportar arquivo,
e limpar o que não serve.

**O que mudou:**
- Pesquisa dos bancos: BB, Itaú, Bradesco, Santander, Sicredi, Sicoob, C6, BTG e Cora exigem conta
  PJ/contrato/certificado; o C6 não libera API para conta MEI; Cora custa R$ 44,90/mês e BTG
  R$ 200/mês; Asaas e Efí são grátis, mas obrigam a mover a conta do MEI.
- **Decisão do dono:** a **Pluggy pelo Open Finance**, no modo pessoal gratuito (Meu Pluggy +
  conector 200). O dono conectou a conta **Itaú pelo CPF** e os dados apareceram — é o teste real
  do caminho gratuito. O Inter foi descartado: a API dele é exclusiva de PJ e não atende MEI
  (confirmado na ajuda oficial).
- Limpeza do Inter (aprovada pelo dono), 10 arquivos apagados: `financas/inter_api.py`,
  `financas/management/commands/conferir_saldo_inter.py`, `financas/test_api_inter.py` (esses três
  não estavam no git, sem volta), `financas/importacao_inter.py`, `financas/test_importacao.py`,
  `financas/management/commands/importar_inter.py`, `scripts/teste_inter.py`,
  `docs-dev/guias/INTER-PASSO-A-PASSO.md`, `docs-dev/a-codar/03-decisao-d4-escopo-inter.md` e
  `docs-dev/a-codar/04-decisao-d4-p2-8-importacao.md` (recuperáveis pelo git).
- `AGENTS.md`: estado atual, regras 2 a 5 e as seções de integração/importação reescritas para a
  Pluggy. `.env.example`: seção `INTER_*` removida; placeholders comentados `PLUGGY_CLIENT_ID` e
  `PLUGGY_CLIENT_SECRET`.

**Arquivos:** os 10 apagados, `AGENTS.md`, `.env.example`, `PENDENCIAS.md`, `docs-dev/painel.json`,
`docs-dev/a-codar/briefing-descoberta.md`, `docs-dev/a-codar/01-plano-desenvolvimento.md`.
O `.env` real ainda tem as variáveis `INTER_*` (limpeza não executada, P4-7).

**Testes:** `.venv/bin/python manage.py test` → **163 testes, OK**. A suíte caiu de 230 porque saíram
os 67 testes do Inter (26 de `test_importacao` e 41 de `test_api_inter`); é a linha de base nova até
os testes da Pluggy entrarem.

**Aberto:** P2-12 (aplicação na Pluggy, do dono), P2-13 (mapeamento/importação), P2-14 (a conta
"Inter" no app, do dono), P4-7 (limpeza do `.env` e dos segredos do Inter). Nada foi commitado.

## 2026-11-09 — P2-3 fechado: diagnóstico do Inter com credencial e formato do token corrigido

**Pedido do dono (2026-11-09):** preencher as credenciais no `.env` e rodar o diagnóstico do sandbox.

**O que mudou:**
- O dono preencheu `INTER_CLIENT_ID` e `INTER_CLIENT_SECRET` no `.env`, direto do portal (36
  caracteres cada, formato UUID, sem espaço). Os valores nunca passaram por chat, documento ou log.
- O primeiro `scripts/teste_inter.py` falhou no token com HTTP 401 e a mensagem "no parameters or
  duplicate parameters or a missing required parameters". O formato foi testado: o sandbox **recusa
  as credenciais em cabeçalho** e **aceita no corpo do formulário** (`client_secret_post`); com as
  mesmas credenciais, query string e corpo deram 200. A credencial estava certa; o pedido é que
  estava no formato errado.
- `financas/inter_api.py` e `scripts/teste_inter.py`: `client_id` e `client_secret` movidos do
  cabeçalho para o corpo do `POST /oauth/v2/token`. O teste do token em `financas/test_api_inter.py`
  foi atualizado para travar o formato novo (e recusar credencial em cabeçalho).
- Diagnóstico com credencial: **TLS, token, saldo e extrato OK**. Simulação
  `importar_inter --api --dry-run --conta Inter`: **1.237 transações lidas, 1.237 seriam criadas,
  0 puladas, 0 erros**, nada gravado.
- Achados do sandbox: o **período é ignorado** (1.237 transações datadas de 2023 vieram para uma
  janela de um dia em 2026); `idTransacao` veio preenchido em todas; a estabilidade entre chamadas e
  o filtro `dataTransacao`/`dataInclusao` só se confirmam com dado real (P2-11).
- `PENDENCIAS.md`: P2-1, P2-2 e P2-3 fechados (saíram da lista); P2-11 atualizada.

**Arquivos:** `financas/inter_api.py`, `scripts/teste_inter.py`, `financas/test_api_inter.py`,
`AGENTS.md`, `PENDENCIAS.md`, `docs-dev/guias/INTER-PASSO-A-PASSO.md`, `docs-dev/painel.json`.
O `.env` mudou (fora do git).

**Testes:** `.venv/bin/python manage.py test` → **230 testes, OK** (linha de base: 230).

**Aberto:** P2-11 (ativação em produção, do dono). Nada foi commitado.

## 2026-11-09 — Importação direto da API do Inter (`--api`) e conferência de saldo

**Pedido do dono (2026-11-09):** continuar a integração com a API do Inter e fazer tudo o que não
depende dele. O que faltava era a camada entre o diagnóstico e o importador: o comando só sabia ler
um JSON salvo à mão.

**O que mudou:**
- `financas/inter_api.py` (novo): cliente da API com mTLS, token OAuth reaproveitado enquanto vale,
  `GET /banking/v2/saldo` e `GET /banking/v2/extrato/completo` com paginação tradicional
  (`pagina`/`tamanhoPagina`, 10.000 por página). Períodos maiores que 90 dias são fatidos em janelas
  contíguas; o header `x-conta-corrente` só vai quando `INTER_CONTA_CORRENTE` está preenchido.
  Erros viram `ErroInter` com status e `title`/`detail`; configuração ausente vira
  `ErroConfiguracaoInter`. O módulo não importa Django e não grava nada.
- Caminhos, parâmetros e envelope conferidos na **especificação OpenAPI oficial** em 2026-11-09 (até
  então só o host tinha sido conferido). O script `scripts/teste_inter.py` fica como está: ele é o
  diagnóstico do extrato simples; o importador usa o **extrato completo**, que é o que tem
  `idTransacao`.
- `importar_inter` ganhou `--api` (exclusivo com `--arquivo`), `--desde` e `--ate`. O período padrão
  é hoje nas duas pontas, que é a data de corte da primeira importação decidida no P2-8. `--desde` e
  `--ate` sem `--api` são recusados, para não serem ignorados em silêncio.
- `conferir_saldo_inter` (novo): compara `Conta.saldo` com o `disponivel` do `/saldo`, mostra a
  diferença e o `saldo_inicial` que faria os dois baterem. **Só leitura**: o ajuste continua sendo
  ação do dono (G3). Serve à conciliação da ativação (P2-8, item 5).
- `financas/test_api_inter.py` (novo, 41 testes): configuração, token (pedido, cache, renovação,
  recusa), saldo, extrato (parâmetros, paginação, janelas), erros e os dois comandos. Sessão falsa,
  sem rede, payload inventado.

**Arquivos:** `financas/inter_api.py` (novo), `financas/management/commands/importar_inter.py`,
`financas/management/commands/conferir_saldo_inter.py` (novo), `financas/test_api_inter.py` (novo),
`AGENTS.md`, `PENDENCIAS.md`, `docs-dev/a-codar/04-decisao-d4-p2-8-importacao.md`,
`docs-dev/guias/INTER-PASSO-A-PASSO.md`, `docs-dev/painel.json`.

**Testes:** `.venv/bin/python manage.py test` → **230 testes, OK** (linha de base antes da mudança:
189, OK; 41 novos). `check` limpo; `makemigrations --check` sem drift.

**Fumaça (banco descartável de `/tmp`, dado inventado):** o modo `--arquivo` criou 2 movimentos e,
na segunda rodada, pulou os 2 como já importados. `--api` e `conferir_saldo_inter` sem `.env` param
com a lista das variáveis que faltam, antes de qualquer chamada. O `db.sqlite3` real não foi aberto.

**O que foi confirmado sem credencial:** em 2026-11-09, dentro da janela do sandbox, `GET` em
`/oauth/v2/token` respondeu 405 (é `POST`) e `/banking/v2/saldo`, `/banking/v2/extrato` e
`/banking/v2/extrato/completo` responderam 400 sem corpo — a rota existe; 404 significaria caminho
errado. Nenhum dado foi lido nem enviado.

**O que ainda não foi provado:** tudo o que depende de credencial: se o token sai, se o filtro
`dataInicio`/`dataFim` usa `dataTransacao` ou `dataInclusao` e se `idTransacao` vem sempre
preenchido (P2-3). Por isso a chamada real continua aberta.

**Aberto:** P2-1/P2-2 (integração e certificado, 👤), P2-3 (diagnóstico e `--dry-run` no sandbox),
P2-11 (ativação em produção, 👤). O padrão de período é hoje; se o dono quiser sobreposição de
alguns dias nas execuções seguintes, é uma linha no comando — decidir depois de saber qual data o
filtro usa (P2-3).

## 2026-11-08 — Bloco de gastos fixos recolhido atrás de um botão

**Pedido do dono (2026-11-08, testando o app):** a lista de gastos fixos empurrava "Abertos" para
baixo, e ele tinha que rolar muito para chegar ao "Paguei"/"Ignorar". Queria um botão que abrisse
só essa lista.

**O que mudou:**
- `templates/previstos.html`: a seção "Gastos fixos" (formulário de cadastro + lista) virou um
  `<details class="bloco-recolhivel">`, fechado por padrão. O `<summary>` é o botão: título à
  esquerda, total do mês à direita. Com isso o total da entrega anterior continua à vista sem
  abrir nada, e a linha `.total-mes` interna saiu (ficaria repetida).
- O bloco abre sozinho quando o formulário de cadastro volta com erro (`{% if form_fixo.errors %}
  open`); sem isso, o erro ficaria escondido atrás do botão.
- `app.css`: `.bloco-recolhivel` com o mesmo desenho de cartão neutro do resto da tela (borda,
  raio, sombra discreta), alvo de 44px, marcador nativo do `<details>` preservado (é a pista de
  que a linha abre). Sem peça visual nova em essência: é o cartão que já existe com cara de botão.
- `financas/test_gastos_fixos.py`: 2 testes novos (bloco fechado no GET; aberto quando o cadastro
  tem erro) e os 2 existentes ajustados para o total no `<summary>`.

**Arquivos:** `templates/previstos.html`, `financas/static/financas/app.css`,
`financas/test_gastos_fixos.py`.

**Testes:** `.venv/bin/python manage.py test` → **189 testes, OK** (linha de base antes da mudança:
187, OK). Sem migration.

**Verificação visual (banco descartável de `/tmp`, servidor em 8010, dado inventado):** a 500px o
resumo renderiza alinhado com os cartões da tela e o total cabe inteiro. O Edge headless do Windows
não aceita janela menor que 500px, então **375px/360px não foram renderizados**: por medida, o
conteúdo do resumo ocupa ~277px dos 335px disponíveis, com folga. Conferir no celular do dono.

**Sobre a ordenação de categorias da rodada anterior:** o pedido de ordem alfabética no seletor
**já estava atendido** pela outra sessão (`_opcoes_de_categoria` em `financas/forms.py`, entregue
23:13). Conferido no HTML servido: as opções saem Cartão, Mercado, Moradia, Saúde, Transporte.
Nada mudou aqui; se o dono ainda via a ordem antiga, era a página carregada antes da troca.

**Aberto:** nada desta entrega.

## 2026-11-08 — Total mensal dos gastos fixos na tela de previstos

**Pedido do dono (2026-11-08, testando o app):** ele quer saber quanto os gastos fixos somam por
mês. A primeira ideia era trocar o card "Previsto em aberto" da tela inicial por um "gasto previsto
x/y"; ao ver as opções, preferiu **manter o card como está** e ter o total na tela de gastos
previstos, "só para ter essa informação em algum lugar".

**O que mudou:**
- `financas/views.py` (view `previstos`): `total_fixos` soma `GastoFixo.valor` dos **ativos** — os
  que geram previsto. Inativo continua na lista como histórico do cadastro, mas não entra no total.
- `templates/previstos.html`: linha fechando a seção "Gastos fixos", com o mesmo `.total-mes` que
  Lançamentos e Relatório já usam (sem peça visual nova). Some quando não há gasto fixo cadastrado.
- Nada mudou na tela inicial: o card "Previsto em aberto" e a leitura `previsto_aberto` continuam.

**Arquivos:** `financas/views.py`, `templates/previstos.html`, `financas/test_gastos_fixos.py`
(3 testes novos: só ativos somam, sem fixo não aparece a linha, pagar o previsto não muda o total).

**Testes:** `.venv/bin/python manage.py test` → **187 testes, OK** (linha de base antes da mudança:
184, OK). Sem migration. Sem verificação visual nova: a linha reusa o `.total-mes` já conferido a
375/360/768/1280 e o rótulo ("Total dos fixos ativos") é mais curto que o de Lançamentos.

**Aberto:** nada desta entrega.

## 2026-11-08 — Categorias em ordem alfabética no seletor

**Pedido do dono (2026-11-08, testando o app):** com muitas categorias, achar a certa na lista do
lançamento ficou confuso; o palpite dele foi ordenar alfabeticamente.

**Causa:** a lista vinha na ordem do banco (`tipo`, `nome`): todas as despesas, depois todas as
receitas. E a comparação do SQLite é byte a byte, então `Água` e `Ótica` caíam **depois de `Z`** e
minúscula vinha depois de maiúscula. Não era ordem alfabética nem dentro de cada bloco.

**O que mudou:**
- `financas/forms.py`: os três seletores de categoria (lançamento novo e edição, gasto fixo e
  previsto avulso) passam por `_opcoes_de_categoria`, que ordena em Python por uma chave que
  **ignora acento e caixa** (`NFKD` + remoção dos diacríticos + `casefold`) e mantém
  "Escolha a categoria" no topo. O `queryset` filtrado continua o mesmo — a validação do POST segue
  recusando categoria inativa ou de tipo errado.
- A lista agora é uma só, A-Z, misturando despesa e receita; o rótulo de cada opção continua
  "Nome (despesa)" / "Nome (receita)", então o tipo não some. Lista curta, ordenar em Python não
  pesa.
- `financas/tests.py`: teste que fixa a ordem (`Água`, `alimentação`, `Aluguel`, …) e a opção vazia.

**Arquivos:** `financas/forms.py`, `financas/tests.py`.
**Testes:** `.venv/bin/python manage.py test` → **184 testes, OK** (linha de base antes da mudança:
183, OK). Sem migration. Sem verificação visual: é `<select>` nativo, mudou só a ordem das opções.
**Aberto:** nada desta entrega. Busca/filtro dentro do seletor não entrou (não foi pedido).

## 2026-11-08 — Descrição opcional no lançamento rápido

**Decisão do dono (2026-11-08, testando o app):** o lançamento tinha só categoria, então dois gastos
da mesma categoria ficavam indistinguíveis na lista. A descrição entra no formulário rápido como
**opcional** (quem lança rápido continua lançando em três campos) e com o rótulo **"Descrição"**,
igual a gastos fixos e previstos.

**O que mudou:**
- `MovimentoRapidoForm` passa a incluir `descricao` (o campo já existia no modelo, `blank=True`,
  `max_length=120`; é o mesmo preenchido pelo gasto fixo e pela importação do Inter). **Sem
  migration.**
- `templates/lancamentos.html` e `templates/editar_movimento.html`: campo depois da categoria, com
  a marca "(opcional)" no rótulo; a edição precisa exibir o campo, senão salvar apagaria a
  descrição existente.
- Mensagens de sucesso do lançar e do editar passam a nomear `descricao or categoria.nome`, o mesmo
  critério que a lista (`templates/lancamentos.html:44`) e o desfazer já usavam.
- `app.css`: regra neutra para `.campo-opcional` (texto de apoio, sem negrito).

**Arquivos:** `financas/forms.py`, `financas/views.py`, `financas/static/financas/app.css`,
`templates/lancamentos.html`, `templates/editar_movimento.html`,
`financas/test_uso_diario.py` (4 testes novos).

**Testes:** `.venv/bin/python manage.py test` → **183 testes, OK** (linha de base antes da mudança:
179, OK). Sem verificação visual nova: o campo reaproveita o `.campo` e o empilhamento já conferidos
a 375/360/768/1280 na revisão de UI do mesmo dia.

**Aberto:** nada desta entrega.

## 2026-11-08 — UI/UX revista: layout espaçado, navegação responsiva e leitura mais clara

**Decisão do dono (2026-11-08):** o sistema inteiro ganha uma revisão visual mantendo claro,
simples e neutro: mais respiro, hierarquia tipográfica, cartões com sombra discreta e uma navegação
que funciona no celular (barra inferior) e no desktop (topo). A regra de 2026-11-02 ("neutro claro,
cor só no número") continua valendo; a cor fica no dinheiro (verde/vermelho) e no ponto da marca.

**O que mudou:**
- `app.css` reescrito com tokens (`:root`) de cor, raio, sombra e espaçamento; tipografia com escala
  e rótulos em caixa alta pequena; listas em cartões com divisórias neutras.
- `base.html`: cabeçalho com marca (ponto + "Finanças") e Sair; no celular a navegação vira barra
  inferior fixa com o item ativo marcado por ponto; no desktop fica no topo, com fundo neutro no
  item ativo (sem filete colorido, G19).
- Tela inicial: saldo em destaque e gasto/previsto lado a lado no desktop; no celular, empilhados.
- Formulários: campos de 44px, botão de largura cheia no celular e largura natural no desktop;
  checkbox com o rótulo como alvo de 44px.
- Mensagens agora têm cor por tipo (`success`, `error`, `info`, `warning`) em vez de tudo verde.
- Estados vazios com contorno tracejado neutro; login centralizado; tema do PWA acompanha o fundo
  claro (`#f6f7f9` no meta e no manifesto).
- Anti-patterns conferidos (G19): sem faixa colorida em aresta, sem gradiente, sem chip de ícone,
  sem pílula grande, sombra discreta em lista.

**Arquivos:** `financas/static/financas/app.css` (reescrito), `templates/base.html`,
`templates/login.html`, `templates/previstos.html` (classe da nota do avulso),
`templates/editar_categoria.html` (classe do tipo), `financas/static/financas/manifest.webmanifest`.

**Testes:** `.venv/bin/python manage.py test` → **179 testes, OK** (sem teste novo; a revisão é
visual). `check` limpo; sem migration.

**Verificação visual (375, 360, 768 e 1280, banco descartável e login no servidor real):** sem
rolagem horizontal em nenhuma largura; navegação inferior no celular e topo no desktop; o alvo da
marca foi corrigido (estava com 26px; agora 44px); os únicos alvos medidos abaixo de 44px são os
checkboxes de 18-20px, cujo rótulo é o alvo real. O login foi conferido nas duas larguras. O
servidor real precisou ser reiniciado para largar o template antigo em cache; o dado não é afetado.

**Aberto:** nada desta entrega.

## 2026-11-08 — Tela de categorias: criar, editar e desativar sem admin

**Decisão do dono (2026-11-08):** a categoria é criada com nome, tipo, "entra no gasto do mês" e
ativa; na edição mudam nome, ativa e "entra no gasto"; o **tipo fica fixo** depois de criada, porque
mudar receita/despesa desalinharia os lançamentos antigos. Categoria não se apaga: desativa (sai dos
formulários, mantém o histórico).

**O que mudou:**
- Tela `/categorias/` com formulário de criação e listas separadas de despesas e receitas, mostrando
  "fora do gasto" e "inativa"; `/categorias/<pk>/editar/` edita nome, ativa e a flag.
- `CategoriaForm` e `CategoriaEdicaoForm`; a edição exclui o tipo e faz a checagem de nome duplicado
  no mesmo tipo (a restrição do banco continua como última defesa).
- Link "Categorias" na navegação; os avisos de "sem categoria" em Lançamentos e Previstos passam a
  apontar para a tela, não para o admin.
- Sem migration: o modelo `Categoria` já existia.

**Arquivos:** `financas/forms.py`, `financas/views.py`, `financas/urls.py`,
`templates/categorias.html` (novo), `templates/editar_categoria.html` (novo), `templates/base.html`,
`templates/lancamentos.html`, `templates/previstos.html`, `financas/test_categorias.py` (novo, 13
testes), `PENDENCIAS.md`, `docs-dev/painel.json`, `AGENTS.md`.

**Testes:** `.venv/bin/python manage.py test` → **179 testes, OK** (166 + 13 novos).

**Verificação visual (375px e 360px, banco descartável):** sem rolagem horizontal; navegação com o
link novo (a barra passa a ocupar duas linhas, com "Sair" na segunda, sem estouro); telas de
categorias e edição conferidas. Os únicos alvos medidos abaixo de 44px são os checkboxes de 20px,
cujo rótulo de 44px é o alvo real.

**Aberto:** nada desta entrega.

## 2026-11-08 — Gastos previstos viram gastos fixos mensais (cadastro + mês gerado)

**Decisões do dono (2026-11-08):** o previsto deixa de ser evento único. O gasto fixo é cadastrado
uma vez (descrição, valor, dia do vencimento, categoria) e cada mês gera o previsto daquele mês.
Editar o cadastro atualiza o previsto do mês corrente **se ele ainda estiver aberto**; mês pago ou
ignorado não muda; os próximos meses nascem com o valor novo. Desativar para de gerar os seguintes
(o mês corrente continua na lista até pagar ou ignorar). O previsto avulso continua como opção
secundária, porque evento único raro é lançado direto em Lançamentos.

**O que mudou:**
- `GastoFixo`: descrição, valor, dia do vencimento (1 a 31, com queda para o último dia do mês),
  categoria, conta, ativo e criado em. `PROTECT` em categoria/conta e no vínculo com o previsto;
  nada é apagado, desativa-se.
- `Previsto` ganhou `fixo` (nulo no avulso) e `competencia` (primeiro dia do mês gerado), com a
  restrição única `(fixo, competencia)`.
- `financas/gastos_fixos.py`: `garantir_previstos_do_mes()` (idempotente, cria o mês de referência
  para cada cadastro ativo) e `atualizar_previsto_do_mes()` (mês corrente aberto acompanha a
  edição). A home e a tela de previstos chamam a geração; a edição atualiza o mês aberto.
- Tela de previstos: seção "Gastos fixos" com formulário e lista (com Editar), "Abertos" com
  Paguei/Ignorar, "Ignorados" com Reabrir e o "Previsto avulso" dentro de um bloco recolhido.
- Admin: `GastoFixo` registrado; `Previsto` mostra o vínculo.

**Arquivos:** `financas/models.py`, `financas/gastos_fixos.py` (novo), `financas/forms.py`,
`financas/views.py`, `financas/urls.py`, `financas/admin.py`,
`financas/migrations/0005_previsto_competencia_gastofixo_previsto_fixo_and_more.py`,
`templates/previstos.html`, `templates/editar_gasto_fixo.html` (novo),
`financas/static/financas/app.css`, `financas/test_gastos_fixos.py` (novo, 16 testes),
`docs-dev/a-codar/01-plano-desenvolvimento.md`, `AGENTS.md`, `PENDENCIAS.md`,
`docs-dev/painel.json`.

**Testes:** `.venv/bin/python manage.py test` → **166 testes, OK** (150 + 16 novos). `check` limpo.

**Verificação visual (375px e 360px, banco descartável `/tmp/gestao-visual/db.sqlite3`):** sem
rolagem horizontal; foco visível; telas: previstos (formulário, lista fixa, abertos, ignorados e o
avulso recolhido) e edição do gasto fixo. A única medida abaixo de 44px é o próprio checkbox
(20×20), cujo alvo real é o rótulo de 44px que o envolve.

**Migration `0005` aplicada no banco real** (autorização do dono em 2026-11-08):
`.venv/bin/python manage.py migrate` → `financas.0005... OK`; `showmigrations` marca `[X] 0005`;
`financas_gastofixo` existe e `financas_previsto` tem `fixo_id` e `competencia`; `check` sem
problemas; nenhum dado apagado (a tabela de previstos estava vazia). O mês é gerado quando o app é
aberto; se um mês passar sem abrir, ele não é recriado para trás (um lançamento manual cobre o
caso). A geração é do mês corrente, não preenche meses futuros.

## 2026-11-08 — Uso diário: editar e desfazer lançamento, ignorar/reabrir previsto e navegar meses

**Decisões do dono (2026-11-08):** o desfazer de lançamento é **cancelar e relançar** e também
**editar direto** (data, valor e categoria); previsto ignorado **volta** para aberto pelo botão
`Reabrir`. A máquina de estados ficou: `Movimento` ativo → cancelado (com quem/quando; o desfazer
não se desfaz; corrigir é desfazer e lançar de novo); `Previsto` aberto → pago (um movimento;
desfazer o movimento reabre) ou aberto → ignorado (sem movimento; reabrir volta). Lançamento
importado do Inter não se edita nem se desfaz: o banco é a fonte. Lançamento vindo de previsto pago
não se edita, para não desalinhar `Previsto.valor` do `Movimento.valor`; o caminho é desfazer o
pagamento e lançar de novo.

**O que mudou:**
- `Movimento` ganhou `cancelado`, `cancelado_em` e `cancelado_por`, com a restrição
  `movimento_cancelado_tem_quem_e_quando`; `Conta.saldo` e todos os totais (tela inicial, gasto do
  mês, listas e relatório) ignoram movimento cancelado. O admin mostra o estado e não edita os
  campos de cancelamento.
- Lançamento rápido ganhou **Data** (nasce hoje, editável); o form aceita data vazia e a view
  completa com hoje, preservando a suíte antiga.
- **Editar** lançamento manual em tela própria (`/lancamentos/<pk>/editar/`), com data, valor e
  categoria; o tipo acompanha a categoria. **Desfazer** (`POST /lancamentos/<pk>/desfazer/`) é
  lógico e idempotente; se o lançamento veio de "Paguei", o previsto volta para aberto.
- **Ignorar** (`POST /previstos/<pk>/ignorar/`) tira o previsto do total em aberto sem criar
  movimento; **Reabrir** (`POST .../reabrir/`) devolve, com lista de ignorados na tela.
- Lançamentos e relatório aceitam `?mes=AAAA-MM` com navegação ‹ › e mês por extenso; mês inválido
  cai no corrente. Movimento desfeito não aparece na lista.
- Ações na tela seguem o alvo de toque de 44px; o CSS usa o mesmo vocabulário neutro da fase 2.
- `ValorBrasileiroField.prepare_value` exibe Decimal com vírgula no formulário de edição.
- A auto-revisão pegou um caso de borda: limpar a data na edição zerava o campo no ModelForm; a
  data original passou a ser guardada antes da validação, com teste próprio.

**Arquivos:** `financas/models.py`, `financas/forms.py`, `financas/views.py`, `financas/urls.py`,
`financas/admin.py`,
`financas/migrations/0004_movimento_cancelado_movimento_cancelado_em_and_more.py`,
`templates/lancamentos.html`, `templates/previstos.html`, `templates/relatorio.html`,
`templates/editar_movimento.html` (novo), `financas/static/financas/app.css`,
`financas/test_uso_diario.py` (novo, 25 testes), `PENDENCIAS.md`, `docs-dev/painel.json`.

**Testes:** `.venv/bin/python manage.py test` → **150 testes, OK** (125 da linha de base pós-rodada
+ 25 novos). `manage.py check` sem problemas.

**Verificação visual (375px e 360px, banco descartável `/tmp/gestao-visual/db.sqlite3`):** sem
rolagem horizontal (`scrollWidth = clientWidth`), nenhum alvo pequeno nas telas conferidas, foco
visível em todos os controles; telas: início, lançamentos, previstos (com ignorados), relatório
(com navegação), lançamentos de outro mês e edição. Dois defeitos achados e corrigidos: "Editar"
com 38,3px de largura e "Voltar para lançamentos" com 19px de altura.

**Migration `0004` aplicada no banco real** (autorização do dono em 2026-11-08):
`.venv/bin/python manage.py migrate` → `financas.0004... OK`; `showmigrations` marca `[X] 0004`;
as colunas `cancelado`, `cancelado_em` e `cancelado_por_id` existem em `financas_movimento`;
`manage.py check` sem problemas. Nenhum dado foi apagado; os movimentos existentes continuam
ativos (`cancelado=False`).

**Aberto:** nada desta entrega. A rodada paralela 2026-11-05-b estava em voo e foi encerrada antes
desta entrega; os arquivos da matriz dela não foram tocados, e a consolidação da rodada nos três
arquivos de rastro ainda não tinha sido feita quando escrevi esta entrada — quem consolidar depois
encaixa em cima (G21), sem reverter.

## 2026-11-05 — P2-10 fechado: migration 0003 aplicada e categorias padrão criadas

**O que mudou:** o dono autorizou a aplicação da migration `0003` no banco real. Ela adicionou
`Categoria.entra_no_gasto` e `Movimento.id_externo`, mais a restrição única
`(conta, id_externo)`. Depois, foram criadas as categorias padrão da importação: "Não
categorizado" (despesa), "Não categorizado" (receita) e "Investimento" (despesa, com
`entra_no_gasto=False`). Nenhum dado existente foi alterado: os movimentos antigos ficaram com
`id_externo` vazio e as categorias antigas com `entra_no_gasto=True`.
**Comando:** `.venv/bin/python manage.py migrate` → `financas.0003... OK`. As categorias foram
criadas por ORM (`get_or_create`), com o resultado `criada=True` nas três.
**Verificação:** `showmigrations` mostra `0003` como aplicada; `manage.py check` sem problemas;
`.venv/bin/python manage.py test` → **68 testes, OK**. O app no banco real voltou a responder com
o código novo.
**Arquivos:** nenhum de código nesta entrada; `PENDENCIAS.md` (P2-10 fechado) e
`docs-dev/rodada-2026-11-05-b/00-briefing.md` (T0 marcado como concluído).
**Aberto:** P2-1/P2-2 (integração e certificado), P2-3 (diagnóstico no sandbox). A rodada
paralela de 5 sessões parte de 68 testes verdes.

## 2026-11-05 — D4 e P2-8 fechados; modelo pronto para a importação do Inter

**Decisões do dono:** **D4** — a v1 lê só a conta **PJ (MEI)**: saldo e extrato. PF, cartão,
boleto de terceiro, posição de investimentos, pagamentos/Pix e Open Finance ficam fora, porque a
API direta não alcança. **P2-8** — importação na conta existente `69 450 604 Vinicius Di Franca
Alarc`; data `dataTransacao` (reserva `dataInclusao`); categoria "Não categorizado" e classificação
manual depois; `idTransacao` em `Movimento.id_externo` como chave antiduplicidade; autoria do
usuário técnico `Inter`; investimento, estorno e cashback importados com categoria própria, e
"Investimento" fora do gasto; a primeira importação começa na data da execução, para não duplicar
os Pix manuais que já estão na conta. Documento completo em
`docs-dev/a-codar/04-decisao-d4-p2-8-importacao.md`.
**O que mudou no código:** `Movimento` ganhou `id_externo` (nulo no lançamento manual) com
restrição única `(conta, id_externo)`; `Categoria` ganhou `entra_no_gasto` (padrão `True`). A tela
inicial e o relatório passaram a filtrar `categoria__entra_no_gasto=True`; o rodapé do relatório
virou "Total de gastos do mês", porque "despesas" ficaria impreciso com investimento fora. O admin
expõe a flag e esconde o id externo do formulário.
**Arquivos:** `financas/models.py`, `financas/views.py`, `financas/admin.py`,
`templates/relatorio.html`, `financas/tests.py` (+6 testes),
`financas/migrations/0003_categoria_entra_no_gasto_movimento_id_externo_and_more.py`,
`PENDENCIAS.md`, `docs-dev/a-codar/04-decisao-d4-p2-8-importacao.md`.
**Testes:** `.venv/bin/python manage.py test` → **68 testes, OK** (62 + 6). `manage.py check` sem
problemas; `makemigrations --check` sem drift.
**Não aplicado:** a migration `0003` está escrita e testada no banco de teste, mas não roda no
banco real sem o "pode" do dono (G3) — item P2-10. As categorias padrão também dependem disso.
**Aberto:** P2-1/P2-2 (criar integração e certificado), P2-3 (diagnóstico no sandbox), P2-10
(aplicar migration e criar categorias). O importador só começa depois desses.

## 2026-11-05 — P4-5 fechado: alvos de toque de 44px

**O que mudou:** os controles que a conferência visual a 375px (s2 do P4-4) apontou como pequenos
passaram ao alvo de 44×44: `.botao-primario` ganhou `min-height` (o "Paguei" compacto ia a 36px de
altura); os links da navegação e o "Sair" viraram `inline-flex` com `min-width`/`min-height` de
44px. O espaçamento entre os links da navegação caiu de 1rem para 0.5rem para os cinco alvos
continuarem numa linha só a 375px e a 360px. Nenhum template mudou; a aparência do texto é a mesma,
só a área clicável cresceu.
**Arquivos:** `financas/static/financas/app.css`.
**Testes:** `.venv/bin/python manage.py test` → 62 testes, **OK** antes e depois. `manage.py check`
sem problemas.
**Verificação:** medição por CDP com viewport real de 375px e cache do navegador desabilitado, nas
quatro telas autenticadas (`/`, `/lancamentos/`, `/previstos/`, `/relatorio/`). Antes, `/previstos/`
tinha 12 alvos pequenos: "Início" 35×28, "Lançamentos" 84×28, "Previstos" 57×30, "Relatório" 57×28,
"Sair" 24×20 e seis "Paguei" 67×36. Depois: **zero** alvos abaixo de 44×44 nas quatro telas, sem
rolagem horizontal (`scrollWidth = 375`) e sem elemento passando da borda. A 360px, também zero.
Evidência em `/tmp/gestao-visual/depois-{inicio,lancamentos,previstos,relatorio}.png` (fora do git).
**Fechado:** P4-5. A remoção do descartável da conferência continua em P4-6, aguardando autorização.

## 2026-11-05 — Rodada paralela (5 sessões)

Cinco itens do `PENDENCIAS.md` trabalhados em sessões paralelas no mesmo repositório, sem commit.
Cada sessão deixou o rastro em `docs-dev/rodada-2026-11-05/`; esta entrada consolida.

**s1 · P4-2 (auditor de referências).** `scripts/auditar-referencias.py` passou a auditar este
repositório: `RAIZES` com os 12 diretórios reais, `docs-dev/guias/*.md` acrescentado ao `ALVOS_DOC`
e correção do falso positivo em que um caminho relativo está ancorado numa base `~/...` citada na
mesma frase (os 3 caminhos do `AGENTS.md` e 3 do briefing). Modo padrão: exit 0, limpo. `--tudo`:
1 achado informativo (`regras/templates/` no briefing, linha 70), menção histórica que a regex não
pega — reportado, não corrigido. `indice_simbolos()` segue vazio (só indexa Java/TS; indexar Python
de `financas/` é melhoria futura). **Arquivos:** `scripts/auditar-referencias.py`. **Testes:** 62 → 62, OK.

**s2 · P4-4 (conferência visual a 375px).** `/previstos/` e `/relatorio/` conferidas a 375px com
SQLite descartável em `/tmp` e dado inventado (o `db.sqlite3` real não foi aberto): `scrollWidth =
375` nas duas, nenhum elemento passando da borda, contraste do valor de despesa 6,5:1 — **ok**, sem
defeito. Nenhum template/CSS alterado. **Arquivos:** `config/settings_visual.py` (novo, descartável,
pode ser removido), screenshots em `/tmp/gestao-visual/`. **Testes:** 62 → 62, OK. **Achado:** alvos
de toque abaixo de 44px ("Paguei" 67×36, nav 28–30px, "Sair" 24×20) — virou P4-5.

**s3 · P3-9 (segundo usuário e PWA, parte técnica).** Entrega HTTP do PWA conferida com o cliente de
teste: `/login/` 200, `/` anônimo 302, manifest 200 `application/manifest+json` com `display:
standalone`, `start_url` e `scope` `/`, ícones 200 medidos em 192×192 e 512×512. Segunda conta criada
com autorização do dono na sessão: usuário `Kethlen` (id 2, ativo, sem admin), **senha ainda não
definida** — ninguém entra até o dono definir. `OPERACAO.md` ganhou o que faltava para o celular
alcançar: IP em vez de localhost, `DJANGO_ALLOWED_HOSTS` no `.env` (hoje não existe `.env`, então o
celular leva `DisallowedHost`) e o firewall do Windows. Checklist de uma semana pronto. **Arquivos:**
`docs-dev/guias/OPERACAO.md`. **Testes:** 62 → 62, OK.

**s4 · P3-3 (dossiê da decisão D6).** Dossiê com 5 opções de exposição (rede de casa, Tailscale,
Cloudflare Tunnel, ngrok, VPS), com os três números do G20 e links datados; recomendação: rede de
casa na v1, Tailscale se quiser sair de casa agora, Cloudflare como plano B, VPS só se o PC não
puder ficar ligado. Nada criado. **Arquivo:** `docs-dev/a-codar/02-decisao-d6-onde-roda.md`.

**s5 · P2-6 (dossiê da decisão D4).** Delimitação com 17 fontes oficiais datadas: a API Banking é
exclusiva de PJ; cobre saldo, extrato (90 dias por consulta), extrato enriquecido, PDF e pagamentos;
ficam de fora conta PF, cartão de crédito, boleto de outra titularidade, investimentos e contas a
pagar; Open Finance não é caminho para app pessoal. A importação preenche `data`, `valor`, `tipo`,
`descricao` e `origem=inter`, mas não `categoria` (obrigatória), `criado_por` nem chave
antiduplicidade; o modelo não tem campo para id externo (próxima rodada). 10 perguntas do dono e 6
pontos só confirmáveis no sandbox. **Arquivo:** `docs-dev/a-codar/03-decisao-d4-escopo-inter.md`.

**Ficou aberto:** P4-4 aguarda o "conferi" do dono; P3-9 aguarda senha da `Kethlen`, `.env` com
`DJANGO_ALLOWED_HOSTS` (P2-9), instalação no celular e uma semana de uso; P3-3 e P2-6 aguardam
decisão do dono com os dossiês na mesa; novos itens P4-5 (alvos de toque) e P4-6 (remover o
descartável). Nada foi commitado.

## 2026-11-03 — Fase 7 iniciada: host do sandbox corrigido

**O que mudou:** `scripts/teste_inter.py` passou a usar o host oficial do sandbox,
`https://cdpj-sandbox.partners.uatinter.co`, conferido no portal do desenvolvedor do Inter.
O `.env.example` agora mostra exemplos de caminho absoluto do WSL para certificado e chave.
**Arquivos:** `scripts/teste_inter.py` (host e comentários), `.env.example`.
**Testes:** o script compila; os hosts de sandbox e produção respondem TLS (GET no token dá 405,
como esperado sem credencial). O script roda e para pedindo as variáveis do `.env`, que não existe.
**Aberto:** criar/preencher `.env` e certificado (P2-1/P2-2), confirmar se a conta é PJ e o
mapeamento da importação (P2-6/P2-8), rodar o diagnóstico (P2-3) e só depois desenhar a importação.

## 2026-11-03 — Fase 6 implementada: segundo login, logout e PWA

**Decisão do dono:** o app é do casal, com uma conta conjunta. As duas contas de login veem todos
os dados; o lançamento registra quem lançou em `criado_por`.
**O que mudou:** logout na navegação (POST), PWA com `manifest.webmanifest`, ícones 192 e 512,
`display: standalone`, `theme-color` e metatags de iOS. Nenhuma mudança de modelo: `criado_por` já
era gravado no lançamento rápido e no pagamento de previsto.
**Arquivos:** `financas/urls.py` (rota `logout`), `templates/base.html` (manifest, metatags,
logout), `financas/static/financas/manifest.webmanifest` (novo), `financas/static/financas/icone-192.png`
e `icone-512.png` (novos), `financas/static/financas/app.css`, `financas/tests.py` (+7 testes).
**Testes:** `.venv/bin/python manage.py test` → 62 testes, **OK**; `manage.py check` sem problemas;
`makemigrations --check` sem mudanças.
**Validação:** testes cobrem logout, autoria do lançamento e do pagamento, as duas contas vendo os
mesmos dados, manifesto com campos/ícones e as metatags no HTML. Smoke test confirmou manifesto e
ícones servidos com o tipo correto.
**Aberto:** P3-9, a verificação de uso real (criar o segundo usuário, instalar o PWA no celular e
usar uma semana). Service worker/offline não entrou: o plano pedia manifest, ícone e `display`.
Em Rede local por HTTP, a instalação pode depender do navegador; HTTPS é assunto da fase 8.

## 2026-11-03 — Fase 5 implementada e validada: relatório por categoria

**O que mudou:** tela nova `/relatorio/` e item "Relatório" na navegação. O relatório mostra as
despesas do mês corrente agrupadas por categoria, com total, percentual sobre o total de despesas
e ordem decrescente. O rodapé repete o total de despesas do mês. Receitas e meses anteriores ficam
fora. Ficou de fora, por não estar no plano: seletor de outro mês.
**Arquivos:** `financas/views.py` (view `relatorio`), `financas/urls.py`, `templates/relatorio.html`
(novo), `templates/base.html` (nav), `financas/templatetags/financas_extra.py` (filtro
`porcentagem`), `financas/static/financas/app.css`, `financas/tests.py` (+6 testes).
**Testes:** `.venv/bin/python manage.py test` → 55 testes, **OK**; `manage.py check` sem problemas;
`makemigrations --check` sem mudanças.
**Validação:** a soma dos totais por categoria é comparada com o total de despesas do mês em teste,
e o relatório exclui receitas e despesas de outro mês. Percentuais são calculados sobre o total de
despesas; com arredondamento de uma casa, a soma dos percentuais pode não fechar 100,0% em casos de
terços, mas a soma dos valores fecha exatamente.
**Aberto:** fase 6 (segundo login e PWA). Conferência visual de `/previstos/` e `/relatorio/` a
375px fica em P4-4, sem bloquear a fase.

## 2026-11-03 — Fase 4 implementada e validada: gastos previstos

**O que mudou:** tela nova `/previstos/` e item "Previstos" na navegação. O formulário cria um
gasto previsto com descrição, vencimento, valor e categoria de despesa; a conta é a padrão e o
tipo é sempre despesa. A lista mostra os previstos abertos por vencimento, cada um com o botão
"Paguei". Ao pagar, o sistema cria exatamente um movimento com a data real de hoje, na conta do
próprio previsto, e marca o previsto como pago. Não há desfazer na v1 (decisão do dono).
**Arquivos:** `financas/forms.py` (`PrevistoForm`), `financas/views.py` (`previstos` e
`pagar_previsto`), `financas/urls.py`, `templates/previstos.html` (novo), `templates/base.html`
(nav), `financas/static/financas/app.css`, `financas/tests.py` (+16 testes), `docs-dev/painel.json`,
`RETRABALHO.md` (novo).
**Testes:** `.venv/bin/python manage.py test` → 49 testes, **OK**; `manage.py check` sem problemas.
**Validação:** os dois critérios do plano são cobertos por teste: previsto pago sai do total em
aberto e entra no gasto do mês; previsto futuro aberto não entra no gasto do mês corrente.
**Correção na revisão:** o "Paguei" não deve depender da conta padrão atual. A primeira versão
filtrava o previsto pela conta padrão, então mudar a conta padrão deixava previstos antigos com
o botão da lista retornando 404. Agora o pagamento usa a conta do próprio previsto e funciona
mesmo sem conta padrão marcada.
**Aberto:** fase 5 (relatório por categoria). A conferência visual da tela nova a 375px fica como
P4-4, sem bloquear a fase.

## 2026-11-03 — Fase 3 implementada: lançamento rápido e lista do mês

**O que mudou:** tela nova `/lancamentos/` com formulário de valor + categoria e lista do mês
corrente agrupada por dia, mais navegação entre Início e Lançamentos. Decisões do dia: conta
padrão nova em `Conta` (só uma pode ser padrão) e total exibido = despesas do mês. O tipo do
movimento vem da categoria escolhida; o valor aceita vírgula ("30,50") e ponto ("30.50").
**Arquivos:** `financas/models.py` (campo `padrao` + constraint), `financas/migrations/0002_...`,
`financas/forms.py` (novo), `financas/views.py` (view `lancamentos`), `financas/urls.py`,
`templates/base.html` (navegação e mensagens), `templates/lancamentos.html` (novo),
`financas/static/financas/app.css`, `financas/admin.py`, `financas/tests.py` (+14 testes).
**Testes:** `.venv/bin/python manage.py test` → 33 testes, **OK**. `manage.py check` sem problemas.
Migração `financas.0002` aplicada no banco local com o "pode" do dono em 2026-11-03, dentro de
transação, sem erro.
**Verificação (P3-8):** em 2026-11-03 o dono marcou a conta padrão no admin e lançou 5 gastos reais
do dia pela tela nova, sem admin; a lista agrupada por dia e o total de despesas bateram. Fase 3
fechada. **Aberto:** fase 4 (gastos previstos com o botão "paguei").

## 2026-11-03 — Fase 2 verificada visualmente e fechada (P3-4 e P3-6)

**O que mudou:** o dono criou o superusuário (P3-4) e fez a conferência visual da tela inicial a
375px de largura, com dados de exemplo lançados pelo admin (P3-6). Os três números bateram com o
esperado: saldo, gasto do mês e previsto em aberto. A fase 2 fecha sem mudança de código.
**Arquivos:** `PENDENCIAS.md` (P3-4 e P3-6 removidos; estado da suíte corrigido para 19 testes),
`docs-dev/painel.json` (fase "Tela inicial" → feito), `AGENTS.md` (estado atual e linha de base).
**Testes:** `.venv/bin/python manage.py test` → 19 testes, **OK**; `manage.py check` sem problemas;
nenhuma migration pendente (rodados na revisão de hoje, antes da conferência visual).
**Aberto:** fase 3 (lançamento rápido). Decisões de conta padrão e local do formulário ainda em aberto.

## 2026-11-02 — Banco local do WSL criado (P3-5 fechado)

**O que mudou:** com o "pode" do dono (G3), o `migrate` criou o `db.sqlite3` local e aplicou
as 18 migrations (17 do Django + `financas.0001_initial`), incluindo as 4 tabelas do app.
Descoberto no caminho: o binário `sqlite3` não existe no WSL, então `manage.py dbshell` falha;
o app não é afetado (o Django usa o driver Python embutido) e nada foi instalado.
**Arquivos:** `PENDENCIAS.md` (P3-5 removido, P3-6 atualizado),
`docs-dev/guias/OPERACAO.md` (nota sobre o `dbshell`; comando "ver o que está rodando"
ainda era o do Windows, `findstr` → `ss`).
**Testes:** não se aplica, só ação de banco autorizada.

## 2026-11-02 — Tela inicial (fase 2 do plano) com os três números

**O que mudou:** a raiz do site virou a tela inicial, protegida por login: saldo, gasto do mês
e previsto em aberto, mobile-first. Leituras fechadas nesta sessão (registradas para a fase 4
não chutar): saldo = saldos iniciais + receitas − despesas de **todas as contas** (regra do
plano); gasto do mês = despesas do mês corrente; previsto em aberto = **só despesas** abertas
(decisão do dono). Estilo com cor só no número (saldo verde quando positivo, vermelho quando
negativo; gasto em vermelho; previsto em cinza), decidido com o dono — o projeto não tem doc
de design (G19). Login usa o `LoginView` do Django com rótulos e erro em pt-BR fixos no
template, porque o WSL não tem o locale pt_BR instalado. Os nomes de URL ganharam namespace
`financas:` (settings atualizado). Ficou de fora o logout: não está na spec da fase e volta
na fase 6.
**Arquivos:** `financas/views.py` (view `inicio`), `financas/urls.py` (novo), `config/urls.py`
(include do app), `templates/base.html`, `templates/inicio.html`, `templates/login.html`,
`financas/static/financas/app.css`, `financas/templatetags/financas_extra.py` (filtro
`dinheiro`), `financas/tests.py` (+11 testes), `PENDENCIAS.md` (P3-6),
`docs-dev/painel.json` (fase em andamento).
**Testes:** `.venv/bin/python manage.py test` → 19 testes, **OK** (8 da linha de base + 11 novos).
**Aberto:** verificação visual da fase (P3-6), que depende do banco local (P3-5) e do
superusuário (P3-4).

## 2026-11-01 — Projeto passa a rodar só no WSL, pelo Dev Valley com o DeepSeek

**O que mudou:** o dono decidiu trazer o projeto para o WSL e codar pelo Dev Valley, com o DeepSeek
(perfil pessoal do Claude Code, para não usar a licença do trabalho). Revoga a decisão "Zed no Windows"
(entrada abaixo). Clonado em `~/Documents/Projetos-pessoais/gestao-financeira`; `.venv` de Linux criado
sem pip (o WSL não tem `python3-venv`; dependência entra com `pip3 --python .venv/bin/python`). Novo
`CLAUDE.md` que importa o `AGENTS.md`; auditor de referências instalado (`scripts/auditar-referencias.py`,
`.claude/auditoria-regras.txt`). Regra 2 ganhou: o assistente lê e escreve código, nunca dado real
(`db.sqlite3`, extrato, `.env`).
**Arquivos:** `AGENTS.md` (ambiente, comandos, regras 2 e 5, fonte das regras), `CLAUDE.md` (novo),
`docs-dev/guias/OPERACAO.md` (WSL e `.venv/bin/python`), `PENDENCIAS.md` (comando do P3-4),
`financas/tests.py` e `scripts/teste_inter.py` (comando no comentário).
**Testes:** `.venv/bin/python manage.py test` → 8 testes, **OK** (no WSL).
**Aberto:** o banco local do WSL não existe ainda (`migrate` espera o dono, G3); ajustar `ALVOS`/`RAIZES`
do auditor e rodá-lo.

## 2026-11-01 — Modelo de dado e linha de base de testes

**O que mudou:** D2, D3 e D5 fechadas como propostas no plano, e o modelo da fase 1 escrito e aplicado.
Conta com `saldo` calculado por soma de movimentos, `Categoria` única por nome e tipo, `Movimento` com
valor positivo e sinal no `tipo`, e `Previsto` com a regra de que "pago" exige movimento. A suíte saiu
do zero para 8 testes.
**Arquivos:** `financas/models.py` (4 modelos), `financas/admin.py` (admin como tela provisória, com
`criado_por` vindo da sessão), `financas/migrations/0001_initial.py`, `financas/tests.py` (8 testes),
`PENDENCIAS.md` (D2, D3 e D5 fechadas; P3-4 aberto para o superusuário), `AGENTS.md` (estado e regra
de testes).
**Testes:** `.venv/Scripts/python manage.py test` → 8 testes, **OK**. `manage.py check` sem problemas.
`migrate` aplicou `financas.0001_initial` e as 4 tabelas existem no banco.
**Aberto:** criar o superusuário (P3-4) e a tela inicial (fase 2).

## 2026-11-01 — Esqueleto do Django rodando

**O que mudou:** D1 fechado em Django. Projeto `config` e app `financas` criados na raiz, SQLite com
as migrations do Django aplicadas, admin disponível. O modelo de dado segue vazio de propósito: ele
depende de D2, D3 e D5. Também entrou o `docs-dev/guias/OPERACAO.md` (G14), que passou a fazer sentido
porque agora existe servidor para subir.
**Arquivos:** `manage.py`, `config/settings.py` (segredo lido do `.env` ou de `.django-secret`, nunca
do código; `pt-br`, `America/Sao_Paulo`, login obrigatório), `config/urls.py`, `financas/`,
`requirements.txt` (`django~=5.2`, instalado 5.2.18), `.gitignore` (`.django-secret`),
`docs-dev/guias/OPERACAO.md`, `AGENTS.md` (stack e como rodar), `PENDENCIAS.md` (P2-4 fechado,
estado do sistema atualizado).
**Testes:** `manage.py check` sem nenhum problema; `manage.py migrate` aplicou 17 migrations do
Django. Não existe suíte própria ainda, e nenhum teste foi escrito nesta entrega.
**Aberto:** modelo de dado (D2, D3, D5), segundo login (D5) e a primeira tela.

## 2026-11-01 — Plano de desenvolvimento da v1

**O que mudou:** o projeto deixou de ter só uma fase de integração e passou a ter um plano de produto.
A decisão importante é de ordem: **o Inter saiu do caminho crítico**. O app nasce com lançamento
manual e a integração entra como fase 7, alimentando dados, não bloqueando o resto.
**Arquivos:** `docs-dev/a-codar/01-plano-desenvolvimento.md` (novo, 8 fases com verificação por fase,
modelo de dado proposto e as 4 decisões da fase 0), `docs-dev/painel.json` (plano novo), `PENDENCIAS.md`
(D1 e D2 com recomendação; itens do Inter marcados como pausados até a fase 7).
**Testes:** não se aplica, só documentação.
**Aberto:** as decisões da fase 0 (D1, D2, D3, D5), que travam o modelo de dados.

## 2026-11-01 — Investigação do portal Sandbox e do host da API

**O que mudou:** descoberto por que o `/sandbox` não abre e um problema maior, que travaria o teste de
qualquer jeito. Registrar não é corrigir: o script segue intocado, porque o host novo não foi conferido
na doc oficial (G1).
**Achados:** (1) o Sandbox só está disponível das 8h às 20h, de segunda a sexta, e exige login da
**Comunidade Inter**, não do Internet Banking PJ; (2) `cdpj-sandbox.partners.bancointer.com.br`, que o
script usa, **não resolve em DNS**; `cdpj-sandbox.partners.uatinter.co` resolve.
**Arquivos:** `PENDENCIAS.md` (P2-1 reescrito, P2-7 criado). Nenhum código alterado.
**Testes:** `nslookup`/`Resolve-DnsName` nos dois hosts do sandbox e no de produção; leitura das páginas
oficiais `/sandbox`, `/docs/sandbox/sobre-este-portal` e `/docs/sandbox/como-testar-aplicacao`.
**Aberto:** P2-7, confirmar o host na página Referências e só então corrigir `BASE_URLS`.

## 2026-11-01 — Decisão: Zed no Windows para projetos pessoais

**O que mudou:** fechada a dúvida de ambiente, e ela não é divergência. O WSL2 (Ubuntu 24.04)
existe para os projetos da CNR e para o Claude Code; os projetos pessoais, incluindo este, rodam
no Windows pelo Zed, com `.venv` local. O item P3-4 saiu do `PENDENCIAS.md`.
**Arquivos:** `AGENTS.md` (seção de ambiente reescrita como decisão), `PENDENCIAS.md` (P3-4 fechado).
**Testes:** não se aplica, mudança de documentação.
**Aberto:** nada novo.

## 2026-11-01 — Controle de contexto no padrão da casa

**O que mudou:** o projeto passou a ter rastro, não só um briefing: instruções do repositório,
memória, rastreador único de pendências e o painel de fases. O `BRIEFING.md` deixou a raiz e virou
`docs-dev/a-codar/briefing-descoberta.md`, que é o lugar de decisão fechada e ainda não codada (G7).
**Arquivos:** `AGENTS.md` (novo, instruções do projeto e resumo dos guardrails que incidem aqui),
`PROGRESS.md` (novo), `PENDENCIAS.md` (novo, D1–D6 e os bloqueios da fase 1), `docs-dev/painel.json`
(novo, fase 1 sem nenhuma etapa concluída), `docs-dev/a-codar/briefing-descoberta.md` (movido de
`BRIEFING.md` com `git mv`, sem perda de conteúdo além do cabeçalho, que aponta para os novos donos
do estado).
**Testes:** nenhum código executado; mudança só de documentação.
**Aberto:** `docs-dev/guias/OPERACAO.md` espera existir back ou front para subir (P4-1);
auditor de referências G12/G16 ainda não instalado (P4-2).

## 2026-11-01 — Sessão anterior: repositório, ambiente e teste de conexão

**O que mudou:** repositório privado criado e publicado; ambiente Python montado no projeto; script
de diagnóstico da API do Inter escrito. Nenhum código de aplicação ainda, e o script **nunca rodou**.
**Arquivos:** `.gitignore` (bloqueia `.env`, `*.pem`, `*.pfx`, `*.p12`, `*.key`, `certs/`, `secrets/`),
`.gitattributes` (LF), `requirements.txt` (`requests`, `python-dotenv`), `.env.example` (formato das
variáveis, sem valor), `scripts/teste_inter.py` (mTLS → token → saldo → extrato dos últimos 30 dias,
não grava nada em disco).
**Testes:** nada rodado. Falta o certificado, que só o dono baixa.
**Aberto:** ver `PENDENCIAS.md`, itens P2-1 a P2-3.

## 2026-11-01 — Descoberta do produto

**O que mudou:** fechado o entendimento de produto, com as decisões D1–D6 ainda em aberto.
**Arquivos:** `docs-dev/a-codar/briefing-descoberta.md` (registro completo da conversa, perguntas e
respostas originais).
**Testes:** não se aplica.
**Aberto:** D1–D6, registradas em `PENDENCIAS.md`.
