# gestao-financeira — Pendências

> Rastreador **único** (guardrail G6). Se está aberto, está aqui.
> Se não está aqui, não está aberto. Item resolvido sai da lista (o registro fica no `PROGRESS.md`).

**Dono:** 👤 decisão do usuário · 💻 código · 🖥️ servidor/infra

## 🧭 Estado do sistema

| Peça             | Onde está                  | Estado                          |
| ---------------- | -------------------------- | ------------------------------- |
| Backend Django   | `manage.py`, `config/`     | rodando, com os modelos de finanças e da rotina |
| Banco            | `db.sqlite3` (fora do git) | PC: 0001 a 0011 aplicadas (29/11); servidor: 0001 a 0006 (0007 a 0011 pendentes, P2-22, P2-23, P2-28, P2-29 e P2-31) |
| Modelo de dado   | `financas/models.py`       | pronto, com `id_externo` e `entra_no_gasto`; `Tarefa` e `ConclusaoTarefa` da rotina (22/11), com os dias da semana da tarefa (29/11); `EntradaFixa` da renda fixa (22/11); `Destinacao` e `PlanoDestinacao` do gasto variável (26/11) |
| Suíte de testes  | `financas/tests.py` + arquivos por assunto | 490 testes em 29/11, todos verdes; a rotina tem 82 (24 dos dias da tarefa + 26 do histórico + 31 da lista/check com os perfis reais + 1 da Kethlen sem senha); entre os demais, 6 de Contas, 8 da F4, 10 da F3, 6 da F2, 7 da F1, 89 da Efí, 2 do celular, 18 de destinações e 1 de recebido; linha de base da rotina: 233 |
| Tela inicial     | `financas/views.py`, `templates/inicio.html`, `financas/static/financas/inicio.css` | F2 em 28/11: saldo herói, "Livre no mês" com a conta por extenso, "Falta pagar" e "Gasto realizado" em linhas, prévia "Para onde foi" (5 categorias; 3 no celular), próximas 5 contas no desktop e "Primeiros passos" no estado vazio; o primeiro passo leva a Contas e Categorias (F5) |
| Lançamentos      | `financas/views.py`, `templates/lancamentos.html`, `templates/detalhe_movimento.html`, `financas/static/financas/lancamentos.css` | F4 em 28/11: lista primeiro, formulário atrás do "+" (`?novo=1` no celular, painel no desktop) com Valor, Categoria e Data e a descrição em detalhes; a linha inteira abre a edição/detalhe, com o desfazer lá; total "Gasto realizado" alinhado à home e ao Relatório (D-UX-5) |
| Mês              | `financas/views.py`, `templates/previstos.html`, `financas/static/financas/mes.css` | F3 em 28/11: ordem entradas → gastos fixos → gastos variáveis → livre; um único "+" com quatro escolhas (`?novo=`); gastos fixos agrupados por urgência (Atrasadas, Esta semana, Mais tarde, Pagas); "Gerenciar cadastros" em tela própria (`/previstos/cadastros/`); check "Pago", "Recebido" e o rodapé do livre |
| Relatório        | `financas/views.py`, `templates/relatorio.html` | implementado; navegação de mês (08/11) |
| Categorias       | `financas/views.py`, `templates/categorias.html` | criar, editar e desativar; tipo fixo e "fora do gasto" (08/11) |
| Contas           | `financas/views.py`, `templates/contas.html`, `templates/editar_conta.html` | F5 em 28/11: listar, criar, editar e marcar a conta padrão; saldo de hoje calculado; os avisos de Lançamentos e Mês apontam para cá, não para o admin |
| Rotina           | `financas/views.py`, `financas/rotina.py`, `templates/rotina.html`, `templates/_campo_dias_semana.html` | tarefas por pessoa, check diário com histórico e escrita na rotina de qualquer perfil real (29/11; o usuário técnico da importação saiu do seletor; a Kethlen aparece mesmo sem senha, P3-9); calendário do mês com quatro níveis de cor e detalhe do dia (27/11); cores mais vivas com contraste AA (28/11); a lista vem primeiro e "Nova tarefa" fica atrás do "+" (F5); cada tarefa escolhe os dias da semana, os dias fora dela ficam neutros e a seção "Outros dias" guarda o Editar (29/11); 0007 aplicada no PC em 25/11 e 0011 em 29/11; falta publicar e aplicar a 0011 no servidor (P2-22/P2-31) |
| UI/UX            | `financas/static/financas/app.css`, `templates/base.html`, `financas/static/financas/navegacao.css`, `financas/static/financas/inicio.css`, `financas/static/financas/mes.css`, `financas/static/financas/lancamentos.css` | direção C "Verde profundo" aplicada em 2026-11-26 (faixa verde do saldo, serifa nos títulos e números, cartões de linha fina, listas por fio); substitui a A, que segue registrada no `DESIGN.md`; **F1 a F6 da reestruturação de UX concluídas no código em 29/11** (glossário, subtítulos, botão "+ Lançar", novo Início, novo Mês, novo Lançamentos, Contas/Ajustes e Rotina com lista primeiro); a revisão do celular tirou o Relatório duplicado da barra e pôs o FAB abaixo do "Mais" (29/11); falta a conferência visual no celular (P3-13/P3-16); calendário da rotina com a escala mais viva (28/11) |
| Segundo login    | admin do Django            | no servidor; uso a dois em andamento (P3-9 encerrada em 2026-11-20) |
| PWA              | `financas/static/financas/` | manifest e ícones conferidos; tema `#1e3a28` e fundo `#f1eee6` da direção C (26/11); instalação no celular faz parte do uso a dois (P3-9 encerrada em 2026-11-20) |
| Integração bancária | `financas/efi_api.py`, `importacao_efi.py`, `importar_efi`, `scripts/efi_coletor.py` | Pluggy no ar; troca pela API do Efí em andamento — **Fases 1 e 2 feitas em 28 e 29/11** (cliente, importador, comando, endpoint e coletor, 89 testes), **credencial de homologação validada em 29/11** e **ensaio do corte no PC em 29/11** (1 Pix real importado, segunda execução pulou 1); faltam fechar as Fases 3 a 5 no servidor (P2-27), a 0010 no servidor (P2-29) e ativar a coleta (P2-30). Plano em `docs-dev/a-codar/04-integracao-efi-bank.md` |
| Produção          | PythonAnywhere (conta `viniciusapps`) | **no ar** em https://viniciusapps.pythonanywhere.com; conta, categorias e gastos fixos importados em 2026-11-17; uso real a dois em andamento (P3-9 encerrada em 2026-11-20) |

