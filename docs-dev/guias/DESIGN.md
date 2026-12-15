# Design do gestao-financeira

> **Estado: direção C, "Verde profundo", escolhida pelo dono em 2026-11-26 e aplicada no app.**
> Ela herda a paleta da direção A (escolhida em 2026-11-25) e muda escala, tipografia e a faixa
> verde do saldo. A e B ficam como registro das etapas anteriores. A auditoria original foi feita
> em 25/11/2026 sobre `templates/`, `financas/static/financas/app.css` e o
> `manifest.webmanifest`, já com a rotina diária e a barra de seis abas.

## 1. O problema (auditoria curta)

O app não parece "de IA" por falta de componente, e sim por **falta de contraste de hierarquia e
de identidade**. Os pontos concretos:

| Onde | O que está hoje | Efeito |
| --- | --- | --- |
| Tela inicial | Três cartões iguais (`dl.painel`), rótulo de 11px em caixa alta e número de 2rem; o saldo só se diferencia pela cor | O saldo, o gasto e o previsto têm o mesmo peso; a ordem "saldo → fixo → gasto → previsto" não existe |
| Navegação no celular | Seis abas com rótulo de 10px (`0.625rem`); "Lançamentos" vira "Lançar"; o ativo é só um ponto de 4px | O texto é o menor da tela e o destino atual quase não se vê |
| Listas | Lançamentos e previstos usam a mesma linha de 44–52px, sem estados visuais | Pago, atrasado e vence hoje não se distinguem; o pago era apenas cinza |
| Leitura do mês | Previstos não tinha navegação de mês e a tela inicial somava o aberto de todos os meses | O mês não era uma unidade de leitura |
| Paleta | `--acento: #18181b` (quase preto), verde e vermelho só nos números | Correta, mas sem identidade; tudo é cinza-neutro |
| Tipografia | Fonte do sistema; títulos com o mesmo peso dos rótulos | Nenhum contraste de família ou de escala |
| PWA | Tema `#f6f7f9` | Claro e neutro; combina com o fundo, mas não dá personalidade |

O que **não** é problema: alvo de toque, foco visível, contraste de texto e a estrutura dos
formulários. As duas direções mantêm essas conquistas.

## 2. Direções propostas

Duas direções entregues, cada uma com amostra estática e sem rede. A escolha é do dono; nenhuma
foi aplicada.

### A — Papel e tinta · **escolhida em 2026-11-25**

- **Ideia:** editorial e quente. A hierarquia vem da tipografia e das linhas, não de cartões
  iguais; o saldo é um número grande sem caixa, e o fixo é um bloco de três colunas.
- **Paleta:** fundo `#F3EEE4` · superfície `#FBF8F1` · superfície alta `#EDE5D6` · linha
  `#D8CFBD` · texto `#211D16` · texto médio `#5A5244` · acento `#2F5D45` · positivo `#256B4E` ·
  negativo `#A23B2A` · atenção `#8A5A12`.
- **Tipografia proposta:** Fraunces nos títulos (SIL OFL 1.1, para self-host; **não baixada nesta
  tarefa**). Texto e números na fonte do sistema, com números tabulares. A amostra substitui a
  Fraunces por Georgia/Palatino.
- **Onde brilha:** leitura calma, cara de caderno; bom para o uso a dois.
- **Onde exige cuidado:** títulos serifados podem soar "retrô"; a fonte self-hosted precisa entrar
  no build.
- **Amostra:** `docs-dev/design/amostras/direcao-a.html`

### B — Noturno de bolso · alternativa não escolhida

- **Ideia:** painel escuro, denso e calmo. Superfícies em camadas e um único teal como acento;
  cartões arredondados; o saldo é um cartão e os números são sempre o herói.
- **Paleta:** fundo `#0F141B` · superfície `#161D26` · superfície alta `#1E2733` · linha
  `#2A3542` · texto `#F2F6FA` · texto médio `#B6C2CF` · acento e positivo `#5AC8B0` · negativo
  `#FF8A7A` · atenção `#F2C46D`.
- **Tipografia proposta:** Inter nos títulos e no texto (SIL OFL 1.1, para self-host; **não
  baixada nesta tarefa**). A amostra usa a fonte do sistema com peso 700 nos títulos e números
  tabulares.
- **Onde brilha:** contraste alto, leitura no escuro, cara de app de banco.
- **Onde exige cuidado:** tema escuro no PWA (`theme-color`, `manifest.webmanifest` e barra do
  sistema); legibilidade no sol; conferir contraste dos estados.
- **Amostra:** `docs-dev/design/amostras/direcao-b.html`

### C — Verde profundo · **escolhida em 2026-11-26**

