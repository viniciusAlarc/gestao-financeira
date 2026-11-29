# 06 — Reestruturação de UX: um número por tela, um nome por coisa

> **Status:** plano escrito em 2026-11-27; **F1 a F6 concluídas no código em 2026-11-29** (453
> testes, com 80 da sessão da Efí em andamento no mesmo intervalo), incluindo a correção do celular
> do mesmo dia (Relatório fora da barra e FAB abaixo do "Mais"). A conferência visual e de toque no
> celular fica com o dono (P3-13/P3-16). D-UX-1 a D-UX-6 decididas. O que foi feito vai para o
> `PROGRESS.md`, o que abrir vai para o `PENDENCIAS.md` e o `docs-dev/painel.json` muda quando uma
> fase avança (G5, G6, G14).
>
> **Base:** leitura dos 14 templates e do `app.css`; pesquisa de **20 apps** (10 internacionais e 10
> brasileiros, com fontes na seção 16); princípios da NN/g, Material 3, Apple HIG e Baymard.
> Linha de base do plano: **307 testes OK** em 27/11/2026; antes da F1, em 28/11, a suíte estava em
> **340 testes** (26 do histórico da rotina entraram em 27/11). A F1 fechou em 340, a F2 em
> **404**, a F3 em **414**, a F4 em **422**, a F5 em **429** e a F6 em **453** (7 da F5 + 8 da F4
> + 6 da F2 + 10 da F3 + 80 da Efí + 2 da correção do celular em paralelo).
>
> **Regra de escopo:** esta entrega é **só de apresentação**. Modelo de dado, migrations, regras de
> negócio, importação e rotas atuais ficam. Nenhuma funcionalidade nova entra para "resolver"
> confusão (G1). O que o app já faz de certo (categorização automática, autoria do lançamento,
> estados de vencimento, dois logins) é mantido e fica mais visível.

## 1. Objetivo e critério de sucesso

O dono disse que o app está **confuso e pouco intuitivo**. O problema não é falta de função: o
sistema já responde às duas perguntas fundadoras do produto (briefing, seção 1):

1. **"Para onde foi o dinheiro deste mês?"**
2. **"O que já está comprometido à frente?"**

O problema é que a interface **não deixa essas respostas óbvias**. Hoje a tela inicial mostra nove
números com o mesmo peso, a mesma ideia aparece com três nomes ("gasto fixo", "compromisso",
"previsto") e a ação mais frequente (lançar) não tem atalho global.

**Critério de sucesso (teste de 5 segundos, no celular):** abrir o app e responder, sem rolar e sem
tocar em nada:

- quanto tenho hoje;
- quanto falta pagar neste mês;
- quanto ainda está livre no mês.

Se as três respostas estiverem na primeira tela, o objetivo foi cumprido. O segundo critério é a
esposa usar sem perguntar: **um conceito, um nome, um lugar**.

## 2. Método

| O que foi feito | Como | Resultado |
| --- | --- | --- |
| Auditoria das telas | Leitura de `templates/` (14 arquivos), `views.py`, `forms.py`, `urls.py` e `app.css` | Mapa real das telas e dos fluxos (seção 4.1) |
| Pesquisa de apps internacionais | 10 apps, help centers e reviews 2024-2026 | Padrões de navegação, herói e orçamento (seção 3.1) |
| Pesquisa de apps brasileiros | 10 apps, incluindo o caso de casal (Noh) | O que o público brasileiro espera (seção 3.2) |
| Pesquisa de princípios de UX | NN/g, Material 3, Apple HIG, Baymard | Regras práticas (seção 5) |
| Linha de base | `.venv/bin/python manage.py test` | **307 testes OK** |
| Dado real | **Não lido**, por decisão de 2026-11-01 (G13/G20) | Nenhum `db.sqlite3`, extrato ou `.env` aberto |

## 3. O que o mercado faz

### 3.1 Apps internacionais

| App | Navegação no celular | Número herói | Modelo de planejamento | O que vale copiar |
| --- | --- | --- | --- | --- |
| **YNAB** | 5 abas (Home, Plan, Spending, Accounts, Reflect) + botão Add fixo | "Ready to Assign" | Envelope zero-based, com currículo de 4 regras | Botão de lançar onipresente; um número herói; detalhe no inspetor |
| **Monarch** | 4-5 abas + More; desktop com sidebar | Progresso do orçamento / patrimônio | Dois modelos (categoria e Flex); padrão Flex | Orçamento inicial pela média de 6 meses; dashboard modular |
| **Copilot Money** | 8 seções com ordem configurável | **"Free to Spend"** | Categoria com limite, derivada do histórico | Herói que já desconta recorrências; "To Review" como fila de trabalho |
| **Rocket Money** | 4-5 abas + More | "Safe to spend" / assinaturas | Orçamento raso, por categoria | Ação de valor clara (cancelar assinatura); recorrências em primeiro plano |
| **PocketSmith** | 5 abas; desktop-first | Saldo projetado no calendário | Orçamento por evento + forecast | A ideia de "saldo ao longo do tempo"; contraexemplo de densidade |
| **Actual Budget** | Sidebar; PWA | Tabela do orçamento | Envelope zero-based | Poucos conceitos; contraexemplo de mobile sem polimento |
| **Wallet** | Seções + More | Saldo e cash flow | Limite por categoria | Entrada rápida; taxonomia fixa demais |
| **Spendee** | Seções + More | "Quanto posso gastar por dia" | Total mensal dividido em categorias | Orçamento diário; carteira compartilhada para casal |
| **Emma** | 4 abas customizáveis (Home, Feed, Analytics, Save) | **"True Balance"** | Categoria + recorrências ("Committed Spending") | Herói que desconta o comprometido; feed modular |
| **Mint** (encerrado em 2024) | Web com 5 seções; mobile sem hierarquia | Nenhum (vários números competindo) | Categoria, sem pedagogia | **Contraexemplo:** dashboard sem prioridade foi um dos defeitos apontados |

### 3.2 Apps brasileiros

