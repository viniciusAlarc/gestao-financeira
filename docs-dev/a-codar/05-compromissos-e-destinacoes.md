# 05 — Separar compromissos e destinações

> **Status:** implementado em 2026-11-26, fases A a C, com a conversão única feita em
> 2026-11-27 (6 gastos → 4 gastos variáveis por categoria). A 0009 está aplicada no PC; falta
> publicar no servidor.
> **Decisões do dono em 2026-11-26.** Pesquisa de referência: YNAB, Actual Budget,
> Firefly III, Monarch, PocketSmith, Goodbudget, Lunch Money, Organizze/Mobills e Copilot.
> **Base:** 288 testes passando em 2026-11-25 (conferir antes de mexer, G4).
>
> **Nomenclatura visível (2026-11-27):** "gasto fixo" = compromisso; "gasto variável" =
> destinação. Os modelos internos continuam `GastoFixo`, `Destinacao` e `PlanoDestinacao`.

## Execução (2026-11-26)

- Modelos `Destinacao` e `PlanoDestinacao` com a migration
  `0009_destinacao_planodestinacao_and_more`.
- `financas/destinacoes.py`: geração idempotente do plano do mês, atualização do mês
  corrente e gasto por categoria sem os pagamentos de compromisso (`previsto__isnull=True`).
- Aba **Mês** (rota `previstos` mantida) com o bloco de destinações: planejado, gasto,
  resta, barra e as ações "Remover do mês" / "Planejar este mês".
- Início com **Planejado do mês** (entradas − compromissos − destinações = livre) e o
  resumo das destinações; o `Fixo do mês` antigo saiu.
- Ação **Desativar** (gasto fixo + apaga o previsto aberto do mês). A conversão dos 6 foi
  uma ação única em 27/11; o fluxo "Virar destinação" foi removido a pedido do dono.
- Testes: `financas/test_destinacoes.py` (18 casos) e atualização de
  `test_entrada_fixa.py`, `TelaInicialTests` e `test_acessibilidade.py` (rótulo "Mês").
  Suíte total: **307 testes OK**.
- CSS isolado em `financas/static/financas/destinacoes.css` porque uma sessão paralela
  implementava a direção C no `app.css`; ela encaixou os ícones e o grid dos quatro
  cartões, sem conflito (G21).
- **Migration:** a 0009 foi conferida como aplicada no PC em 2026-11-27 (`migrate` sem
  nada a fazer); falta o servidor (P2-28).
- **Conversão (27/11):** os 6 gastos fixos viraram 4 gastos variáveis por categoria (Moradia,
  Pets, Transporte e Saúde); o Empréstimo Cons. foi desativado. O fluxo de conversão não
  existe mais; nova destinação é criada pelo formulário da aba Mês.
- **Branch:** o código ficou na branch atual (`refatoracao/integracao-efi-bank`), sem
  commit, porque havia mudanças não commitadas da Efí e a sessão de design C na mesma
  árvore (G21). Mover para `refatoracao/compromissos-destinacoes` quando o dono decidir.

## 1. O problema

Hoje o app só sabe modelar **compromisso**: algo com valor, vencimento e um pagamento
só. `GastoFixo` exige `dia_vencimento` e `conta` (`financas/models.py:223`), `Previsto`
exige `vencimento` e `conta` (`financas/models.py:315`), e o check "Pago" cria
**exatamente um movimento** com o valor cheio (`financas/views.py:615`).

A destinação não cabe nesse molde: não tem data, pode ser gasta em partes e o número
que importa é **planejado − gasto = resta**, não "pago/não pago". Hoje ela só entra
inventando vencimento, pagando de uma vez e virando "gasto fixo". A tela inicial piora
a leitura: o "sai fixo" soma só `GastoFixo` (`financas/views.py:160`), então a "sobra"
ignora o que foi destinado e mente para cima.

Os apps maduros separam três coisas: **compromisso** (bill, com data), **destinação**
(envelope/orçamento, sem data) e **meta de poupança** (piggy bank). A meta fica fora
desta entrega.

