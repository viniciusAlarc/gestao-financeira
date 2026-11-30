# gestao-financeira — Pendências

> Rastreador **único** (guardrail G6). Se está aberto, está aqui.
> Se não está aqui, não está aberto. Item resolvido sai da lista (o registro fica no `PROGRESS.md`).

**Dono:** 👤 decisão do usuário · 💻 código · 🖥️ servidor/infra

## 🧭 Estado do sistema

| Peça             | Onde está                  | Estado                          |
| ---------------- | -------------------------- | ------------------------------- |
| Backend Django   | `manage.py`, `config/`     | rodando, com os modelos de finanças e da rotina |
| Banco            | `db.sqlite3` (fora do git) | PC e servidor: 0001 a 0011 aplicadas em 29/11 (o deploy aplicou 0007 a 0011 no servidor) |
| Modelo de dado   | `financas/models.py`       | pronto, com `id_externo` e `entra_no_gasto`; `Tarefa` e `ConclusaoTarefa` da rotina (22/11), com os dias da semana da tarefa (29/11); `EntradaFixa` da renda fixa (22/11); `Destinacao` e `PlanoDestinacao` do gasto variável (26/11) |
| Suíte de testes  | `financas/tests.py` + arquivos por assunto | 443 testes em 30/11, todos verdes (os 67 da Pluggy saíram com a remoção; entraram 5 do botão "Atualizar agora", 2 do saldo só com contas ativas, 10 do lançamento importado, contando os 2 da meta, e 2 da categoria automática do Pix recebido); a rotina tem 82 (24 dos dias da tarefa + 26 do histórico + 31 da lista/check com os perfis reais + 1 da Kethlen sem senha); entre os demais, 6 de Contas, 8 da F4, 10 da F3, 6 da F2, 7 da F1, 89 da Efí, 2 do celular, 18 de destinações e 1 de recebido; linha de base da rotina: 233 |
| Tela inicial     | `financas/views.py`, `templates/inicio.html`, `financas/static/financas/inicio.css` | F2 em 28/11: saldo herói, "Livre no mês" com a conta por extenso, "Falta pagar" e "Gasto realizado" em linhas, prévia "Para onde foi" (5 categorias; 3 no celular), próximas 5 contas no desktop e "Primeiros passos" no estado vazio; o primeiro passo leva a Contas e Categorias (F5); **o saldo soma só contas ativas e o botão "Atualizar agora" fica na seção do saldo (29/11)** |
| Lançamentos      | `financas/views.py`, `templates/lancamentos.html`, `templates/detalhe_movimento.html`, `financas/static/financas/lancamentos.css` | F4 em 28/11: lista primeiro, formulário atrás do "+" (`?novo=1` no celular, painel no desktop) com Valor, Categoria e Data e a descrição em detalhes; a linha inteira abre a edição/detalhe, com o desfazer lá; total "Gasto realizado" alinhado à home e ao Relatório (D-UX-5); o lançamento importado e ativo ganha categoria e descrição na tela de detalhe, sem mexer no valor e na data (29/11); sem descrição, a categoria não se repete na meta (30/11) |
| Mês              | `financas/views.py`, `templates/previstos.html`, `financas/static/financas/mes.css` | F3 em 28/11: ordem entradas → gastos fixos → gastos variáveis → livre; um único "+" com quatro escolhas (`?novo=`); gastos fixos agrupados por urgência (Atrasadas, Esta semana, Mais tarde, Pagas); "Gerenciar cadastros" em tela própria (`/previstos/cadastros/`); check "Pago", "Recebido" e o rodapé do livre |
| Relatório        | `financas/views.py`, `templates/relatorio.html` | implementado; navegação de mês (08/11) |
| Categorias       | `financas/views.py`, `templates/categorias.html` | criar, editar e desativar; tipo fixo e "fora do gasto" (08/11) |
| Contas           | `financas/views.py`, `templates/contas.html`, `templates/editar_conta.html` | F5 em 28/11: listar, criar, editar e marcar a conta padrão; saldo de hoje calculado; os avisos de Lançamentos e Mês apontam para cá, não para o admin |
| Rotina           | `financas/views.py`, `financas/rotina.py`, `templates/rotina.html`, `templates/_campo_dias_semana.html` | tarefas por pessoa, check diário com histórico e escrita na rotina de qualquer perfil real (29/11; o usuário técnico da importação saiu do seletor; a Kethlen aparece mesmo sem senha, P3-9); calendário do mês com quatro níveis de cor e detalhe do dia (27/11); cores mais vivas com contraste AA (28/11); a lista vem primeiro e "Nova tarefa" fica atrás do "+" (F5); cada tarefa escolhe os dias da semana, os dias fora dela ficam neutros e a seção "Outros dias" guarda o Editar (29/11); 0007 aplicada no PC em 25/11 e 0011 em 29/11; falta publicar e aplicar a 0011 no servidor (P2-22/P2-31) |
| UI/UX            | `financas/static/financas/app.css`, `templates/base.html`, `financas/static/financas/navegacao.css`, `financas/static/financas/inicio.css`, `financas/static/financas/mes.css`, `financas/static/financas/lancamentos.css` | direção C "Verde profundo" aplicada em 2026-11-26 (faixa verde do saldo, serifa nos títulos e números, cartões de linha fina, listas por fio); substitui a A, que segue registrada no `DESIGN.md`; **F1 a F6 da reestruturação de UX concluídas no código em 29/11** (glossário, subtítulos, botão "+ Lançar", novo Início, novo Mês, novo Lançamentos, Contas/Ajustes e Rotina com lista primeiro); a revisão do celular tirou o Relatório duplicado da barra e pôs o FAB abaixo do "Mais" (29/11); falta a conferência visual no celular (P3-13/P3-16); calendário da rotina com a escala mais viva (28/11) |
| Segundo login    | admin do Django            | no servidor; uso a dois em andamento (P3-9 encerrada em 2026-11-20) |
| PWA              | `financas/static/financas/` | manifest e ícones conferidos; tema `#1e3a28` e fundo `#f1eee6` da direção C (26/11); instalação no celular faz parte do uso a dois (P3-9 encerrada em 2026-11-20) |
| Integração bancária | `financas/efi_api.py`, `importacao_efi.py`, `importar_efi`, `scripts/efi_coletor.py` | **Efí no ar, Pluggy removida em 29/11** — Fases 1 a 5 concluídas: credencial de homologação e de produção validadas, corte no PC e no servidor com 1 Pix real importado, saldo de 121,33 conferido pelo dono, endpoint e coletor ativos e cliente/importador/comando/testes/workflow da Pluggy apagados. A coleta roda pelo botão "Atualizar agora" no app ou à mão no Actions (o agendamento de 30 min saiu). O histórico importado pela Pluggy fica (G3). O Pix recebido do Efí não traz o pagador (payload só com `endToEndId`, `valor`, `chave` e `horario`), então a descrição cai em "Pix recebido", a categoria ativa que começa com "Pix recebid" é usada automaticamente quando existe, e o dono categoriza o resto na tela de detalhe. Falta o envelope dos enviados em homologação (Fase 3 parcial) |
| Produção          | PythonAnywhere (conta `viniciusapps`) | **no ar** em https://viniciusapps.pythonanywhere.com; conta, categorias e gastos fixos importados em 2026-11-17; uso real a dois em andamento (P3-9 encerrada em 2026-11-20) |

