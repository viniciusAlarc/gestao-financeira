# gestao-financeira — Instruções do projeto

**Stack:** Django 5.2 · SQLite · templates + HTMX · PWA. Decidida em 2026-11-01 (D1).
Python 3.12 no `.venv` do projeto, no WSL (Ubuntu 24.04). Plano e fases em `docs-dev/a-codar/01-plano-desenvolvimento.md`.

> **Fonte das regras.** As regras universais e o perfil do dono moram em `~/Documents/IA`
> (`guardrails-ia/guardrails-core.md`, `cnr/como-trabalhamos.md` e `pessoal/sobre-mim.md`). A sessão
> aberta pelo Dev Valley carrega isso sozinha (perfil pessoal, `~/.claude-pessoal/CLAUDE.md`, que roda
> com o DeepSeek); o `CLAUDE.md` daqui só importa este arquivo. O que incide neste projeto está resumido
> abaixo, e este arquivo vence em conflito.

## O que este sistema é

Controle financeiro pessoal, privado, de duas pessoas (o dono e a esposa). Não é produto.
O problema não é registrar gasto, é **ver** para onde o dinheiro foi: responder sem esforço
"para onde foi o dinheiro deste mês" e "o que já está comprometido à frente".
Tela inicial: saldo, planejado do mês (entradas, gasto fixo, gasto variável), gasto realizado e
falta pagar (gasto fixo em aberto). As duas contas de login veem todos os dados
(conta conjunta); cada lançamento registra quem lançou em `criado_por`, e a lista de lançamentos
mostra o usuário. Uso principal no celular,
como web app responsivo (PWA), sem publicar em loja.

## Estado atual