## 2. Decisões fechadas (2026-11-26)

| Tema | Decisão |
| --- | --- |
| O que é destinação | O planejamento mensal de **uma categoria de despesa** |
| Repetição | Cadastro mensal que repete; editar vale do mês atual para frente |
| Rollover | Não. O que não foi gasto não passa para o mês seguinte |
| Nomes na tela | **Gasto fixo** (compromissos, com data e check) e **Gasto variável** (destinações, sem data) |
| Histórico | Mês passado congela; desativar não apaga |
| Classificação dos gastos fixos de hoje | A lista da seção 6.1 |

### 2.1 O que fica de fora

Metas de poupança, rollover, calendário, subcategorias, fatura de cartão, gráfico de
projeção e categorização automática. O relatório com "planejado × gasto" fica como
fase opcional (seção 9, fase D).

## 3. Modelo de dado

### 3.1 Compromisso — o que já existe

`GastoFixo` e `EntradaFixa` continuam sendo o cadastro; `Previsto` continua sendo a
ocorrência do mês, com `vencimento`, `status` e `movimento`. Nada de schema muda aqui.
Só o texto da interface passa a dizer "compromisso" em vez de "gasto fixo".

O `Previsto` avulso continua sendo compromisso de uma vez, com data.

### 3.2 Destinação — novo cadastro

Novo modelo `Destinacao`:

| Campo | Tipo | Regra |
| --- | --- | --- |
| `categoria` | FK `Categoria` (PROTECT) | Só despesa ativa com `entra_no_gasto=True` |
| `valor` | `Decimal(15,2)` | Valor mensal planejado; mínimo 0,01 |
| `ativa` | `BooleanField` | Desativar para de gerar os meses seguintes |
| `criado_em` | `DateTimeField` | `auto_now_add` |

Restrição: **uma destinação ativa por categoria** (`UniqueConstraint` condicional em
`categoria` quando `ativa=True`). O nome na tela é o nome da categoria. Não existe
`descricao`, `vencimento`, `conta` nem `status`.

### 3.3 Plano do mês — ocorrência

Novo modelo `PlanoDestinacao`:

| Campo | Tipo | Regra |
| --- | --- | --- |
| `destinacao` | FK `Destinacao` (PROTECT) | |
| `competencia` | `DateField` | Primeiro dia do mês |
| `valor` | `Decimal(15,2)` | Cópia do cadastro no mês; congela o histórico |

Restrição: único por `(destinacao, competencia)`. Índice por `competencia`.

Por que duas tabelas: editar o cadastro não pode reescrever o passado. O plano do mês
é a fotografia; o cadastro é a intenção. É o mesmo padrão de `GastoFixo` → `Previsto`.

### 3.4 Como o gasto é calculado

```
gasto = soma de Movimento no mês, da categoria da destinação,
        com tipo=despesa, cancelado=False,
        e previsto__isnull=True
resta = plano.valor - gasto
```

O filtro `previsto__isnull=True` exclui os pagamentos de compromisso feitos pelo
check "Pago" (o movimento nasce ligado ao `Previsto`, `financas/models.py:377` e
`financas/views.py:615`). Assim, uma categoria pode ter compromisso e destinação sem
contar o mesmo dinheiro duas vezes: o compromisso paga a conta, a destinação cobre o
resto.

**Regra operacional:** compromisso se paga pelo check. Se for lançado como movimento
manual solto, ele entra no gasto da destinação e o número mente. A tela "Mês" deve
dizer isso em uma linha de ajuda.

`resta` pode ficar negativo; a tela mostra "estourou" sem bloquear o lançamento.

### 3.5 Geração e edição

- `garantir_destinacoes_do_mes(referencia=None)` cria o `PlanoDestinacao` de cada
  destinação ativa no mês, idempotente, igual a `garantir_previstos_do_mes()`
  (`financas/gastos_fixos.py`). Chamada no início e na tela "Mês".