| App | Navegação | Onde mora o "mês" | Planejamento | O que vale copiar |
| --- | --- | --- | --- | --- |
| **Mobills** | 5 posições; hoje 5 abas com "Mais" | Na aba **Planejamentos**, não na home | Receita + economia desejada + valor por categoria; "Restam" | "Restam" é mais visível que o gasto bruto; drill-down; **contraexemplo:** muitos blocos e cards na home |
| **Organizze** | 5 ícones; "…" para extras | Home com resumo, saldo e metas | Limite por categoria ("valor máximo") | Card "Primeiros passos" com tutorial pulável; "+" central com 3 escolhas |
| **Nubank** | **3 abas** (Transações, Planejamento, Shopping) | Não há tela de mês; home = saldo e atalhos | Caixinhas/metas | Três destinos; zero configuração; **custo:** "para onde foi" depende de tags manuais |
| **Inter** | Home por cartões e atalhos | Home = saldo; análise na Bússola | Sem teto/limite | Bússola com Entrada/Saída/Geral; análise escondida é o ponto fraco |
| **C6** | Home + assistente | Home = saldo; análise por chat | Sem orçamento | Resposta em linguagem natural; **custo:** não há tela para ver |
| **PicPay** | Home, Menu, Busca, Perfil, Notificações | Home = saldo e fatura | Minhas Finanças descontinuado em 2024 | Redesenho tentou reduzir poluição; lição: área de finanças morreu |
| **Guiabolso** (encerrado em 2022) | Menu + resumo | Home com resumo e seletor de mês | Agenda de contas | **"Gastos do mês"** com categoria e drill-down foi o recurso mais lembrado |
| **Noh** (casal) | Menu de quatro quadrados + seções | Home = saldo somado do casal | Caixinhas/metas, sem envelope | **Caso mais próximo:** uma tela para os dois, "quem gastou", filtro por pessoa, resumo mensal por categoria |
| **Minhas Finanças** | Orçamentos + Relatório Inteligente | Dashboard com saldo atual e previsto | Categoria com meta fixa ou % da receita; alerta em 80% | Padrão enxuto de app de orçamento; IA para lançar por conversa |
| **Wise / Nomad** | Contas internacionais | Saldo e cartão | Sem orçamento | Contexto: não são apps de gestão; não servem de modelo de navegação |

### 3.3 Padrões que quase todos seguem

1. **Home = "quanto tenho" + "o que vem aí" + atalhos.** O mês planejado mora em outra aba na
   maioria (Mobills, Organizze, Minhas Finanças); o nosso app é exceção por trazer o planejado
   para a home, o que é uma força para o problema do dono, desde que simplificado.
2. **4 ou 5 destinos visíveis + "Mais".** Bancos usam 3 (Nubank) ou home por atalhos; apps de
   finanças usam 5. Acima de 5, o secundário vai para "Mais".
3. **Um número herói por tela.** "Ready to Assign", "Free to Spend", "True Balance", "Restam".
   O herói é o número de **decisão**, não o total bruto.
4. **"+" como ação primária.** Flutuante ou central, abre uma escolha curta (despesa, receita,
   transferência) e um formulário de 3 a 5 campos; o resto em "Mais detalhes".
5. **Recorrências/compromissos em primeiro plano.** Scheduled (YNAB), Recurring (Monarch, Rocket,
   Emma), Upcoming (Copilot), Planned payments (Wallet). Quase todos mostram "o que vem aí" na home
   ou a um toque.
6. **Drill-down em duas camadas.** Categoria → lançamentos; ninguém para no gráfico. Guiabolso,
   Mobills, Organizze e Noh fazem isso.
7. **Progresso e "resta" mais visíveis que o gasto bruto.** "Restam", "quanto posso gastar",
   barra de orçamento. O gasto sozinho não diz o que fazer.
8. **Onboarding curto e contextual.** Card "Primeiros passos" (Organizze), tutorial pulável
   (Mobills), 3 passos do casal (Noh). Nenhum app que funciona bem depende de manual.
9. **Linguagem de resultado, não de contabilidade.** "Para onde foi o dinheiro", "Gastos do mês",
   "Restam", "Folga". Nenhum usa "regime de competência" na interface.
10. **Desktop não é celular esticado.** YNAB vira 3 painéis; Copilot ganha sidebar e atalhos;
    PocketSmith é desktop-first com app companheiro.

### 3.4 O que isso significa para o nosso app

**O que já é diferencial e deve aparecer mais:**
- Categorização automática vinda da importação (Pluggy/Efí), que foi o recurso mais amado do
  Guiabolso e do Noh.
- **Quem lançou** (`criado_por`), que o Noh trata como recurso central para casal.
- A separação entre **compromisso com data e check** e **planejado por categoria**, que é mais
  clara que a de muitos apps comerciais.
- Estados de vencimento (Pago, Atrasado, Vence hoje) que já existem e são bem resolvidos.

**O que precisa mudar:**
- A linguagem e a hierarquia, não o modelo.
- A home precisa eleger um herói e esconder o detalhe.
- A ação de lançar precisa estar sempre à mão.
- "Para onde foi" precisa de uma prévia a um toque do Início, mesmo com o Relatório em "Mais".

**O que não devemos copiar:**
- Vários modelos de orçamento convivendo (Monarch), oito seções (Copilot), dashboard com muitos
  cards (Mobills) ou home sem hierarquia (Mint).
- Qualquer funcionalidade nova (metas, rollover, cartão, filtro por pessoa). O problema é de
  apresentação, e feature creep é o erro clássico (NN/g).

## 4. Diagnóstico do nosso app

### 4.1 Mapa real das telas hoje

```
MOBILE (barra inferior)                         DESKTOP (topo)
Início        saldo + 4 do planejado + gasto    Início · Lançamentos · Mês · Relatório
Lançamentos   formulário + lista do mês         Rotina · Categorias · Sair
Mês           entradas + contas + planejado     (6 links + Sair; "Mais" some)
              + cadastros + avulso
Rotina        tarefas do dia
Mais          Relatório, Categorias, Sair       Fora do app: admin do Django (Contas)
```

Rotas: `/` (início), `/lancamentos/`, `/previstos/` (tela "Mês"), `/relatorio/`, `/rotina/`,
`/categorias/`, 6 telas de edição, `/login/`, `/logout/`. Não existe tela de Contas: a conta
padrão é marcada no admin do Django.

### 4.2 Os problemas, em ordem de impacto