Desenvolvimento da v1 por fases (8 no plano). O esqueleto do Django roda, o modelo de dado está
pronto (`Conta`, `Categoria`, `Movimento`, `GastoFixo`, `Previsto`, `Destinacao`,
`PlanoDestinacao`) e a tela inicial com saldo, gasto do mês e previsto em aberto está pronta e
verificada a 375, 360, 768 e 1280px. As fases 4 e 5 estão concluídas
e validadas por testes: gastos fixos mensais com check "Pago" e relatório do mês por categoria. A
fase 6 está implementada: as duas contas veem tudo, o lançamento registra a autoria, há logout e o
PWA tem manifest e ícones; falta a verificação de uso real (P3-9). Em 2026-11-08 entraram as funções
de uso diário (data editável, editar/desfazer lançamento, ignorar/reabrir previsto e navegação
entre meses), o previsto virou **gasto fixo mensal** (cadastro único que gera o previsto de cada
mês; o avulso ficou secundário) e ganhou a **tela de categorias** (criar, editar e desativar; tipo
fixo depois de criada). A **UI/UX foi revista** em 2026-11-08: cabeçalho com marca, barra inferior
no celular, topo no desktop, layout mais espaçado, mensagens por tipo e tema do PWA claro. A fase 7
(integrar o banco) mudou de caminho em 2026-11-09: **o Inter foi descartado** (a API é exclusiva de
PJ e não atende MEI) e o caminho escolhido é a **Pluggy pelo Open Finance, uso pessoal gratuito**
(Meu Pluggy + conector 200). O código do Inter foi removido do projeto em 2026-11-09; as credenciais da Demo App
e o item do MeuPluggy estão no `.env` do servidor e a importação da Pluggy foi validada em 2026-11-18
(dry-run, importação real, idempotência e fuso: P2-13 fechado). A categorização com as 23 categorias
da Pluggy e a recategorização do histórico foram concluídas em 2026-11-19 (P2-15 fechado). A rotina
automática (P2-21) está validada e roda duas vezes por dia. As migrations 0001 a 0006 estão
aplicadas no banco real. Em 2026-11-24 entrou a **rotina diária** (aba própria): tarefas por
pessoa, check que reinicia todo dia sem apagar o histórico e leitura da rotina do outro perfil;
a navegação ficou com seis abas. Em 2026-11-25, retomando a rodada do porão de 22/11, a tela de
**gastos previstos** passou a ser uma lista única do mês, com navegação de mês e o check "Pago"
(status `ignorado`, sem Movimento); entrou a **entrada fixa** (salário) na mesma lista e o bloco
**"Fixo do mês"** (entra, sai e sobra) na tela inicial; o previsto em aberto passou a ser só do
mês corrente. Em 2026-11-25 o dono escolheu a direção **A, "Papel e tinta"**, e ela foi
implementada: paleta de papel e verde, serifa nos títulos, cinco abas + "Mais" no celular, início
em número, lançamentos em duas colunas no desktop e previstos com os estados Pago, Atrasado e
Vence hoje. A proposta e a alternativa B ficam em `docs-dev/guias/DESIGN.md`; falta conferir no
celular (P3-16) e o self-host da fonte Fraunces (P4-9). As migrations 0007 (rotina) e 0008
(entrada fixa) foram aplicadas no banco do PC em 2026-11-25 e, com as 0009 a 0011, no servidor no
deploy de 2026-11-29. A suíte tem 443 testes, todos verdes. O lançamento
rápido aceita uma descrição opcional (2026-11-08), que a lista usa no lugar do nome da categoria. Em
2026-11-17 o app foi publicado no **PythonAnywhere, plano gratuito**, em
`https://viniciusapps.pythonanywhere.com` (commit `3c71e26`); a conta, as categorias e os gastos
fixos foram importados do banco do PC. Em 2026-11-18 a lista de lançamentos passou a mostrar quem
lançou; em 2026-11-19 o relatório passou a expandir os gastos de cada categoria. O uso real a dois
está em andamento (P3-9 encerrada em 2026-11-20). Em 2026-11-26 o app separou **gasto fixo
(compromissos)** (com vencimento e check) de **gasto variável (destinações)** (planejado mensal
por categoria, sem data e sem check): `Destinacao` e `PlanoDestinacao` (migration 0009), aba
**Mês** com os blocos de gastos fixos, gastos variáveis e entradas, e início com **Planejado do
mês** (entradas − gasto fixo − gasto variável = livre). A direção **C, "Verde profundo"**, foi
aplicada no mesmo dia. A 0009 está aplicada no PC (27/11) e no servidor (29/11); os 6
gastos fixos escolhidos pelo dono foram convertidos em 27/11 em 4 gastos variáveis por categoria
(Moradia, Pets, Transporte e Saúde), e o fluxo "Virar destinação" foi removido a pedido do dono;
novos gastos variáveis são criados pelo formulário da aba Mês. Em 2026-11-28 entraram a **F1, a
F2, a F3, a F4 e a F5 da reestruturação de UX** (documento 06): glossário uniforme (gasto fixo,
gasto variável, falta pagar), subtítulos em Mês e Relatório, link para o Relatório no Início, botão
global "+ Lançar", o novo Início (saldo herói, livre no mês, falta pagar, gasto realizado e prévia
por categoria), o novo Mês (ordem da equação, um único "+" e grupos por urgência), o novo
Lançamentos (lista primeiro, formulário no "+" e ações na edição), a tela de Contas e o menu
Ajustes; a Rotina ficou com a lista primeiro e o calendário ganhou cores mais vivas com contraste
AA. Em 29/11 a tarefa da rotina ganhou os dias da semana (ex.: seg a sex), com os dias fora dela
neutros no calendário e a seção "Outros dias" para editar; a migration 0011 foi aplicada no PC e
no servidor em 29/11.
A **F6** fechou a verificação de código e testes em 29/11 (foco dos `summary` e o corte de
680–719px do Lançamentos corrigidos); a revisão do celular no mesmo dia tirou o Relatório da barra
(ele mora no "Mais", sem ícone) e desceu o FAB para `z-index: 5`, abaixo do menu; falta a
conferência visual no celular (P3-13/P3-16). Também em 29/11 a rotina passou a ser gerenciável dos
dois lados: o usuário técnico da importação (Efí, Pluggy) saiu do seletor de perfis, e qualquer
perfil real cria, edita, exclui e marca tarefa na rotina do outro. No mesmo dia entrou a
**integração com o Efí Bank**
(substitui a Pluggy): as Fases 1 a 5 estão concluídas (cliente `financas/efi_api.py`, importador
`importacao_efi.py`, comando `importar_efi`, origem `efi` na migration 0010, endpoint
`POST /tarefas/importar-efi/`, coletor `scripts/efi_coletor.py`, corte no PC e no servidor com 1
Pix real e saldo de 121,33 conferido pelo dono, e a remoção do cliente, importador, comando,
testes e workflow da Pluggy). O histórico importado pela Pluggy fica no banco (G3), e o plano
segue em `docs-dev/a-codar/04-integracao-efi-bank.md`; a coleta é disparada pelo botão "Atualizar
agora" no app (o agendamento de 30 minutos saiu). O saldo do Início soma só as contas ativas
(decisão do dono em 29/11). O que foi feito fica em `PROGRESS.md`; o que está aberto, em
`PENDENCIAS.md`.