- Editar o cadastro atualiza o plano do **mês corrente**; meses anteriores não mudam.
- Desativar para de gerar os meses seguintes. O plano do mês corrente fica (foi
  planejado) e a tela mostra a destinação como inativa.
- Ação **"Remover do mês"** apaga só o `PlanoDestinacao` do mês selecionado; o
  cadastro e os gastos da categoria continuam. Serve para o mês em que a destinação
  não vale.
- Categoria desativada ou fora do gasto: a destinação não gera plano novo. O plano
  antigo fica no histórico.

## 4. Telas

### 4.1 Aba "Mês" (a atual "Previstos")

A rota continua `previstos` para não quebrar link/teste; só o rótulo visível vira
**Mês**. A tela tem três seções visíveis, cada uma com a listagem primeiro e o cadastro
atrás de um botão "Adicionar ...":

1. **Gastos fixos** — despesas com vencimento, estados Pago / Atrasado / Vence hoje,
   check "Pago" e o total "Falta pagar". O cadastro fica no botão "Adicionar gasto fixo".
2. **Gastos variáveis** — por categoria: planejado, gasto, resta e uma barra simples.
   Sem check e sem vencimento. Ações: "Editar", "Remover do mês"/"Planejar este mês".
   O cadastro fica no botão "Adicionar gasto variável".
3. **Entradas** — receitas do mês, com check "Recebido" e o total "A receber". O
   cadastro fica no botão "Adicionar entrada fixa".

No fim, recolhidos: **Gerenciar cadastros** (editar/desativar os cadastros, inclusive
inativos) e **Gasto fixo avulso**.

O formulário de gasto variável pede categoria e valor mensal. A categoria lista só
despesa ativa com `entra_no_gasto=True`, e avisa quando a categoria já tem gasto fixo
(o pagamento dele não entra no gasto variável).

### 4.2 Início

O bloco "Fixo do mês" vira **"Planejado do mês"**:

```
Entradas
  − Gasto fixo do mês (pagos + abertos; o `ignorado` é o "Pago" e continua no planejado)
  − Gasto variável planejado
  = Livre no mês
```

Abaixo continuam:

- **Gasto realizado** — realizado, como hoje.
- **Gasto fixo em aberto** — só despesas abertas do mês corrente.
- **Gasto variável** — total planejado, gasto e resta do mês.

`entradas` e `gasto fixo` saem dos `Previsto` do mês (fixos + avulsos), não da soma
dos cadastros. `gasto variável` sai dos `PlanoDestinacao`. O contexto antigo
(`entra_fixo`, `sai_fixo`, `sobra_fixa`) sai; os testes de `TelaInicialTests` mudam.

### 4.3 Relatório (fase D, opcional)

Na tabela por categoria, acrescentar **planejado**, **gasto** e **resta** para as
categorias com destinação no mês. Não entra na primeira entrega.

## 5. Conversão dos dados de hoje

### 5.1 Classificação do dono (2026-11-26)

**Viram gasto variável (6):**

| Gasto fixo de hoje |
| --- |
| limpeza casa |
| Cuidado da Pietra |
| Terapia Kethlen |
| Gasolina |
| Ração Estrelinha |
| Ração Julieta |

**Continuam compromisso (11):** Academia Vinícius, Albúm Kethlen, Aluguel, Cartão de
Todos Kethlen, Consulta Pietra, Dentista Vinícius (parcela), Internet, MEI Vinícius,
Plano de celular Kethlen, Seguro Uno, Água + Luz.

**Sai da lista:** Empréstimo Cons., desativado em 27/11; o previsto pago do mês ficou no
histórico (seção 5.3).

**As duas rações:** Estrelinha e Julieta estavam na mesma categoria (Pets) e viraram uma
destinação só, com a soma; para separar, crie categorias próprias.

### 5.2 Conversão única (27/11/2026) — fluxo removido

