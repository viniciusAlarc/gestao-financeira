# gestao-financeira — Pendências

> Rastreador **único** (guardrail G6). Se está aberto, está aqui.
> Se não está aqui, não está aberto. Item resolvido sai da lista (o registro fica no `PROGRESS.md`).

**Dono:** 👤 decisão do usuário · 💻 código · 🖥️ servidor/infra

## 🧭 Estado do sistema

| Peça             | Onde está                  | Estado                          |
| ---------------- | -------------------------- | ------------------------------- |
| Backend Django   | `manage.py`, `config/`     | rodando, com os modelos de finanças e da rotina |
| Banco            | `db.sqlite3` (fora do git) | PC e servidor: 0001 a 0014 aplicadas (`0014_nome_exibicao_vinicius`) |
| Modelo de dado   | `financas/models.py`       | pronto, com `id_externo` e `entra_no_gasto`; `Tarefa` e `ConclusaoTarefa` da rotina (22/11), com os dias da semana (29/11) e horário opcional (08/12); `EntradaFixa` da renda fixa (22/11); `GastoFixo` e `Previsto` unificados com `natureza` (`fixo`/`variavel`), `valor_pago` e vencimento opcional (15/12; `Destinacao`/`PlanoDestinacao` mantidas no banco só para histórico) |
| Suíte de testes  | `financas/tests.py` + arquivos por assunto | 494 testes em 16/12, todos verdes (linha de base 490 + 4 novos de paginação e parcial HTMX em Lançamentos) |
| Tela inicial     | `financas/views.py`, `templates/inicio.html`, `financas/static/financas/inicio.css` | F2 em 28/11 + unificação de 15/12: saldo herói, "Livre no mês" com a conta por extenso (usando `valor_pago` nos variáveis já pagos), "Falta pagar" somando fixos e variáveis abertos, "Gasto realizado", prévia "Para onde foi" e próximas 5 contas no desktop |
| Lançamentos      | `financas/views.py`, `templates/lancamentos.html`, `templates/detalhe_movimento.html`, `financas/static/financas/lancamentos.css` | F4 em 28/11: lista primeiro, formulário atrás do "+" (`?novo=1` no celular, painel no desktop) com Valor, Categoria e Data e a descrição em detalhes; a linha inteira abre a edição/detalhe, com o desfazer lá; total "Gasto realizado" alinhado à home e ao Relatório (D-UX-5); o lançamento importado e ativo ganha categoria e descrição na tela de detalhe, sem mexer no valor e na data (29/11); sem descrição, a categoria não se repete na meta (30/11) |
| Mês              | `financas/views.py`, `templates/previstos.html`, `templates/_painel_mes.html`, `templates/editar_previsto.html`, `financas/static/financas/mes.css`, `financas/static/financas/navegacao.js` | F3 em 28/11 + unificação de 15/12 + ações por item em 29/12: ordem entradas → gastos previstos (fixos e variáveis juntos, diferenciados pela tag `Variável`) → livre; um único "+" com quatro escolhas (`?novo=`); grupos Atrasadas, Esta semana, Mais tarde, Sem data e Pagas; check direto nos fixos e campo inline de `valor_pago` nos variáveis (riscado ao pagar); **menu ao segurar (celular), botão discreto `⋯` e clique direito (PC) abrindo folha de ações (Editar, Desativar e Excluir de vez com aviso de histórico e bloqueio se houver lançamento vinculado; editar/excluir parcela individual)**; "Gerenciar cadastros" em `/previstos/cadastros/` listando fixos, variáveis e entradas com edição, desativação e exclusão |
| Relatório        | `financas/views.py`, `templates/relatorio.html` | implementado; navegação de mês (08/11) |
| Categorias       | `financas/views.py`, `templates/categorias.html` | criar, editar e desativar, tipo fixo e opção de gasto só nas despesas (26/12) |
| Contas           | `financas/views.py`, `templates/contas.html`, `templates/editar_conta.html` | F5 em 28/11: listar, criar, editar e marcar a conta padrão; saldo de hoje calculado; os avisos de Lançamentos e Mês apontam para cá, não para o admin |
| Rotina           | `financas/views.py`, `financas/rotina.py`, `templates/rotina.html`, `templates/_painel_rotina.html`, `templates/_campo_dias_semana.html` | tarefas por pessoa, check diário com histórico e escrita na rotina de qualquer perfil real (29/11; o usuário técnico da importação saiu do seletor; a Kethlen aparece mesmo sem senha); calendário do mês com quatro níveis de cor (27/11); cores mais vivas com contraste AA (28/11); a lista vem primeiro e "Nova tarefa" fica atrás do "+" (F5); cada tarefa escolhe os dias da semana, os dias fora dela ficam neutros e a seção "Outros dias" guarda o Editar (29/11); horário opcional nas tarefas, ordenação por horário primeiro e destaque "Atrasada" quando passa da hora em aberto (08/12, `0012` aplicada no PC); **lista única com seletor de data (setas, campo de data e clique no calendário) e check/desmarcar em tempo real via HTMX atualizando lista e cor do calendário (16/12)**; 0007 aplicada no PC em 25/11, 0011 no PC e no servidor em 29/11 e 0012 no PC em 08/12 |
| UI/UX            | `templates/`, `financas/static/financas/` | Revisão de 15/12 aplicada localmente. Verde profundo, “+ Lançar” no cabeçalho, planejamento compartilhado entre Início e Mês, barras proporcionais e páginas responsivas conferidas no Chromium de 320 a 1280 px. |
| Segundo login    | admin do Django            | no servidor; uso a dois em andamento (P3-9 encerrada em 2026-11-20) |
| PWA              | `financas/static/financas/` | manifest e ícones conferidos; tema `#1e3a28` e fundo `#f1eee6` da direção C (26/11); instalação no celular faz parte do uso a dois (P3-9 encerrada em 2026-11-20) |
| Integração bancária | `financas/pluggy_api.py`, `importacao_pluggy.py`, `importar_pluggy`, `.github/workflows/importar-pluggy.yml` | **Pluggy (Pluggy Passport / Meu Pluggy) multi-conta em produção (26/12)** — cada CPF usa o próprio acesso à API no Pluggy Passport, configurado via `PLUGGY_CONEXOES` + `PLUGGY_<NOME>_*` no `.env` (compatível com o modo legado de 1 conta via `IMPORT_CONTA`). Importação automática validada 4x/dia no GitHub Actions (`POST /tarefas/importar-pluggy/`, 07:00, 12:00, 17:00 e 22:00 BRT), sem que a falha de uma conta trave a outra. `Origem.EFI` e o histórico importado ficam no banco (G3) |
| Produção          | PythonAnywhere (conta `viniciusapps`) | **no ar** em https://viniciusapps.pythonanywhere.com; conta, categorias e gastos fixos importados em 2026-11-17; uso real a dois em andamento (P3-9 encerrada em 2026-11-20) |