## Documentos de referência — consultar antes de implementar

| Documento                                      | Quando consultar                                                |
| ---------------------------------------------- | --------------------------------------------------------------- |
| `PENDENCIAS.md`                                | **Antes de codar** — rastreador único do que está aberto (G6)   |
| `PROGRESS.md`                                  | Memória oficial: o que foi feito e quando (G5)                  |
| `docs-dev/a-codar/01-plano-desenvolvimento.md` | O plano e as fases da v1                                        |
| `docs-dev/a-codar/05-compromissos-e-destinacoes.md` | Decisão e plano da separação entre gasto fixo e gasto variável (26/11) |
| `docs-dev/a-codar/06-reestruturacao-ux.md` | Plano e fases da reestruturação de UX (27/11; F1 a F6 concluídas no código em 29/11; conferência no celular pendente) |
| `docs-dev/a-codar/briefing-descoberta.md`      | Descoberta do produto, decisões D1–D6, perguntas em aberto (G7) |
| `docs-dev/guias/OPERACAO.md`                   | Como subir, derrubar e o que olhar quando não sobe (G14)        |
| `docs-dev/guias/DESIGN.md`                     | Antes de criar ou revisar peça visual (G19)                     |
| `docs-dev/painel.json`                         | Fases e entregas do plano em andamento (G14)                    |
| `docs-dev/a-codar/03-deploy-pythonanywhere.md` | Publicar, atualizar e fazer backup em produção                  |

## Regras técnicas deste projeto — invioláveis

1. **Segredo não entra no repositório nem em documento (G13).** Certificado, chave, `client_id`
   e `client_secret` vivem só no `.env`, que o `.gitignore` bloqueia. Não imprimir valor em
   terminal, log, print ou resposta: referenciar o nome da variável.
2. **Dado financeiro é dado pessoal.** Extrato, saldo e transação não vão para serviço externo,
   IA de terceiro ou web sem decisão explícita do dono (G20). **Decisão do dono em 2026-11-29:** a
   integração usa a **API Pix do Efí**, somente leitura (a Pluggy foi removida). Na coleta, o dado
   passa em memória pelo runner do GitHub Actions, com a decisão registrada no documento 04.
   **O assistente (DeepSeek, Claude) lê e escreve o código, nunca o dado real:** não abrir
   `db.sqlite3`, extrato, `.env` nem dump do banco, nem colar dado real em teste (decisão do dono,
   2026-11-01). Teste usa dado inventado.
3. **Ação irreversível espera o dono (G3).** Baixar e ativar certificado, criar integração no
   Internet Banking, conectar conta no provedor de Open Finance, mexer em servidor ou em banco:
   mostrar o comando e o efeito, e esperar o "pode".
4. **Não inventar endpoint nem campo (G1).** Os caminhos e campos do Efí seguem a documentação
   oficial (`dev.efipay.com.br`); rota ou campo fora da doc oficial é retrabalho, não iniciativa.
5. **Testes (G4).** Rodar `.venv/bin/python manage.py test` antes e depois de mexer no modelo.
   Linha de base em 2026-11-03: 62 testes; em 2026-11-30 a suíte está em 443, todos passando.
6. **Idioma:** conversa e documentação em pt-BR; código, nome de lib e termo técnico no original.
7. **Texto de interface:** só a primeira letra maiúscula ("Gastos previstos", não "Gastos Previstos").

## Como rodar