A conversão foi feita uma vez por script, a pedido do dono (2026-11-27), porque o app
**não deve ter** um botão de "virar destinação": quem quiser um gasto variável novo usa o
formulário **"Adicionar gasto variável"** na aba Mês.

O script seguiu a regra que a fase C previa: criou a destinação (ou somou na já ativa da
categoria), desativou o `GastoFixo`, apagou o `Previsto` do mês corrente e atualizou o
plano do mês. Meses anteriores ficaram.

Resultado: 6 gastos fixos viraram **4 gastos variáveis**, porque o modelo é um gasto variável
por categoria:

| Gasto variável | Gastos fixos que entraram |
| --- | --- |
| Moradia | Cuidado da Pietra + limpeza casa |
| Pets | Ração Estrelinha + Ração Julieta |
| Transporte | Gasolina |
| Saúde | Terapia Kethlen |

Para separar Cuidado da Pietra de limpeza casa, ou as duas rações, é preciso criar
categorias próprias e destinações; o valor atual está somado na categoria compartilhada.
O Empréstimo Cons. foi desativado; o previsto pago deste mês ficou no histórico.

### 5.3 Empréstimo Cons.

Excluir de verdade o cadastro é bloqueado pelo banco quando já existe `Previsto`
gerado (`on_delete=PROTECT`), e apagar os previstos perderia o histórico. O caminho
do app é **desativar**. Para tirar do mês corrente, a ação de desativar também apaga o
`Previsto` aberto do mês (não tem movimento, então não há histórico a perder).
Os meses passados e o cadastro ficam.

Se o dono quiser apagar fisicamente mesmo assim, o comando e o efeito são mostrados
antes, e só roda depois do "pode" (G3). A recomendação é desativar.

### 5.4 Categorias compartilhadas

A classificação tem pares que podem morar na mesma categoria (Pietra, Kethlen, carro,
casa). Antes de codar, rodar uma consulta **só de leitura** que mostra descrição e
categoria de cada gasto fixo (sem valores). Se houver sobreposição, a regra do
`previsto__isnull=True` resolve o pagamento feito pelo check; o que for lançado à mão
continua contando na destinação. O plano da tela deixa isso explícito.

## 6. Migrations, branch e rastreio

- **Migration:** `0009_destinacao_planodestinacao_and_more` criada em 2026-11-26.
  A Efí passa a usar 0010; o plano `04-integracao-efi-bank.md` e o P2-27 precisam
  acompanhar. Não editar o plano 04 sem o dono.
- **Branch:** `refatoracao/compromissos-destinacoes`, separada da Efí. A árvore de
  trabalho tem mudanças não commitadas da Efí (`04`, `PENDENCIAS.md`, `PROGRESS.md`,
  `painel.json`); antes de criar a branch, o dono decide se elas vão commitadas na
  branch da Efí ou se ficam para depois. Não misturar as duas entregas (G21).
- **Sem migration de dados:** a conversão dos 6 é feita pela ação da seção 5.2, com o
  dono clicando. Nada de adivinhar qual gasto fixo é destinação.
- **Rastro:** ao codar, `PROGRESS.md` na mesma resposta (G5), `PENDENCIAS.md` com o
  que abrir/fechar (G6) e `docs-dev/painel.json` só se uma fase avançar (G14).

## 7. Testes

**Antes de mexer:** `.venv/bin/python manage.py test` e registrar a linha de base
(esperado: 288). **Depois:** rodar de novo; falha nova é desta entrega.

Casos novos:

- `Destinacao`: uma ativa por categoria; categoria precisa ser despesa ativa e
  `entra_no_gasto=True`.
- `PlanoDestinacao`: único por `(destinacao, competencia)`.
- Geração idempotente no mesmo mês.
- Editar cadastro atualiza o plano do mês corrente e não o do mês passado.
- Desativar para de gerar o mês seguinte; o plano do mês corrente fica.
- "Remover do mês" apaga só o plano, não o cadastro nem os movimentos.
- Gasto da destinação: soma dois pagamentos parciais; ignora cancelado, outro mês,
  outra categoria e receita; ignora movimento ligado a `Previsto`; aceita resta
  negativo.
