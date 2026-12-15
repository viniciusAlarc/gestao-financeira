# gestao-financeira — Pendências

> Rastreador **único** (guardrail G6). Se está aberto, está aqui.
> Se não está aqui, não está aberto. Item resolvido sai da lista (o registro fica no `PROGRESS.md`).

**Dono:** 👤 decisão do usuário · 💻 código · 🖥️ servidor/infra

## 🧭 Estado do sistema

| Peça             | Onde está                  | Estado                          |
| ---------------- | -------------------------- | ------------------------------- |
| Backend Django   | `manage.py`, `config/`     | rodando, com os modelos de finanças e da rotina |
| Banco            | `db.sqlite3` (fora do git) | PC: 0001 a 0012 aplicadas (`0012_tarefa_horario` em 08/12); servidor: 0001 a 0011 aplicadas em 29/11 (aguardando deploy/migrate da `0012`) |
| Modelo de dado   | `financas/models.py`       | pronto, com `id_externo` e `entra_no_gasto`; `Tarefa` e `ConclusaoTarefa` da rotina (22/11), com os dias da semana (29/11) e horário opcional (08/12); `EntradaFixa` da renda fixa (22/11); `Destinacao` e `PlanoDestinacao` do gasto variável (26/11) |
| Suíte de testes  | `financas/tests.py` + arquivos por assunto | 461 testes em 15/12, todos verdes (linha de base 450 + 11 novos do endpoint do Muse) |
| Tela inicial     | `financas/views.py`, `templates/inicio.html`, `financas/static/financas/inicio.css` | F2 em 28/11: saldo herói, "Livre no mês" com a conta por extenso, "Falta pagar" e "Gasto realizado" em linhas, prévia "Para onde foi" (5 categorias; 3 no celular), próximas 5 contas no desktop e "Primeiros passos" no estado vazio; o primeiro passo leva a Contas e Categorias (F5); **o saldo soma só contas ativas e o botão "Atualizar agora" fica na seção do saldo (29/11)** |
| Lançamentos      | `financas/views.py`, `templates/lancamentos.html`, `templates/detalhe_movimento.html`, `financas/static/financas/lancamentos.css` | F4 em 28/11: lista primeiro, formulário atrás do "+" (`?novo=1` no celular, painel no desktop) com Valor, Categoria e Data e a descrição em detalhes; a linha inteira abre a edição/detalhe, com o desfazer lá; total "Gasto realizado" alinhado à home e ao Relatório (D-UX-5); o lançamento importado e ativo ganha categoria e descrição na tela de detalhe, sem mexer no valor e na data (29/11); sem descrição, a categoria não se repete na meta (30/11) |
| Mês              | `financas/views.py`, `templates/previstos.html`, `financas/static/financas/mes.css` | F3 em 28/11: ordem entradas → gastos fixos → gastos variáveis → livre; um único "+" com quatro escolhas (`?novo=`); gastos fixos agrupados por urgência (Atrasadas, Esta semana, Mais tarde, Pagas); "Gerenciar cadastros" em tela própria (`/previstos/cadastros/`); check "Pago", "Recebido" e o rodapé do livre |
| Relatório        | `financas/views.py`, `templates/relatorio.html` | implementado; navegação de mês (08/11) |
| Categorias       | `financas/views.py`, `templates/categorias.html` | criar, editar e desativar; tipo fixo e "fora do gasto" (08/11) |
| Contas           | `financas/views.py`, `templates/contas.html`, `templates/editar_conta.html` | F5 em 28/11: listar, criar, editar e marcar a conta padrão; saldo de hoje calculado; os avisos de Lançamentos e Mês apontam para cá, não para o admin |
| Rotina           | `financas/views.py`, `financas/rotina.py`, `templates/rotina.html`, `templates/_campo_dias_semana.html` | tarefas por pessoa, check diário com histórico e escrita na rotina de qualquer perfil real (29/11; o usuário técnico da importação saiu do seletor; a Kethlen aparece mesmo sem senha); calendário do mês com quatro níveis de cor e detalhe do dia (27/11); cores mais vivas com contraste AA (28/11); a lista vem primeiro e "Nova tarefa" fica atrás do "+" (F5); cada tarefa escolhe os dias da semana, os dias fora dela ficam neutros e a seção "Outros dias" guarda o Editar (29/11); **horário opcional nas tarefas, ordenação por horário primeiro e destaque "Atrasada" quando passa da hora em aberto (08/12, `0012` aplicada no PC)**; 0007 aplicada no PC em 25/11, 0011 no PC e no servidor em 29/11 e 0012 no PC em 08/12 |
| UI/UX            | `templates/`, `financas/static/financas/` | Revisão de 15/12 aplicada localmente. Verde profundo, “+ Lançar” no cabeçalho, planejamento compartilhado entre Início e Mês, barras proporcionais e páginas responsivas conferidas no Chromium de 320 a 1280 px. |
| Segundo login    | admin do Django            | no servidor; uso a dois em andamento (P3-9 encerrada em 2026-11-20) |
| PWA              | `financas/static/financas/` | manifest e ícones conferidos; tema `#1e3a28` e fundo `#f1eee6` da direção C (26/11); instalação no celular faz parte do uso a dois (P3-9 encerrada em 2026-11-20) |
| Integração bancária | `financas/pluggy_api.py`, `importacao_pluggy.py`, `importar_pluggy`, `.github/workflows/importar-pluggy.yml` | **Pluggy (Meu Pluggy) com suporte a múltiplas conexões (14/12)** — cada CPF usa o próprio login no Meu Pluggy, configurado via `PLUGGY_CONEXOES` + `PLUGGY_<NOME>_*` no `.env` (compatível com o modo legado de 1 conta via `IMPORT_CONTA`). A importação roda direto do app pelo botão **"Atualizar agora"** (`POST /atualizar-pluggy/`, últimos 7 dias) e pela rotina 2x/dia no GitHub Actions (`POST /tarefas/importar-pluggy/`), sem que a falha de uma conta trave a outra. `Origem.EFI` e o histórico importado ficam no banco (G3) |
| Produção          | PythonAnywhere (conta `viniciusapps`) | **no ar** em https://viniciusapps.pythonanywhere.com; conta, categorias e gastos fixos importados em 2026-11-17; uso real a dois em andamento (P3-9 encerrada em 2026-11-20) |