- **Origem:** o dono enviou o print de um template de Squarespace ("Kinsley Prep") como referência.
  O CSS de campo do template confirmou a paleta (`--lightAccent-hsl: 27,26%,93%` ≈ `#F2EDE9` de fundo
  e `--black-hsl: 124,25%,11%` ≈ `#152316` de texto), ou seja, **a mesma família de cor da direção
  A**. O que muda é a escala: serifa de alto contraste em títulos e números, faixa verde profunda no
  topo, cartões de linha fina com muito ar e etiqueta pequena em caixa alta.
- **Paleta:** verde profundo `#1E3A28` · papel `#F1EEE6` · papel alto `#F8F6F0` · creme `#EFE9DA`
  · tinta `#16241B` · positivo `#2C6A4A` · negativo `#A03A28` · atenção `#8A5A12` · linha `#D9D3C4`.
- **Tipografia proposta:** serifa nos títulos e em **todos os números** (Fraunces quando entrar o
  P4-9; a amostra usa Georgia/Palatino); texto pequeno e rótulo na sans do sistema, em caixa alta com
  espaçamento de letra.
- **Ideias que ela traz:** o saldo vira uma faixa verde de topo (único bloco escuro, maior número do
  app); o fixo do mês ganha ícones geométricos de traço em cartões com muito vazio; gasto e previsto
  se separam por linha, não por caixa.
- **Onde exige cuidado:** a fonte serifada de alto contraste é o que faz o desenho funcionar, então o
  self-host da Fraunces deixa de ser pendência cosmética e passa a ser parte da direção; o verde
  profundo em tela não pode engolir o contraste dos estados (pago, atrasado, vence hoje).
- **Amostra:** `docs-dev/design/amostras/direcao-c.html` (estática, sem rede).
- **Estado:** **escolhida e aplicada em 2026-11-26.** O `app.css` foi reescrito com os tokens
  abaixo e as telas ganharam a faixa verde, os cartões com ícone de traço e a serifa nos números.
  A textura de bolhas do modelo ficou de fora: é imagem, não CSS.

## 3. Princípios de componente

1. **Um número por bloco**, com rótulo curto e uma nota de uma linha. O número é o herói; não há
   chip de ícone em indicador.
2. **Fixo do mês em três partes** (entra fixo, sai fixo, sobra fixa). O texto deixa claro que o
   gasto do mês é o realizado e que os dois **não se somam**.
3. **Lista do mês** em ordem de vencimento, uma linha por item, alvo de toque ≥44px. O estado
   aparece por **texto + cor**, nunca só pela cor.
4. **Pago** é verde, com check e o rótulo "Pago"; aberto é neutro; atrasado e vence hoje têm
   estado próprio (a direção A mostra os três; a B mantém a mesma lógica).
5. **Navegação** com seis destinos. No celular, cinco na barra + "Mais" (A) ou seis com rótulo
   curto; o item ativo tem fundo tingido, não só um ponto.
6. **Formulários** com rótulo em cima, campo de 44px, erro ligado ao campo (`aria-describedby`) e
   um único botão primário.
7. **Números tabulares** em valores, datas e percentuais; descrição com quebra (`overflow-wrap`).
8. **Tokens no `:root`**; claro e escuro por token, sem cor solta no componente.
9. **Calendário da rotina** com quatro níveis (nenhuma, parcial, maioria, todas); dia sem tarefas
   ou futuro fica neutro. A cor preenche a célula inteira, com o número e a fração "3/4" dentro: a
   fração repete o dado para o dia não depender só de cor. Hoje tem contorno de 2px e o dia
   selecionado tem anel externo, nunca filete em aresta. Fundo, borda e texto vivem nos tokens
   `--rotina-*`; a escala ficou mais viva em 2026-11-28 e o contraste AA foi conferido
   (7,26 / 7,51 / 8,24 / 4,92). Desde 2026-11-29 a tarefa escolhe os dias da semana em chips de
   contorno inteiro (44px, checkbox nativo e o marcado tingido); dia fora da tarefa não entra no
   total e aparece como "sem tarefas", não como dia zerado.

## 4. Anti-patterns (G19)

Vale para a rodada 2 e para qualquer peça nova:

- **Proibido filete colorido em aresta**: `border-left`/`border-top` de 2px ou mais, barra em
  `::before`/`::after`, `box-shadow: inset 3px 0 0` ou gradiente de parada dura fingindo filete.
- **Sem gradiente** em fundo de card ou header.
- **Sem chip de ícone colorido** em card de KPI/resumo.
- **Sem pílula grande de cor viva** (`border-radius: 50px`); raio pequeno.
- **Sem sombra pesada** em item de listagem.
- A cor de identidade vive no **texto, no número, no ponto ou no badge**; a borda do container não
  é portadora.