- O fluxo "Virar destinação" não existe mais; a conversão dos 6 foi uma ação única e não
  tem teste de tela. A aba Mês cria destinação pelo formulário.
- Desativar gasto fixo apaga o previsto aberto do mês.
- Início: entradas, compromissos, destinações e livre com fixos + avulsos; o
  `ignorado` (Pago) continua no planejado;
  `gasto_mes` e `previsto_aberto` continuam certos.
- Tela "Mês": navegação de mês, gastos variáveis do mês, formulários, entradas com
  "Recebido"/"A receber" e permissões dos dois logins.
- Testes antigos de `TelaInicialTests` e `GastosPrevistosTests` atualizados para o
  contexto e o texto novos.

Dado real não entra em teste; tudo inventado (decisão de 2026-11-01).

## 8. Fases

| Fase | Entrega | Critério de pronto |
| --- | --- | --- |
| A | `Destinacao`, `PlanoDestinacao`, geração, cálculo e testes de modelo | Suíte verde; nenhuma tela ainda |
| B | Formulário, edição, "Remover do mês", aba "Mês" e início | Telas funcionando; testes de tela verdes |
| C | Conversão única dos 6 (feita em 27/11) e desativar o Empréstimo; fluxo de conversão removido | 4 gastos variáveis por categoria; Empréstimo inativo; histórico intacto |
| D (opcional) | Relatório planejado × gasto por categoria | Só depois do uso real da fase C |

Cada fase fecha com o checklist do G11 e o rastro do G5/G6.

## 9. Suposições e como conferi

| Suposição | Como conferi |
| --- | --- |
| `Movimento.previsto` identifica pagamento de compromisso feito pelo check | Lido em `financas/models.py:377` e `financas/views.py:615` |
| A tela inicial hoje soma só `GastoFixo` no "sai fixo" | Lido em `financas/views.py:160` |
| `GastoFixoForm` tem `ativo` e desativar não apaga o previsto aberto do mês | Lido em `financas/forms.py:138` e `financas/views.py:492` |
| A próxima migration livre é 0009 | `ls financas/migrations` mostra 0001–0008; o plano 04 reserva 0009 |
| A suíte está em 288 testes | Registrado em `AGENTS.md`/`PENDENCIAS.md`; confirmar rodando antes de mexer |
| As 6 destinações são categorias de despesa ativas | **Não conferido.** A consulta de categoria da seção 5.4 confirma |
| Não há outra sessão mexendo nos mesmos arquivos | **Não conferido.** A árvore tem mudanças da Efí; G21 |

## 10. Riscos e decisões resolvidas

1. **Sobreposição de categoria:** resolvida por aviso e pela regra
   `previsto__isnull=True`; a tela não bloqueia. Compromisso se paga pelo check.
2. **Número da migration:** 0009 é desta entrega; a Efí vai para 0010.
3. **Empréstimo Cons.:** desativar + apagar o previsto aberto do mês
   (implementado); o cadastro e os meses passados ficam.
4. **Relatório planejado × gasto:** fica para a fase D, depois do uso real.
5. **Renda variável:** o "Livre no mês" usa as entradas previstas; se a renda não for
   fixa, o número é plano, não promessa.
6. **Branch:** o código ficou na branch atual por causa das mudanças da Efí e da sessão
   de design C na mesma árvore (G21); mover quando o dono decidir.

## 11. Próximo passo

1. A 0009 está aplicada no PC (27/11) e a conversão dos 6 está feita (4 gastos variáveis).
2. Novo gasto variável: usar **Adicionar gasto variável** na aba Mês; "Virar destinação"
   não existe mais.
3. Conferir no celular (P3-16) e publicar no servidor com a 0009.
4. Fase D (relatório planejado × gasto) só depois do uso real.