| # | Problema | Evidência no código | Princípio violado | Efeito para o dono |
| --- | --- | --- | --- | --- |
| P1 | **Um conceito, nomes diferentes entre telas.** A nomenclatura melhorou em 27/11 ("gasto fixo (compromissos)" e "gasto variável (destinações)"), mas a home usa o parêntese e a tela Mês usa só "Gastos fixos"/"Gastos variáveis"; "previsto" continua em mensagens, textos de confirmação ("O previsto aberto...") e nomes internos, e "destinação" continua nas classes e nos textos de ajuda. | `inicio.html:31,35`; `previstos.html:27,101`; `editar_gasto_fixo.html:34`; `views.py:856-886`; `models.py:225,317,414` | Consistência (heurística 4) e linguagem do usuário (heurística 2) | O usuário ainda precisa decidir se "compromisso", "previsto" e "gasto fixo" são a mesma coisa |
| P2 | **Nove números na home, com o mesmo peso.** Saldo, 4 do planejado, gasto realizado, falta pagar e o resumo de gasto variável. | `inicio.html:14-62` | Um número herói; "se tudo é enfatizado, nada é" (NN/g) | A tela responde cinco perguntas ao mesmo tempo e nenhuma primeiro |
| P3 | **A tela "Mês" tem quatro portas de criação e não mostra a ordem do mês.** Desde 27/11 a lista vem primeiro e os cadastros estão atrás de "Adicionar...", mas ainda são quatro botões (gasto fixo, gasto variável, entrada e avulso) mais "Gerenciar cadastros" no mesmo scroll, sem a sequência entradas → gastos fixos → gastos variáveis → livre. | `previstos.html:24-330`; `views.py:374-603` | Uma ação primária por tela; progressive disclosure; hierarquia | O usuário não sabe por onde começar nem como os blocos fecham o mês |
| P4 | **"Para onde foi" está em "Mais" no celular.** `Relatório` é `nav-completo`, escondido abaixo de 719px, e só aparece no menu "Mais". | `base.html:39,48`; `app.css:1547` | O diário não vai para "Mais" (NN/g) | A pergunta fundadora do produto está a dois toques no aparelho principal |
| P5 | **A ação principal não tem atalho global.** Lançar exige ir para Lançamentos e rolar até o formulário. | `base.html:35-56` (sem "+"); `lancamentos.html:18-50` | Ação frequente visível; Fitts | O uso diário fica mais lento que o necessário |
| P6 | **Formulário antes da lista.** Lançamentos, Rotina e Categorias abrem com o formulário no topo; a leitura vem depois. | `lancamentos.html:18-50`; `rotina.html:29-41`; `categorias.html:8-32` | Ler primeiro, agir depois; progressive disclosure | Toda visita começa com campos que o usuário talvez não queira preencher |
| P7 | **Configuração vaza para o admin do Django.** "Marque uma no admin" aparece quando falta conta padrão. | `lancamentos.html:21`; `previstos.html:19` | Correspondência com o mundo real; consistência | O casal sai do app para uma tela técnica em inglês |
| P8 | **Totais com o mesmo nome e escopos diferentes.** "Gasto realizado" na home e no Relatório ignora categorias fora do gasto; "Total de despesas do mês" em Lançamentos soma todas. | `views.py:152-161` (home), `views.py:924-930` (relatório), `views.py:257-259` (lançamentos) | Cada número tem um lugar canônico (NN/g, duplicação) | Dois números parecidos podem divergir e o usuário perde a confiança |
| P9 | **Nomes de aba ambíguos.** "Mês", "Lançamentos" e "Relatório" são três recortes do mesmo mês, sem dizer qual pergunta cada um responde. | `base.html:36-41` | Rótulo com forte *information scent* (NN/g) | O usuário escolhe a aba por tentativa e erro |
| P10 | **Estados vazios não ensinam.** "Nenhum lançamento neste mês." sem ação; "Nenhum gasto fixo neste mês." sem próximo passo. | `lancamentos.html:82`; `previstos.html:65`; `relatorio.html:43`; `categorias.html:47` | Estado vazio é professor (NN/g) | O primeiro uso (e o mês novo) não mostra o que fazer |
| P11 | **Ações em toda linha.** "Editar" e "Desfazer" aparecem em cada lançamento; "Editar"/"Remover do mês" em cada destinação. | `lancamentos.html:65-75`; `previstos.html:129-136` | Progressive disclosure; ação primária por linha | A lista vira um painel de botões e perde a leitura |
| P12 | **Rotina (não financeira) tem o mesmo peso das abas de dinheiro.** No desktop são seis links; no celular, cinco destinos. | `base.html:40`; `app.css:105-200` | Um modelo mental por área; hierarquia | O app de finanças carrega uma segunda tarefa no mesmo nível |

**Observação sobre o P4:** a decisão D-UX-1 manteve o Relatório em "Mais" para preservar a Rotina
na barra; o acesso passa a ser a prévia "para onde foi" no Início, a um toque, com o subtítulo no
Relatório.

**Observação sobre o P8:** o total de Lançamentos incluir categorias "fora do gasto" pode ser
intencional (é o total de saídas, não o gasto do mês), mas hoje o rótulo é o mesmo. A correção
mínima é **alinhar o rótulo ao escopo** ("Total de saídas" × "Gasto realizado") ou alinhar o
cálculo. É decisão do dono (D-UX-5), porque mexe em número exibido.