## P1 — Crítico (bloqueia uso ou expõe dado)

| ID  | Dono | Item        | Aberto em |
| --- | ---- | ----------- | --------- |
| —   | —    | nada aberto | —         |

## P2 — Alto (retrabalho garantido se ignorado)

| ID    | Dono | Item        | Aberto em |
| ----- | ---- | ----------- | --------- |
| —   | —    | nada aberto | —         |

## P3 — Médio

| ID    | Dono | Item        | Aberto em |
| ----- | ---- | ----------- | --------- |
| P3-13 | 👤   | Conferir no celular a aba Rotina (criar com os dias da semana, marcar e desmarcar o check, a seção "Outros dias" com o Editar, criar e gerenciar a rotina do outro perfil sem o usuário técnico no seletor, o calendário do histórico com as cores novas e os dias fora da tarefa neutros, as setas de mês e o detalhe do dia) e a barra de seis abas a 360 e 375px | 2026-11-25 |
| P3-16 | 👤   | Conferir no celular a direção C e a F1 a F6 da UX (faixa verde do saldo, novo Início, botão "+ Lançar", subtítulos de Mês e Relatório, novo Lançamentos com a lista primeiro e o formulário no "+", novo Mês com um "+", grupos por urgência e cadastros em tela própria, Contas no "Mais", Rotina com a lista primeiro e "Nova tarefa" no "+", barra de cinco itens com o Relatório só no "Mais" (sem ícone) e o FAB sem cobrir o menu, os menus do topo fechando ao clicar fora, a barra dos gastos variáveis, o botão "Atualizar agora" na seção do saldo e o formulário de categoria/descrição do lançamento importado) a 360 e 375px, e o tema novo do PWA | 2026-11-25 |

## P4 — Baixo / melhoria

| ID    | Dono | Item        | Aberto em |
| ----- | ---- | ----------- | --------- |
| P4-8  | 👤   | Generalizar `GastoFixo` e `EntradaFixa` num só modelo (decisão futura registrada na t3, não agora) | 2026-11-25 |
| P4-9  | 👤   | Self-host da fonte Fraunces (SIL OFL 1.1) para os títulos e números; na direção C a serifa é a espinha do desenho e o app segue com a serifa do sistema | 2026-11-25 |