## P1 — Crítico (bloqueia uso ou expõe dado)

| ID  | Dono | Item        | Aberto em |
| --- | ---- | ----------- | --------- |
| P1-LOG | 👤 | Publicar a correção do log da importação (workflow no GitHub e código no servidor), conferir que uma execução nova só mostra `HTTP 200` e apagar as execuções antigas, que ainda mostram nome e número da conta. Fase 0 do [plano 07](docs-dev/a-codar/07-app-para-outras-pessoas.md). | 29/12/2026 |

## P2 — Alto (retrabalho garantido se ignorado)

| ID    | Dono | Item        | Aberto em |
| ----- | ---- | ----------- | --------- |
| P2-24 | 👤 | Publicar o endpoint `GET /api/muse/financial-summary/` no PythonAnywhere, gerar e colocar `MUSE_TOKEN` no `.env` do servidor e configurar o conector + agendamento semanal no Muse | 2026-12-15 |
| P2-25 | 👤 | Publicar a ampliação da [rotina do Muse](docs-dev/guias/muse-rotina.md), atualizar as instruções e conferir ontem, os dois perfis e a confirmação de exclusão. Integração original já validada. | 23/12/2026 |
| P2-26 | 👤 | Publicar e configurar a [categorização pelo Muse](docs-dev/guias/muse-categorias.md), testar caso claro e ambíguo no WhatsApp e ativar a consulta diária. | 23/12/2026 |
| P2-28 | 👤 | Publicar o suporte ao segundo Muse e conferir as quatro consultas e o perfil padrão da segunda integração no WhatsApp. | 26/12/2026 |
| P2-29 | 👤 | Publicar a recategorização de lançamentos em `/api/muse/management/`, atualizar as instruções do Muse (`docs-dev/guias/muse-gestao.md`) e testar a troca de categoria de um lançamento já categorizado no WhatsApp. | 26/12/2026 |
| P2-30 | 💻 | Codar as Fases 1 a 4 do [plano 07](docs-dev/a-codar/07-app-para-outras-pessoas.md) (app para outras pessoas, com atualização automática). Decisões D1 a D6 fechadas. | 29/12/2026 |

## P3 — Médio

| ID  | Dono | Item        | Aberto em |
| --- | ---- | ----------- | --------- |
| Contas e parcelas | 👤 | Conferir no celular a leitura dos saldos, a conta em Lançamentos e o cadastro parcelado na aba Mês. | 26/12/2026 |
| Metas anuais | 👤 | No deploy, aplicar a migration `0015_metaanual` no servidor (validado localmente em 26/12). | 26/12/2026 |
| Ações na tela Mês | 👤 | Conferir no celular o gesto de segurar, o botão `⋯`, a edição de parcela e a exclusão/desativação (com aviso de histórico) na tela Mês e em Cadastros; após deploy, rodar `collectstatic --noinput` e Reload. | 29/12/2026 |
| Categorias | 👤 | Conferir na vila se a opção de gasto aparece só nas despesas. | 26/12/2026 |
| Consultas da Rotina | 💻 | Investigar as 6 consultas da Rotina diante do limite de 5 em `test_rotina_usa_no_maximo_5_queries`. | 26/12/2026 |

## P4 — Baixo / melhoria

| ID  | Dono | Item        | Aberto em |
| --- | ---- | ----------- | --------- |
| —   | —    | nada aberto | —         |