**Observação sobre o check "Pago":** ele grava `ignorado` e não cria `Movimento`; o gasto real
entra pela importação (`views.py:856-886`). O dono decidiu chamá-lo de "Pago" em 2026-11-22. O
plano **mantém o nome** e acrescenta uma linha de ajuda ("marca a conta como resolvida; o gasto
real vem do banco") para o modelo não virar mentira silenciosa.

### 4.3 O que já está bom e não deve ser perdido

- Alvos de toque de 44px, foco visível e erros ligados ao campo (`test_acessibilidade.py`).
- Check de contas idempotente, com desfazer e reabrir (G10).
- Estados Pago, Atrasado e Vence hoje por texto + cor, não só cor.
- Navegação de mês em Lançamentos, Mês e Relatório.
- Autoria do lançamento e leitura da rotina do outro perfil.
- 307 testes cobrindo modelo, telas e acessibilidade.

### 4.4 O que já foi ajustado em 27/11

A outra sessão desta mesma data atacou a confusão imediata da tela "Mês" (registro no
`PROGRESS.md`): a listagem passou a vir antes do cadastro, os botões "Adicionar..." abrem o
formulário recolhido e os nomes escolhidos pelo dono para a esposa entender entraram ("gasto fixo
(compromissos)" e "gasto variável (destinações)"). Isso **não é retrabalho**: o plano abaixo parte
desse estado e não reverte nada (G21). O que ainda falta é o que esta entrega cobre:

- a mesma nomenclatura em todas as telas, sem parênteses longos em rótulo de número;
- a ordem que fecha o mês (entradas → gastos fixos → gastos variáveis → livre);
- um único botão de adicionar, em vez de quatro;
- o "para onde foi" a um toque do Início, mesmo com o Relatório em "Mais";
- a hierarquia da home e o botão de lançar em todo lugar;
- a tela de Contas fora do admin.

## 5. Princípios adotados

1. **Uma tela responde uma pergunta.** Início = "como está meu mês"; Mês = "o que falta pagar e
   quanto planejei"; Lançamentos = "o que aconteceu"; Relatório = "para onde foi".
2. **Um número herói por tela, no máximo três números grandes.** O resto é apoio, menor, abaixo.
3. **Planejado e realizado nunca se misturam** sem rótulo, posição e cor diferentes. A equação
   "Entradas − Gastos fixos − Gastos variáveis = Livre no mês" aparece por extenso onde o número
   nasce.
4. **Um conceito, um nome, em todas as telas.** O glossário da seção 7 é a fonte.
5. **O frequente fica visível; o raro vai para "Mais" ou para "⋯".** Lançar, pagar e desfazer
   nunca vão para "Mais". Criar cadastro e editar, sim.
6. **Progressive disclosure em no máximo dois níveis.** "Ver detalhes" dentro de "ver detalhes"
   significa que a tela está mal dividida.
7. **Formulário diário com 3 campos.** Valor, categoria e data (data já vem hoje); descrição
   atrás de "Adicionar descrição". O resto é "Mais detalhes".
8. **Defaults que eliminam decisão.** Data = hoje, conta = a padrão, categoria = a última usada
   (quando a implementação permitir sem JS).
9. **Estado vazio é professor.** Diz o que vai aparecer, por que está vazio e qual é o próximo
   passo, com botão.
10. **Cada número tem um lugar canônico.** Se aparecer em outra tela, mesmo rótulo e mesmo valor.
11. **Confirmação só para o destrutivo; desfazer para o resto.** A rotina pede "desfazer", não
    modal.
12. **Mobile e desktop são o mesmo produto com densidades diferentes.** No celular, 4-5 destinos,
    alvos de 44px e ação na zona do polegar; no desktop, duas colunas, rótulos completos e atalhos.

Fontes: NN/g (hierarquia visual, dashboards, progressive disclosure, estados vazios, heurísticas,
consistência, duplicação, menus), Material 3 (barra de navegação, 3-5 destinos), Apple HIG (tab
bars, alvos de toque) e Baymard (formulários, labels). URLs na seção 16.

## 6. Proposta de reestruturação

### 6.1 A ideia em uma frase

**Quatro perguntas, quatro telas, um botão de lançar em todo lugar.** O app deixa de ser um
conjunto de páginas do sistema (Previstos, Movimentos, Relatório) e passa a ser um conjunto de
respostas (Início, Mês, Lançamentos, Relatório).

### 6.2 Navegação

**Celular (decidido em 27/11, D-UX-1):** cinco destinos visíveis + botão de lançar flutuante.

```
┌──────────────────────────────────────────────┐
│ Início  Lançamentos   Mês   Rotina   Mais    │
│                                   (+) Lançar │
└──────────────────────────────────────────────┘
```

- **Início**: saldo, livre no mês, falta pagar, gasto realizado e prévia de "para onde foi".
- **Lançamentos**: o que aconteceu, com o botão de lançar.
- **Mês**: entradas, gastos fixos, gastos variáveis e o livre no mês.
- **Rotina**: tarefas do dia, como hoje.
- **Mais**: Relatório, Categorias, Contas, Sair.
- **Botão "+ Lançar"**: flutuante, acima da barra, no canto do polegar. Alternativa: no centro da
  barra, sem destino fixo.

**Desktop:** topo com Início, Lançamentos, Mês, Relatório e Rotina; um menu "Ajustes" com
Categorias, Contas e Sair. O Relatório fica visível no topo porque há espaço; no celular, mora em
"Mais", com a prévia "para onde foi" no Início como atalho.

**Alternativa não escolhida (D-UX-1):** colocar o Relatório como aba e mover a Rotina para "Mais".
Dava mais destaque à pergunta fundadora, mas tirava a rotina diária da barra. A escolha foi manter
a Rotina visível e responder "para onde foi" pela prévia do Início.

### 6.3 Início

**Regra:** um herói (saldo), um número de decisão (livre no mês), duas linhas de apoio e uma prévia.

```
┌────────────────────────────────┐
│ Início           novembro 2026 │
│ ┌────────────────────────────┐ │
│ │ SALDO DAS CONTAS           │ │
│ │ R$ 12.345,67               │ │
│ │ soma das contas            │ │
│ └────────────────────────────┘ │
│                                │
│ LIVRE NO MÊS                   │
│ R$ 1.234,56                    │
│ 12.000 − 8.000 − 2.765         │
│ entradas · gastos fixos ·      │
│ gastos variáveis               │
│                                │
│ Falta pagar      R$ 1.890,00 → │
│ 4 contas · Aluguel vence amanhã│
│                                │
│ Gasto realizado  R$ 6.400,00 → │
│                                │
│ PARA ONDE FOI                  │
│ Mercado   32%  ██████░░ 2.048  │
│ Moradia   28%  █████░░░ 1.792  │
│ Outros    40%  ███████░ 2.560  │
│ Ver tudo →                     │
└────────────────────────────────┘
```

- **Saldo das contas** continua herói, como no briefing ("o que ele quer ver ao abrir": saldo,
  gasto, previsto).
- **Livre no mês** é o número de decisão: entradas − gastos fixos − gastos variáveis. Mostra a
  conta por extenso para ensinar o modelo sem manual.
- **Falta pagar** é o previsto em aberto do mês (o que já existe), com a próxima conta nomeada.
- **Gasto realizado** é o realizado, com link para Lançamentos.
- **Para onde foi** é a prévia do Relatório, com as três maiores categorias. Resolve a pergunta
  fundadora na primeira tela.
- **Sai da home:** o bloco separado de gasto variável (planejado/gasto/resta) e a nota "Não somar
  com o planejado". O detalhe vive na tela Mês e no Relatório.

**Desktop:** duas colunas. À esquerda, saldo, livre no mês e as duas linhas; à direita, "Falta
pagar" com as próximas cinco contas e "Para onde foi" com as cinco maiores categorias. Aproveita a
largura sem inventar conteúdo.

**Estado vazio:** se não houver lançamento nem conta, mostrar três passos com ação: "1. Confira
sua conta · 2. Planeje o mês · 3. Lance o primeiro gasto". Nunca "sem dados" seco.

### 6.4 Mês (a tela atual)

**Regra:** a tela é a equação do mês, na ordem em que o dinheiro acontece.

```
┌────────────────────────────────┐
│ Mês · plano do mês  ‹ nov ›    │
│ Falta pagar R$ 1.890 · 4 contas│
│                                │
│ ENTRADAS                 12.000│
│ ✓ Salário         05/11  12.000│
│                                │
│ GASTOS FIXOS              8.000│
│ ⚠ Aluguel  venceu 05/11  2.000 │
│   Internet 10/11  Pago     120 │
│   ...                          │
│                                │
│ GASTOS VARIÁVEIS         2.765 │
│ Mercado     800 · gasto 620    │
│ ████████░░  resta 180          │
│ ...                            │
│ ─────────────────────────────  │
│ 12.000 − 8.000 − 2.765 = 1.235 │
│ LIVRE NO MÊS              1.235│
│                                │
│ [+ Adicionar]                  │
└────────────────────────────────┘
```

- **Ordem:** Entradas → Gastos fixos → Gastos variáveis → Livre no mês. A mesma ordem da conta da
  home, para o modelo ser aprendido por repetição.
- **Gastos fixos:** lista única com check, agrupada por urgência (Atrasadas, Esta semana, Mais
  tarde, Pagas). Cada linha tem nome, categoria, vencimento, estado e valor. O total do bloco é o
  **previsto do mês** (pago + aberto); o "falta pagar" do topo é o subconjunto aberto, com rótulo
  diferente.
- **Gastos variáveis:** os planos atuais por categoria, com planejado, gasto, resta e barra. O
  "sem plano neste mês" continua visível, mas com ação clara ("Planejar este mês").
- **Um único botão "+ Adicionar"** abre uma escolha curta: "Gasto fixo", "Gasto variável",
  "Entrada", "Gasto fixo avulso". Os quatro botões de cadastro saem do scroll.
- **"Gerenciar cadastros"** sai do corpo da tela e vira um link discreto no topo (⋯), abrindo uma
  tela de cadastros com editar/desativar. O avulso fica dentro do "+", não no fim da página.
- **Ajuda de uma linha** no bloco de gastos fixos: "Marcar como pago não lança o gasto; o valor
  real entra pela importação do banco."

**Desktop:** duas colunas a partir de 1024px: Gastos fixos à esquerda, Gastos variáveis à direita;
Entradas em uma faixa compacta no topo e o Livre no mês em um rodapé que acompanha a rolagem.

### 6.5 Lançamentos e o lançamento rápido

**Regra:** a lista é a tela; o formulário é uma ação.

```
┌────────────────────────────────┐
│ Lançamentos        ‹ novembro ›│
│ Gasto realizado: R$ 6.400,00   │
│                                │
│ 12/11                          │
│   Padaria                -12,00│
│   Mercado · Vinícius    -340,00│
│   ...                       ⋯ │
│                                │
│ 11/11                          │
│   ...                          │
│                        (+ Lançar)│
└────────────────────────────────┘
```

**Formulário (página própria no celular; painel lateral no desktop):**

```
Novo lançamento
Valor       [ 0,00 ]
Categoria   [ Mercado ▾ ]
Hoje        [ 27/11 ]        ← já vem preenchido
Adicionar descrição          ← abre um campo opcional
[ Salvar ]
```

- **Três campos visíveis**, sendo dois obrigatórios (valor e categoria) e a data já preenchida.
- **O botão "+ Lançar"** abre esse formulário de qualquer tela; no celular, uma página dedicada
  (sem depender de JavaScript); no desktop, um painel lateral fixo na tela de Lançamentos.
- **Linha:** descrição (ou categoria), categoria · quem lançou, valor. Tocar na linha abre a
  edição (quando permitida); "Desfazer" mora dentro da edição, não em cada linha.
- **Total:** usar o mesmo escopo da home e do Relatório (categorias que entram no gasto) ou
  renomear para "Total de saídas". Decisão D-UX-5.
- **Estado vazio:** "Nenhum lançamento em novembro. Toque em + para registrar o primeiro." com
  botão.

### 6.6 Relatório (para onde foi)

- O **Relatório** continua em "Mais" no celular e visível no topo do desktop; o título ganha o
  subtítulo **"Para onde foi o dinheiro deste mês"**, com o mês e o total de gastos no topo. A
  prévia no Início leva direto para ele.
- Lista por categoria em ordem decrescente, com percentual, valor e uma barra simples.
- Cada categoria expande os lançamentos (já existe hoje).
- **Sem gráfico novo** nesta entrega: a barra por categoria já comunica a proporção e respeita os
  anti-patterns do `DESIGN.md` (seção 4).
- O relatório "planejado × gasto" por categoria continua como fase futura do documento 05; não
  entra aqui.
- **Estado vazio:** "Nenhum gasto em novembro. Quando houver, as categorias aparecem aqui."

### 6.7 Mais, Ajustes e Rotina

- **Mais (celular):** Relatório, Categorias, Contas, Sair.
- **Ajustes (desktop):** Categorias, Contas, Sair. Relatório e Rotina são links visíveis no topo.
- **Contas:** construída na F5 em `/contas/` (listar, criar, editar e marcar a padrão); o admin
  não é mais necessário para a conta padrão.
- **Rotina:** mantém o comportamento (tarefas por pessoa, check diário, leitura do outro perfil) e
  continua aba no celular. Muda só a moldura: lista primeiro, "Nova tarefa" atrás de "+", seletor
  de perfil no topo.

### 6.8 Antes e depois

| Tela | Hoje | Proposta |
| --- | --- | --- |
| Início | 9 números, 5 blocos, notas que explicam o modelo | 1 herói + 1 número de decisão + 2 linhas + prévia; a conta por extenso ensina |
| Mês | 3 listas + 4 botões de cadastro + gerenciar + avulso (o ajuste de 27/11 já listou primeiro) | 3 blocos na ordem da conta + 1 botão de adicionar + cadastros fora do scroll |
| Lançamentos | formulário no topo, lista depois | lista primeiro, formulário atrás do "+", ações na linha |
| Relatório | em "Mais" no celular | continua em "Mais", com prévia "para onde foi" no Início e subtítulo |
| Categorias | aba principal | em "Mais" (celular) e em "Ajustes" (desktop) |
| Rotina | aba principal | sem mudança; continua aba no celular e link no desktop |
| Contas | admin do Django | tela de Ajustes (D-UX-6) |
| Navegação | 6 links no desktop; 4 + "Mais" no celular | 5 destinos + "+ Lançar": Início, Lançamentos, Mês, Rotina, Mais |

## 7. Glossário: um conceito, um nome

Os nomes de 27/11 são a base: "gasto fixo (compromissos)" e "gasto variável (destinações)" foram
escolhidos pelo dono para a esposa entender. O plano **não troca esses nomes**; ele os usa do mesmo
jeito em todas as telas e tira da interface os sinônimos que sobraram.

| Conceito (banco) | Nomes de hoje | Nome na interface | Onde vive |
| --- | --- | --- | --- |
| `Conta` | conta | **Conta** | Ajustes |
| `Movimento` | lançamento/movimento | **Lançamento** | Lançamentos |
| `Categoria` | categoria | **Categoria** | Ajustes |
| `GastoFixo` + `Previsto` de despesa | gasto fixo, compromisso, previsto | **Gasto fixo** (a nota de seção lembra "compromisso") | Mês |
| `EntradaFixa` + `Previsto` de receita | entrada fixa, receita | **Entrada** | Mês |
| `Destinacao` + `PlanoDestinacao` | destinação, gasto variável | **Gasto variável** (a nota de seção lembra "destinação") | Mês |
| `Previsto` avulso | gasto fixo avulso | **Gasto fixo avulso** | Mês, dentro do "+" |
| Soma entradas − gastos fixos − gastos variáveis | planejado do mês, livre no mês | **Livre no mês** | Início e Mês |
| Despesas realizadas do mês | gasto do mês, gasto realizado | **Gasto realizado** | Início e Lançamentos |
| Previstos de despesa abertos | gasto fixo em aberto, previsto em aberto | **Falta pagar** | Início e Mês |
| `status=ignorado` | Pago | **Pago** (com ajuda: "marca como resolvida; o gasto real vem do banco") | Mês |
| Relatório por categoria | relatório | **Relatório**, com o subtítulo **"Para onde foi o dinheiro deste mês"** | Relatório |

**O que some da interface:** "previsto", "destinação", "movimento" e "compromisso" como rótulos
principais. As palavras podem continuar na documentação técnica e nos nomes do código; a tela fala
a língua do casal.

**Regra de texto:** só a primeira letra maiúscula em títulos, rótulos e mensagens ("Gasto fixo",
não "Gasto Fixo"), como já manda o `AGENTS.md`.

**Decisão fechada (D-UX-2, 27/11):** manter as abas "Mês" e "Relatório" com subtítulos. Renomear
para "Plano" e "Para onde foi" foi descartado; o conteúdo e a posição não mudam.

## 8. Padrões de componente

| Peça | Regra |
| --- | --- |
| Número herói | Um por tela; o maior da tela; com rótulo curto e uma nota de uma linha |
| Números de apoio | No máximo dois, menores, com link para o detalhe |
| Linha de lista | Nome + metadados + valor; alvo de 44px; estado por texto + cor |
| Check "Pago" | À esquerda, 44px; envia o formulário; estado "Pago" com texto, não só cor |
| Ações de linha | Atrás de "⋯" ou dentro da edição; nunca "Editar/Desfazer" em todas as linhas |
| Formulário | Label acima, campo de 44px, erro ao lado (`aria-describedby`), um botão primário |
| Formulário diário | 3 campos; o resto em "Adicionar descrição"/"Mais detalhes" |
| Estado vazio | O que vai aparecer, por que está vazio, próximo passo com botão |
| Navegação de mês | Setas ‹ › no cabeçalho, com o mês por extenso; o mês corrente é o padrão |
| Mensagem | Sucesso/erro/info com o mesmo padrão atual (`role="status"`) |
| Destrutivo | Confirmação específica com nome e valor; rotina usa "Desfazer" quando possível |
| Anti-patterns | Valem os do `DESIGN.md` seção 4: sem filete colorido em aresta, sem gradiente, sem chip de ícone, sem pílula grande, sem sombra pesada |

## 9. Desktop × mobile

| Dimensão | Celular | Desktop |
| --- | --- | --- |
| Navegação | 5 destinos + "+ Lançar"; "Mais" para o secundário | 5 links + menu "Ajustes" |
| Início | Uma coluna; herói e livre no mês acima da dobra | Duas colunas: resumo à esquerda, próximas contas e resumo por categoria à direita |
| Mês | Uma coluna; blocos empilhados | Duas colunas: gastos fixos à esquerda, gastos variáveis à direita; livre no mês no rodapé |
| Lançamentos | Lista; "+" abre página de formulário | Lista + painel de formulário lateral |
| Alvos | 44px mínimos, ação na zona do polegar | 44px, mas com hover e foco visível |
| Texto | Rótulos curtos, sem truncar valor | Rótulos completos e mais densidade |
| Tabelas | Nunca; listas | Listas com duas colunas; sem tabela apertada |

O tema, a paleta e a tipografia da direção C **não mudam** nesta entrega. O que muda é hierarquia,
espaçamento, ordem e texto. O self-host da Fraunces (P4-9) continua pendente e não bloqueia.

## 10. Plano de execução

Cada fase é uma entrega que dá para usar e olhar. Nenhuma fase muda o modelo de dado. Todas rodam
a suíte antes e depois (G4), atualizam `PROGRESS.md` e `PENDENCIAS.md` na mesma resposta (G5/G6) e
fecham com o checklist do G11.

| Fase | Entrega | Sessões estimadas | Critério de pronto |
| --- | --- | --- | --- |
| **F0** | Decisões D-UX-1 a D-UX-6 registradas (as 4 a 6 nas fases F3 a F5) | 0 (conversa) | Decisões fechadas neste documento com data |
| **F1** | Linguagem e navegação: glossário aplicado (gasto fixo/gasto variável em todas as telas), Relatório com prévia no Início, Rotina permanece aba, "+ Lançar" na barra | 1 | 5 destinos + botão; `aria-current` correto; nenhuma tela com nome antigo; 340 testes verdes |
| **F2** | Início: herói, livre no mês com a conta por extenso, falta pagar, gasto realizado, prévia "para onde foi", estado vazio — **concluída em 28/11** | 1-2 | Teste de 5 segundos passa (conferência na vila pendente); no máximo 3 números grandes; 6 testes novos |
| **F3** | Mês: ordem Entradas → Gastos fixos → Gastos variáveis → Livre no mês; um "+" com 4 escolhas; cadastros fora do scroll; agrupamento por urgência — **concluída em 28/11** | 2 | Nenhum formulário no corpo da tela; totais fecham com a home; 10 testes novos |
| **F4** | Lançamentos: lista primeiro; "+ Lançar" global; formulário de 3 campos; ações na edição; total alinhado (D-UX-5) — **concluída em 28/11** | 2 | Lançar em até 3 toques de qualquer tela; linha sem dois botões; 8 testes novos |
| **F5** | Relatório com subtítulo e prévia no Início; Ajustes com Categorias, Contas e Sair; Rotina com lista primeiro — **concluída em 28/11** | 1-2 | Nenhum link para o admin; "para onde foi" a um toque; 7 testes novos |
| **F6** | Verificação: 360/375/768/1280, teclado, contraste, PWA, suíte completa; `DESIGN.md` atualizado — **concluída em 29/11 no código; celular pendente** | 1 | Suíte 453 verde; docs atualizados; conferência no celular em P3-13/P3-16 |

### F1 — Linguagem e navegação · **concluída em 28/11**

- **Resultado:** glossário aplicado (gasto fixo/gasto variável/entrada/livre no mês/falta pagar/
  gasto realizado); subtítulos em Mês e Relatório; link "Ver para onde foi" no Início; botão
  flutuante "+ Lançar" em todas as telas autenticadas; mensagens sem "previsto"; 7 testes novos e
  suíte em **340 OK**. A Rotina continua aba (D-UX-1).
- **Arquivos:** `templates/base.html` (navegação e "Mais"), todos os templates (rótulos),
  `financas/views.py` (mensagens), testes que conferem texto.
- **Mudanças:** aplicar o glossário (gasto fixo, gasto variável, entrada, livre no mês, falta
  pagar, gasto realizado); acrescentar o subtítulo "Para onde foi o dinheiro deste mês" ao
  Relatório; incluir a prévia "para onde foi" no Início; incluir o botão "+ Lançar" na barra (pode
  começar como link para a tela de novo lançamento). A Rotina continua aba.
- **Testes:** `test_acessibilidade.py:LinkAtivoTests` (rótulos e hrefs), buscas por "Mês",
  "Previstos", "gasto fixo" e "destinação" nos testes; rodar a suíte inteira.
- **Risco:** renomear quebra testes e memória muscular; mitigar com uma fase só de texto e um
  glossário visível no documento.
- **Fora:** nenhuma mudança de layout ou de cálculo.

### F2 — Início · **concluída em 28/11**

- **Resultado:** saldo como herói; "Livre no mês" com a conta por extenso (entradas − gastos fixos
  − gastos variáveis); "Falta pagar" e "Gasto realizado" como linhas com link; prévia das cinco
  maiores categorias (três no celular); no desktop, a lista das próximas cinco contas ao lado;
  cartão "Primeiros passos" quando não há dado. O bloco separado de gasto variável saiu.
- **Arquivos:** `templates/inicio.html`, `financas/views.py` (contexto de `top_categorias`,
  `proximas_contas`, `qtd_aberta` e `tem_dados`), `financas/static/financas/inicio.css` (novo),
  `financas/test_inicio.py` (novo, 6 testes).
- **Testes:** contexto e HTML da conta do livre, ordem e percentual das categorias, limite e ordem
  das próximas contas, estado vazio e ausência do bloco separado de gasto variável. A suíte fechou
  em **404 OK** (6 da F2 + 58 da sessão da Efí em paralelo).
- **Risco resolvido:** a prévia por categoria usa a mesma consulta do gasto realizado; são duas
  consultas no total, sem impacto perceptível.

### F3 — Mês · **concluída em 28/11**

- **Resultado:** a tela mostra a equação na ordem **Entradas → Gastos fixos → Gastos variáveis →
  Livre no mês**; os quatro cadastros saíram do scroll e ficaram atrás de um único
  **"+ Adicionar"** (`?novo=fixo|variavel|entrada|avulso`); os gastos fixos aparecem agrupados por
  urgência (**Atrasadas, Esta semana, Mais tarde, Pagas**); "Gerenciar cadastros" ganhou a tela
  `/previstos/cadastros/`; o rodapé fecha a conta com os mesmos números da home; o check "Pago"
  ganhou a ajuda "marcar como pago não lança o gasto" (D-UX-4).
- **Arquivos:** `templates/previstos.html`, `templates/cadastros.html` (novo),
  `financas/views.py` (`form_aberto`, `grupos_despesa`, `entradas_planejadas_mes`,
  `compromissos_planejados_mes`, `livre` e a view `cadastros`), `financas/urls.py`,
  `financas/static/financas/mes.css` (novo), `financas/test_mes.py` (5 testes) e
  `financas/test_cadastros.py` (5 testes).
- **Testes:** ordem da tela, um único "+" abrindo cada formulário, grupos por urgência, livre igual
  ao da home, tela de cadastros (login, listas, edição, desativação) e o link do Mês para ela. A
  suíte fechou em **414 OK** (10 da F3 + 58 da Efí em paralelo).
- **Risco resolvido:** nenhum cálculo de negócio mudou; o `total_fixos` do cadastro continua no
  contexto e a tela passou a exibir o total do mês, que é o que fecha o livre.

### F4 — Lançamentos · **concluída em 28/11**

- **Resultado:** a lista vem primeiro; o formulário só aparece com **`?novo=1`** no celular (no
  desktop, painel lateral); os campos visíveis são **Valor, Categoria e Data**, com a descrição
  atrás de "Adicionar descrição"; a linha inteira abre a edição/detalhe, e o **Desfazer** mora lá;
  o total virou **"Gasto realizado"**, com o mesmo escopo da home e do Relatório (D-UX-5).
- **Arquivos:** `templates/lancamentos.html`, `templates/detalhe_movimento.html` (novo),
  `templates/editar_movimento.html` (desfazer), `financas/views.py` (`mostrar_form`, total filtrado
  e detalhe para o que não é editável), `financas/static/financas/lancamentos.css` (novo),
  `financas/test_lancamentos.py` (8 testes); o botão global agora aponta para `?novo=1#novo`.
- **Testes:** lista primeiro, três campos, total alinhado, linha sem botões inline, detalhe de
  importado/previsto pago e desfazer na edição. A suíte fechou em **422 OK** (8 da F4 + 58 da Efí
  em paralelo).
- **Decisão D-UX-5:** alinhado ao "Gasto realizado" (só categorias que entram no gasto); o total
  antigo incluía Investimento e divergia da home.
- **Fora:** a página dedicada de novo lançamento; o `?novo=1` na mesma tela resolveu sem rota nova.

### F5 — Relatório, Ajustes e Rotina · **concluída em 28/11**

- **Resultado:** **Contas** em `/contas/` (listar, criar, editar e marcar a padrão, com o saldo de
  hoje calculado); os avisos de Lançamentos e Mês apontam para Contas, não para o admin. No
  desktop, **Ajustes** virou o menu de Categorias, Contas e Sair; no celular, o "Mais" ganhou
  Contas. A **Rotina** lista primeiro e "Nova tarefa" ficou atrás do "+", depois da lista. O
  Relatório já tinha o subtítulo e a prévia desde a F1/F2.
- **Arquivos:** `templates/contas.html` e `templates/editar_conta.html` (novos),
  `templates/_conta_form_campos.html`, `ContaForm` em `financas/forms.py`, views `contas`,
  `editar_conta` e `marcar_conta_padrao` e rotas em `financas/urls.py`, `templates/base.html`
  (Ajustes/Mais), `financas/static/financas/navegacao.css` (menu Ajustes), `templates/rotina.html`
  (formulário no "+") e `financas/test_contas.py` (6 testes).
- **Testes:** login, criar com vírgula, editar, marcar padrão (desmarca a outra), padrão inativa
  recusada, avisos sem admin, Contas no Ajustes/Mais e Rotina com a lista primeiro. A suíte fechou
  em **429 OK** (7 novos + 58 da Efí em paralelo).
- **Decisão D-UX-6:** tela de Contas criada; o admin deixou de ser necessário para a conta padrão.

### F6 — Verificação · **concluída em 29/11 no código; celular pendente**

- **Verificado:** `manage.py check` sem issues; suíte **453 OK** (451 no fechamento + 2 da correção
  do celular); breakpoints 360/375 (uma coluna,
  barra inferior), 680 (Lançamentos em duas colunas), 720 (topo), 900 (Início em duas colunas),
  1024 (Mês em duas colunas) e 1280; `body` com `overflow-x: clip`; PWA com `theme_color
  #1e3a28`, `background_color #f1eee6` e ícones 192/512; `app.css` em `?v=2026-11-28a`.
- **Corrigido na F6:** o anel de foco não cobria `<summary>`; `summary:focus-visible` entrou no
  `app.css` e no teste de acessibilidade. O formulário de Lançamentos era escondido até 719px, mas
  a grade virava duas colunas em 680px; o corte foi para 679px, sem coluna vazia entre 680 e 719.
- **Correção pós-F6 (29/11):** no celular o Relatório do topo aparecia na barra (sem ícone e
  duplicado no "Mais") e o FAB cobria o menu "Mais". O `.navegacao .nav-completo` ficou escondido
  no celular (o Relatório mora só no "Mais", com ícone) e o FAB desceu para `z-index: 5`, abaixo da
  pilha do topo (10)/barra/menu. A versão dos CSS foi para `?v=2026-11-29a`; 2 testes de regressão.
- **`DESIGN.md`:** ganhou a seção 8 com os componentes da reestruturação (botão global, Início,
  Mês, Lançamentos, Ajustes/Contas, Rotina, breakpoints e foco).
- **Falta o dono:** a conferência visual e de toque no celular a 360/375px (P3-13/P3-16), incluindo
  o calendário da rotina, o "+ Lançar", o Ajustes/Mais e a Rotina. Nenhum dado real foi lido.

## 11. O que não muda

- Modelo de dado, migrations, regras de negócio, importação, autenticação e dois logins.
- Rotas atuais (as fases mantêm os nomes; só os rótulos mudam). As rotas novas são
  `/previstos/cadastros/` (F3) e `/contas/`, com a edição e o "tornar padrão" (F5).
- Paleta, tipografia e tokens da direção C; anti-patterns do `DESIGN.md`.
- Nenhuma funcionalidade nova: metas, rollover, cartão, filtro por pessoa, notificações,
  categorização manual assistida e relatório planejado × gasto ficam fora (G1).
- O check "Pago" continua sem criar `Movimento`; a importação continua sendo a fonte do gasto
  real.

## 12. Decisões do dono (G2)

| ID | Decisão | Recomendação | Alternativa |
| --- | --- | --- | --- |
| **D-UX-1** | Navegação no celular — **decidida em 27/11** | **Início, Lançamentos, Mês, Rotina, Mais + "+ Lançar"**; Relatório em "Mais" com prévia no Início | Relatório como aba e Rotina em "Mais" (não escolhida) |
| **D-UX-2** | Vocabulário — **decidida em 27/11** | **Manter "gasto fixo" e "gasto variável" (decisão de 27/11) e uniformizar**; abas "Mês" e "Relatório" com subtítulos | Renomear as abas para "Plano" e "Para onde foi" |
| **D-UX-3** | Herói do Início — **decidida em 27/11** | **Saldo das contas** (fiel ao briefing) | Livre no mês como herói (mais acionável, como Free to Spend/True Balance) |
| **D-UX-4** | Rótulo do check — **decidida em 28/11** | **Manter "Pago" com a linha de ajuda** ("marcar como pago não lança o gasto") | "Resolvido" ou "Já paguei" |
| **D-UX-5** | Total de Lançamentos — **decidida em 28/11** | **Alinhar ao "Gasto realizado"** (só categorias que entram no gasto) | Renomear para "Total de saídas" e manter o cálculo |
| **D-UX-6** | Tela de Contas — **decidida em 28/11** | **Criar em Ajustes e tirar o admin do fluxo** | Manter o admin por enquanto |

D-UX-1 a D-UX-6 estão fechadas. Decisão fechada entra neste documento com a data.

## 13. Suposições e como conferi

| Suposição | Como conferi |
| --- | --- |
| A suíte estava em 307 quando o plano foi escrito; antes da F1, em 340; depois da F2, em 404; da F3, em 414; da F4, em 422; da F5, em 429; da F6, em 453 | `.venv/bin/python manage.py test` em 29/11: **OK, 453 testes** (7 da F5 + 8 da F4 + 10 da F3 + 6 da F2 + 80 da Efí + 2 da correção do celular em paralelo) |
| A barra do celular esconde Relatório e Categorias | Li `base.html:39-49` e o `@media (max-width: 719px)` em `app.css:1547` |
| O total de Lançamentos não filtra "fora do gasto" | Li `views.py:257-259`; a home e o relatório filtram (`views.py:152-161`, `views.py:924-930`) |
| Não existe tela de Contas | Li `urls.py`: não há rota; os templates mandam para `admin:financas_conta_changelist` |
| O check "Pago" grava `ignorado` e não cria movimento | Li `views.py:856-886` e o comentário de decisão de 2026-11-22 |
| O comportamento dos apps pesquisados | Fontes na seção 16; telas não documentadas em texto estão marcadas "(inferido)" no relatório de pesquisa |
| Nenhum dado real foi lido | Não abri `db.sqlite3`, `.env`, extrato nem dump (decisão de 2026-11-01) |

## 14. Riscos

1. **Renomear tudo de uma vez quebra a memória do casal.** Mitigação: F1 só de texto e navegação,
   com glossário; se preferir, manter "Lançamentos" e "Rotina" e mudar só o que confunde.
2. **Esconder formulários atrás do "+" adiciona um toque.** Mitigação: botão sempre visível, na
   zona do polegar; no desktop, painel fixo.
3. **A Rotina perder destaque.** Mitigação: link no Início e decisão D-UX-1.
4. **A prévia por categoria pesar na home.** Mitigação: começar com uma linha e evoluir.
5. **Escopo virar feature creep.** Mitigação: a regra "só apresentação" na seção 11 e o gate de
   cada fase (G11).
6. **Outra sessão mexer nos mesmos arquivos.** Mitigação: G21; conferir o `git status` antes de
   cada fase e encaixar, nunca reverter.

## 15. Como medir se ficou simples

- **Teste de 5 segundos:** no celular, abrir o app e responder saldo, falta pagar e livre no mês
  sem rolar. Duas de três já é ganho; três de três é o alvo.
- **Teste de tarefa:** "lance um gasto de R$ 30 no mercado" em até 3 toques, a partir de qualquer
  tela.
- **Teste de descoberta:** "veja para onde foi o dinheiro deste mês" em 1 toque a partir do Início.
- **Teste do casal:** a esposa usa uma semana sem perguntar onde fica algo.
- **Auditoria de coerência:** cada conceito do glossário aparece com um único nome em todas as
  telas; nenhum link para o admin; nenhuma tela com mais de três números grandes.

## 16. Fontes

**Princípios de UX**
- NN/g — hierarquia visual, dashboards, progressive disclosure, estados vazios, heurísticas,
  consistência, duplicação, menus e testes de árvore:
  `nngroup.com/articles/visual-hierarchy-ux-definition/`, `dashboards-preattentive/`,
  `progressive-disclosure/`, `empty-state-interface-design/`, `ten-usability-heuristics/`,
  `consistency-and-standards/`, `duplicate-links/`, `mobile-navigation-patterns/`,
  `hamburger-menus/`, `tree-testing/`
- Material 3 — barra de navegação (3 a 5 destinos): `m3.material.io/components/navigation-bar/guidelines`
- Apple HIG — tab bars: `developer.apple.com/design/human-interface-guidelines/tab-bars`
- Baymard — formulários, labels e validação: `baymard.com/blog/checkout-flow-average-form-fields`,
  `baymard.com/blog/inline-form-validation`

**Apps internacionais**
- YNAB: `support.ynab.com` (spaces, getting started, reflect)
- Monarch: `help.monarch.com` (getting started, budget)
- Copilot: `help.copilot.money` (dashboard, quick start, web)
- Rocket Money: `help.rocketmoney.com`
- PocketSmith: `learn.pocketsmith.com` (mobile, calendar)
- Actual Budget: `actualbudget.org/docs/tour/`
- Wallet: `support.budgetbakers.com`
- Spendee: App Store e Google Play
- Emma: `help.emma-app.com`
- Mint: `pcmag.com` (review histórica)

**Apps brasileiros**
- Mobills: `mobills.zendesk.com` (planejamento mensal, categorias restantes)
- Organizze: `ajuda.organizze.com.br` (limite de gastos, começando)
- Nubank: `nu.com` (sala de imprensa, caixinhas)
- Inter: `blog.inter.co` (Bússola)
- C6: `c6bank.com.br/blog/c6-assistant`
- PicPay: `blog.picpay.com` e Reclame Aqui (descontinuação)
- Guiabolso: `techtudo.com.br` (tutorial)
- Noh: `noh.com.br/ajuda` (resumo de gastos)
- Minhas Finanças: `minhasfinancas.app.br`
- Wise/Nomad: Google Play e comparativos