- Estado "selecionado" usa **contorno inteiro**, não faixa.
- **Reusar classe existente conta como escrever a peça**: copiar um `.note`/`.card` traz o filete
  junto.

## 5. O que a amostra não é

- Não é o app: HTML estático, dados inventados, sem JavaScript, sem rede e sem fonte baixada.
- A direção C foi escolhida em 26/11 e aplicada no app; A e B ficam como registro.
- Não altera `templates/`, `financas/` nem o PWA.

## 6. Próximo passo

1. A escolha (C) está registrada com data no `PROGRESS.md` e a direção foi aplicada no app em
   2026-11-26: tokens, faixa verde do saldo, cartões de linha fina com ícone de traço, serifa nos
   números, listas e estados, tema do PWA.
2. Falta a fonte Fraunces self-hosted (SIL OFL 1.1): na C a serifa é a espinha do desenho e o app
   segue com a serifa do sistema. Fica como P4-9.
3. Falta a textura de bolhas da faixa verde, que no modelo é imagem, não CSS. Fica para quando
   houver um asset leve.
4. Falta a conferência no celular e a 360/375px (P3-16).

## 7. Como abrir as amostras

Os arquivos abrem offline no navegador. Na vila, o link é:

- A: `http://localhost:4777/api/arquivo?path=/home/vinicius/Documents/Projetos-pessoais/gestao-financeira/docs-dev/design/amostras/direcao-a.html`
- B: `http://localhost:4777/api/arquivo?path=/home/vinicius/Documents/Projetos-pessoais/gestao-financeira/docs-dev/design/amostras/direcao-b.html`

Abaixo de 860px aparece a barra inferior; a partir de 860px, a navegação do topo. Abrir a 360px e
a 1280px para conferir a leitura e a ausência de rolagem horizontal.

## 8. Componentes da reestruturação de UX (F1 a F6, 2026-11-28/29)

As telas novas seguem a direção C e os anti-patterns da seção 4. Onde cada peça mora:

- **Botão global “+ Lançar”** (`navegacao.css`), revisado em 15/12. A ação acompanha a marca no cabeçalho fixo durante a rolagem e abre `?novo=1#novo`. A barra inferior fica livre para os cinco destinos. Escape fecha os menus e devolve o foco.
- **Início** (`inicio.css`): saldo herói, "Livre no mês" com a conta por extenso, "Falta pagar" e
  "Gasto realizado" em linhas clicáveis, prévia de cinco categorias (três no celular) e "Primeiros
  passos" no estado vazio; duas colunas a partir de 900px.
- **Mês** (`mes.css`): ordem entradas → gastos fixos → gastos variáveis → livre; um único
  "+ Adicionar" (`?novo=`); grupos Atrasadas/Esta semana/Mais tarde/Pagas; cadastros em
  `/previstos/cadastros/`; duas colunas a partir de 1024px.
- **Lançamentos** (`lancamentos.css`): lista primeiro; formulário em painel no desktop e `?novo=1`
  no celular, com Valor, Categoria e Data e a descrição em detalhes; a linha é um link para a
  edição/detalhe, onde mora o Desfazer.
- **Ajustes** (`navegacao.css`): menu no topo do desktop (Categorias, Contas, Sair) e Contas no
  "Mais" do celular; no celular o Relatório do topo fica escondido e mora no "Mais", sem ícone,
  junto de Categorias, Contas e Sair. A tela de Contas usa o formulário padrão.
- **Rotina**: lista primeiro e "Nova tarefa" atrás do "+"; o calendário usa a escala da seção 3,
  item 9.
- **Breakpoints:** 360/375 (uma coluna, barra inferior), 680 (Lançamentos em duas colunas), 720
  (topo), 900 (Início em duas colunas), 1024 (Mês em duas colunas) e 1280. O `body` tem
  `overflow-x: clip`.
- **Foco de teclado:** `a`, `button`, `input`, `select`, `summary` e `textarea` têm o anel de 2px
  (`app.css`); o `<summary>` entrou na F6.


## 9. Revisão responsiva de 15/12/2026

- As páginas com painéis chegam a 70rem. Os formulários de edição e as listas simples mantêm largura de leitura de até 44rem. A partir de 900px, Rotina, Categorias e Cadastros usam duas colunas.
- A superfície clara usa `--superficie` e os controles usam `--raio-pequeno`. Reservar a sombra leve aos menus. Os rótulos dos campos ficam em caixa normal.
- Início e Mês usam `_resumo_plano.html` para alinhar as parcelas do planejamento. Os percentuais em texto seguem pt-BR. Para a largura das barras em CSS, aplicar `unlocalize` para produzir o ponto decimal.