## P1 — Crítico (bloqueia uso ou expõe dado)

| ID  | Dono | Item        | Aberto em |
| --- | ---- | ----------- | --------- |
| —   | —    | nada aberto | —         |

## P2 — Alto (retrabalho garantido se ignorado)

| ID    | Dono | Item        | Aberto em |
| ----- | ---- | ----------- | --------- |
| P2-22 | 🖥️ | Aplicar a migration `0012_tarefa_horario` no servidor após o deploy (já aplicada no banco do PC em 08/12) | 2026-12-08 |
| P2-23 | 👤 | Conectar os dois bancos (Vinícius e Kethlen) em contas separadas no Meu Pluggy, preencher `PLUGGY_CONEXOES` no `.env` (PC e servidor), testar `importar_pluggy --dry-run` e validar o botão "Atualizar agora" após o deploy | 2026-12-14 |
| P2-24 | 👤 | Publicar o endpoint `GET /api/muse/financial-summary/` no PythonAnywhere, gerar e colocar `MUSE_TOKEN` no `.env` do servidor e configurar o conector + agendamento semanal no Muse | 2026-12-15 |

## P3 — Médio

| ID  | Dono | Item        | Aberto em |
| --- | ---- | ----------- | --------- |
| —   | —    | nada aberto | —         |

## P4 — Baixo / melhoria

| ID  | Dono | Item        | Aberto em |
| --- | ---- | ----------- | --------- |
| —   | —    | nada aberto | —         |