```bash
# na raiz do repositório, com o .venv do projeto
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver 0.0.0.0:8000
.venv/bin/python manage.py createsuperuser     # uma vez, para o primeiro login
.venv/bin/python manage.py test               # suíte do modelo
```

Porta, `ALLOWED_HOSTS` e erros conhecidos: `docs-dev/guias/OPERACAO.md`. A `SECRET_KEY` vem do
`.env` (`DJANGO_SECRET_KEY`) ou de `.django-secret`, gerado no primeiro start e ignorado pelo git.
Nunca escrever chave no código (G13).

### Integração com o banco (fase 7)

O caminho é o **Efí Bank pela API Pix**; a Pluggy foi removida em 2026-11-29. O PythonAnywhere não
faz certificado de cliente (mTLS), então o app **não chama a Efí**: o coletor
`scripts/efi_coletor.py` roda no GitHub Actions (pelo botão "Atualizar agora" no app ou à mão na
aba Actions), autentica com o certificado e as credenciais dos secrets, lê os Pix recebidos e
enviados e POSTa em
`POST /tarefas/importar-efi/`. O cliente (`financas/efi_api.py`), o importador
(`importacao_efi.py`) e o comando `importar_efi` estão testados. A conta de destino vem de
`EFI_CONTA`, a data mínima da importação de `EFI_DATA_CORTE` e o token do endpoint de `IMPORT_TOKEN`.

### Importação

O comando `importar_efi` (com `--dry-run` e `--conferir-saldo`) lê a Efí dia a dia e grava
`Movimento` com `origem=efi`. A idempotência é por `Movimento.id_externo` (`endToEndId`/`rtrId`).
O histórico importado pela Pluggy fica no banco: `Origem.PLUGGY` continua no modelo, como `INTER`.
A coleta é disparada pelo botão "Atualizar agora" (`financas/views.py`, `atualizar_efi`), que usa o
`GITHUB_TOKEN` do `.env` (token fino com Actions: write neste repositório), ou à mão na aba Actions.
O Pix recebido não traz o pagador: o payload real só tem `endToEndId`, `valor`, `chave` e
`horario`. A descrição cai em "Pix recebido", a categoria ativa cujo nome começa com "Pix recebid"
é usada automaticamente quando existe, e o dono categoriza e descreve o lançamento importado na
tela de detalhe (`categorizar_movimento`), sem mexer no valor e na data. O enviado traz o
`favorecido` porque o Efí iniciou o pagamento; o recebido não tem o pagador no dado do Pix.

## Onde este projeto roda (desenvolvimento no WSL; produção no PythonAnywhere)

- **Desenvolvimento:** WSL (Ubuntu 24.04), em `~/Documents/Projetos-pessoais/gestao-financeira`,
  codado pelo Dev Valley com o DeepSeek (perfil pessoal do Claude Code). A cópia antiga no Windows
  não é mais usada.
- **Produção (decidida em 2026-11-17):** PythonAnywhere, plano Beginner gratuito, em
  `https://viniciusapps.pythonanywhere.com`. Passo a passo em
  `docs-dev/a-codar/03-deploy-pythonanywhere.md`. O plano grátis expira todo mês e não tem backup
  automático. A coleta do Efí roda no GitHub Actions (o PythonAnywhere não faz mTLS); o servidor
  só recebe o POST do coletor.
- O `.venv` é de Linux: comando de Python no desenvolvimento é `.venv/bin/python ...`.
- O `.venv` foi criado sem pip (o WSL não tem o pacote `python3-venv`). Instalar dependência:
  `pip3 --python .venv/bin/python install -r requirements.txt`.

## Regras de processo

- **Fim de cada entrega:** `PROGRESS.md` atualizado na mesma resposta (G5); `PENDENCIAS.md` com
  o que abriu ou fechou (G6); `docs-dev/painel.json` só quando uma fase avança ou fecha (G14).
- **Fechamento (G11):** só declarar fase concluída depois de dizer item por item o que a doc
  pedia e o que foi feito. O que ficou para depois vai explícito, nunca em silêncio.
- **Outra sessão viva neste repositório (G21):** arquivo que mudou depois da minha leitura é
  trabalho dela — encaixar, nunca reverter.