## P1 — Crítico (bloqueia uso ou expõe dado)

| ID  | Dono | Item        | Aberto em |
| --- | ---- | ----------- | --------- |
| —   | —    | nada aberto | —         |

## P2 — Alto (retrabalho garantido se ignorado)

| ID    | Dono | Item        | Aberto em |
| ----- | ---- | ----------- | --------- |
| P2-22 | 🖥️   | Publicar a rotina no servidor: `git pull`, `migrate`, `collectstatic` e Reload. (No PC, a 0007 foi aplicada em 2026-11-25.) Espera o "pode" (G3) | 2026-11-25 |
| P2-23 | 🖥️   | Aplicar a migration 0008 (entrada fixa) no servidor, no mesmo `migrate`/`git pull` e com o "pode" (G3). (No PC, aplicada em 2026-11-25.) | 2026-11-25 |
| P2-27 | 💻   | Fases 3 a 5 da troca pela Efí: fechar a homologação ponta a ponta confirmando o envelope dos enviados (Fase 3; token, saldo e leitura já verificados em 29/11, falta um Pix de teste na conta de homologação), corte e saldo inicial da conta "efi_bank" (Fase 4) e remoção da Pluggy (Fase 5). As Fases 1 e 2 (cliente, importador, comando, endpoint e coletor, 80 testes) foram feitas em 28 e 29/11 | 2026-11-26 |
| P2-28 | 🖥️   | Aplicar a migration 0009 (gasto variável) no servidor, no mesmo `git pull`/`migrate`/`collectstatic`/Reload, com o "pode" (G3); no PC, aplicada em 2026-11-27 | 2026-11-26 |
| P2-29 | 🖥️   | Aplicar a migration 0010 (`origem=efi`) no servidor, junto das 0007 a 0009 (no PC, aplicada em 2026-11-29) | 2026-11-28 |
| P2-30 | 🖥️   | Ativar a coleta do Efí em produção, no corte e com o "pode" (G3): `EFI_CONTA=efi_bank` e `EFI_DATA_CORTE` no `.env` do PythonAnywhere, publicar a branch na `main` (o schedule do GitHub só roda a partir da branch padrão), e manter no GitHub o certificado e o par `EFI_CLIENT_ID`/`EFI_CLIENT_SECRET` de **produção** (o certificado e o workflow já estão em produção). Até lá, a coleta roda por `workflow_dispatch` | 2026-11-29 |
| P2-31 | 🖥️   | Aplicar a migration 0011 (`Tarefa.dias_semana`) no servidor, junto das 0007 a 0010 e com o "pode" (G3); no PC, aplicada em 2026-11-29 | 2026-11-29 |

## P3 — Médio

| ID    | Dono | Item        | Aberto em |
| ----- | ---- | ----------- | --------- |
| P3-13 | 👤   | Conferir no celular a aba Rotina (criar com os dias da semana, marcar e desmarcar o check, a seção "Outros dias" com o Editar, criar e gerenciar a rotina do outro perfil sem o usuário técnico no seletor, o calendário do histórico com as cores novas e os dias fora da tarefa neutros, as setas de mês e o detalhe do dia) e a barra de seis abas a 360 e 375px | 2026-11-25 |
| P3-16 | 👤   | Conferir no celular a direção C e a F1 a F6 da UX (faixa verde do saldo, novo Início, botão "+ Lançar", subtítulos de Mês e Relatório, novo Lançamentos com a lista primeiro e o formulário no "+", novo Mês com um "+", grupos por urgência e cadastros em tela própria, Contas no "Mais", Rotina com a lista primeiro e "Nova tarefa" no "+", barra de cinco itens com o Relatório só no "Mais" e o FAB sem cobrir o menu, o ícone de Relatório no menu Mais e a barra dos gastos variáveis) a 360 e 375px, e o tema novo do PWA | 2026-11-25 |

## P4 — Baixo / melhoria

| ID    | Dono | Item        | Aberto em |
| ----- | ---- | ----------- | --------- |
| P4-8  | 👤   | Generalizar `GastoFixo` e `EntradaFixa` num só modelo (decisão futura registrada na t3, não agora) | 2026-11-25 |
| P4-9  | 👤   | Self-host da fonte Fraunces (SIL OFL 1.1) para os títulos e números; na direção C a serifa é a espinha do desenho e o app segue com a serifa do sistema | 2026-11-25 |
