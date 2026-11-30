# Integração Efí Bank no lugar da Pluggy — plano

> Escrito em 2026-11-26, na branch `refatoracao/integracao-efi-bank`. Estado: **Fases 0 a 5
> concluídas em 2026-11-29** (a Fase 6, webhook em tempo real, é opcional e só valeria na opção B).
> As decisões de produto e de conta foram fechadas pelo dono em 2026-11-28 (seção 11); a lista do
> que está aberto continua no `PENDENCIAS.md` (G6), hoje as conferências de celular (P3) e a Fase 6
> opcional.

## 1. O pedido

Trocar a Pluggy/Open Finance pela API do Efí Bank, integrando a conta Efí do dono, para ter
controle direto da fonte e dados mais atualizados.

O que muda no produto, antes de qualquer código: o app deixa de ler o extrato pelo agregador e
passa a ler **só o que passa pela conta Efí**. O que acontece fora dela (outro banco, cartão de
crédito, dinheiro) continua manual ou fica de fora. A troca é de fornecedor **e** de escopo de
dado; por isso as perguntas da seção 8.

## 2. O que a Efí oferece (conferido na doc oficial em 2026-11-26)

| Recurso | O que entrega | Endpoints e caminhos |
| --- | --- | --- |
| API Pix | Pix recebidos, Pix enviados, devoluções e saldo | `GET /v2/pix?inicio=&fim=`; `GET /v2/gn/pix/enviados?inicio=&fim=`; `GET /v2/gn/saldo/` |
| Webhooks Pix | Pix recebido, Pix enviado (`REALIZADO`/`NAO_REALIZADO`) e devoluções, em tempo real | `PUT /v2/webhook/:chave` (e `GET`/`DELETE`) |
| Extrato de conciliação | Relatório **por dia** (data anterior à corrente), CSV, com Pix, TED, tarifas e saldos | `POST /v2/gn/relatorios/extrato-conciliacao`; `GET /v2/gn/relatorios/:id` |
| API Extratos (CNAB 240) | Arquivo de extrato diário, com recorrência e download | `GET /v1/extrato-cnab/arquivos`; `GET /v1/extrato-cnab/download/:nome_arquivo`; `POST /v1/extrato-cnab/agendar` |

- Base da API Pix: produção `https://pix.api.efipay.com.br`, homologação
  `https://pix-h.api.efipay.com.br`.
- Base da API Extratos: produção `https://extratos.api.efipay.com.br/v1`, homologação
  `https://extratos-h.api.efipay.com.br/v1`.
- Autenticação das duas: OAuth2 `client_credentials` (`POST /oauth/token`, Basic Auth com
  `Client_Id`/`Client_Secret`) **mais certificado de cliente (mTLS) em toda requisição**, inclusive
  na do token. O certificado é **emitido pela própria Efí**, em API → Meus Certificados, no formato
  `.p12` ou `.pem`. Não é e-CNPJ, não precisa comprar certificado.
- O download do certificado só acontece no momento da criação; limite de cinco por ambiente.
- **Não há um endpoint de extrato completo em JSON.** A home da doc fala em CSV/JSON/OFX, mas a
  página da API Extratos documenta CNAB 240 e a de conciliação, CSV. A promessa de JSON/OFX fica
  como **não confirmada** até prova em homologação.

## 3. Restrições que definem o desenho

1. **Toda chamada à Efí exige certificado de cliente.** O PythonAnywhere **não suporta certificado
   de cliente**, nem de saída nem de entrada — resposta do suporte: *"You cannot do client
   certificates on PythonAnywhere."* Então o app hospedado lá não consegue falar com a Efí.
2. **O webhook exige mTLS de entrada.** A Efí entrega a notificação apresentando certificado, e o
   servidor precisa exigi-lo (há um proxy Nginx oficial da Efí para isso:
   `github.com/efipay/mtls-webhook`). O PythonAnywhere também não faz isso.
3. **Tarifas, conferidas na conta do dono em 2026-11-28** (conta MEI, menu API presente):
   - Pix recebido de mesma titularidade: grátis.
   - Pix recebido de outra titularidade: 30 grátis por mês e depois **1,19% por recebimento**.
   - Pix enviado: grátis pelo web, Android e iOS; **via API** é R$ 0,50 até R$ 42,10 e 1,19%
     acima disso.
   O app **só lê** (saldo, recebidos e enviados): nenhuma chamada de envio, então a tarifa de
   envio por API não se aplica. A tarifa de recebimento continua valendo para o dinheiro que
   entra na conta, fora do controle do app. A conta tem **uma chave Pix aleatória**.
4. **O plano grátis do PythonAnywhere expira a cada mês** e não tem backup automático.

## 4. Três arquiteturas possíveis

| | A. PythonAnywhere + coletor no GitHub Actions | B. Servidor próprio (VPS) | C. PythonAnywhere + coletor no PC |
| --- | --- | --- | --- |
| Custo novo | R$ 0 | ~R$ 25–40/mês + domínio (~R$ 40/ano), a confirmar | R$ 0 |
| Onde roda o mTLS | no runner do GitHub (funciona) | no próprio servidor (funciona) | na máquina do dono (funciona) |
| Webhook em tempo real | não | sim | não |
| Atraso dos dados | até ~30 min | segundos | só atualiza com o PC ligado |
| Dado passa por terceiro | sim, GitHub (em memória; o runner não grava) | não | não |
| Muda a hospedagem | não | sim | não |
| Confiabilidade | o cron do GitHub às vezes atrasa | responsabilidade do dono | depende do PC estar ligado |

**Recomendação:** começar pela **A** (custo zero, reaproveita o endpoint com token que já existe e
mantém o app onde está). Se o atraso ou o trânsito pelo GitHub incomodarem, migrar para a **B**, que
também resolve a expiração mensal do PythonAnywhere e permite o webhook em tempo real. A **C** só
se o dado não puder sair de casa de jeito nenhum.

## 5. Desenho recomendado (opção A)

Fluxo:

```text
API Efí ──(mTLS)──▶ coletor no GitHub Actions ──(POST com token)──▶ app no PythonAnywhere ──▶ Movimento
```

1. **Coletor** (`scripts/efi_coletor.py`, no GitHub Actions a cada 30 min): faz o OAuth com o
   certificado, lê `GET /v2/pix` e `GET /v2/gn/pix/enviados` na janela desde a última execução (com
   folga para reenvio) e `GET /v2/gn/saldo/`. Não grava nada; só POSTa o JSON normalizado no app.
2. **Endpoint do app** (`POST /tarefas/importar-efi/`, mesmo esquema do token atual): recebe no
   corpo `{"recebidos": [...], "enviados": [...]}`, chama o importador e devolve o resumo. A conta
   de destino vem de `EFI_CONTA`. **Nenhuma chamada à Efí sai do PythonAnywhere.**
3. **Importador** (`financas/importacao_efi.py`): converte em `Movimento`, idempotente e testável
   sem rede.
4. **Cliente** (`financas/efi_api.py`): OAuth + certificado + os GETs. Usado pelo coletor e pelo
   comando manual no PC.
5. **Comando** (`importar_efi --conta ... --desde ... --ate ... --dry-run`): para teste no PC e
   backfill.

## 6. Mapeamento de dados (proposta)

| Campo Efí | `Movimento` | Regra |
| --- | --- | --- |
| `endToEndId` | `id_externo` | chave antiduplicidade (32 caracteres, cabe nos 100 do campo) |
| Pix recebido | `tipo=receita` | só entra o que está liquidado |
| Pix enviado `REALIZADO` | `tipo=despesa` | `NAO_REALIZADO` fica fora e aparece no relatório |
| `valor` | `valor` | string → `Decimal`, sempre positivo |
| `horario` (recebido) / `horario.liquidacao` (enviado) | `data` | converter para `America/Sao_Paulo` e truncar (lição do fuso da Pluggy) |
| `infoPagador` / nome do favorecido | `descricao` | truncada em 120; sem pagador, "Pix recebido"/"Pix enviado" |
| — | `categoria` | Recebido usa a categoria ativa de receita cujo nome começa com "Pix recebid" quando ela existe; senão, `Não categorizado` com as regras por descrição. O enviado não usa essa categoria. A Efí não manda categoria |
| — | `criado_por` | usuário técnico `Efí` |
| — | `origem` | `efi` (novo valor; `pluggy` e `inter` ficam no histórico) |

- **Devoluções:** `endToEndId`/`rtrId` como `id_externo`, com o sinal invertido.
- **Tarifas e TED:** só entram se usarmos o extrato de conciliação ou o CNAB — fase 2, depois de
  conferir o conteúdo real em homologação.
- **Conferência de saldo:** o `GET /v2/gn/saldo/` serve para comparar com o saldo calculado pelo app
  (comando de conferência, sem tela nova).

## 7. Fases

### Fase 0 — Credenciais e conferências (👤) — **concluída em 2026-11-29**

- ✅ Conta MEI com menu API; tarifas conferidas (seção 3).
- ✅ Credenciais e certificado de homologação no `.env`; `.p12` em `~/.config/efi/`, convertido para
  PEM com permissão `600`; secrets `EFI_CLIENT_ID`, `EFI_CLIENT_SECRET` e `EFI_CERT_P12_BASE64` no
  GitHub.
- ✅ **Verificação:** `POST /oauth/token` respondeu `access_token`; `GET /v2/gn/saldo`,
  `GET /v2/pix` e `GET /v2/gn/pix/enviados` responderam; o `importar_efi --dry-run` leu a janela
  sem gravar nada. Nenhum segredo foi impresso.

### Fase 1 — Cliente e importador (💻) — **concluída em 2026-11-28**

- `financas/efi_api.py`: OAuth com Basic Auth e certificado (mTLS), saldo, Pix recebidos e
  enviados. O certificado é lido só em PEM (`requests` não lê `.p12`); um `.p12` é recusado com o
  comando de conversão na mensagem. O ambiente padrão é homologação (`EFI_AMBIENTE` muda para
  `producao`).
- `financas/importacao_efi.py`: mapeamento da seção 6, com devolução liquidada virando despesa
  (o `rtrId` como `id_externo`) e usuário técnico `Efí`.
- `financas/management/commands/importar_efi.py`: `--conta`, `--desde`, `--ate`, `--dry-run` e
  `--conferir-saldo`, consultando **dia a dia** (a doc não informa o parâmetro de página).
- `Movimento.Origem.EFI` e migration `0010_alter_movimento_origem` (escrita à mão, ainda não
  aplicada no banco).
- **Verificação:** 58 testes novos em `financas/test_importacao_efi.py` (duplicata, fuso, status,
  devolução, entrada inválida, cliente com sessão falsa e comando com dublê); suíte inteira em
  **404 testes, todos passando** em 2026-11-28.

### Fase 2 — Coletor e endpoint (💻) — **concluída em 2026-11-29**

- `scripts/efi_coletor.py`: roda no runner, lê dia a dia a janela de
  `EFI_JANELA_DIAS` (padrão 7) e POSTa `{"recebidos": [...], "enviados": [...]}`.
- `POST /tarefas/importar-efi/` em `financas/views.py`: token `X-Import-Token`
  (o mesmo `IMPORT_TOKEN`), conta de destino em `EFI_CONTA`, corpo JSON com as
  duas listas e resposta `{"ok", "criados", "pulados", "erros"}`.
- `.github/workflows/importar-efi.yml`: sob demanda, com o certificado montado a
  partir de `EFI_CERT_P12_BASE64` (e `EFI_CERT_SENHA`, se houver) e
  `EFI_AMBIENTE=homologacao` até o corte.
- **Verificação:** 21 testes novos (10 do endpoint e 11 do coletor) com dado
  inventado e sem rede, incluindo duas chamadas para a mesma janela sem criar
  movimento repetido; suíte inteira verde.
- **Disparo (29/11):** o botão "Atualizar agora" no app pede ao GitHub para rodar
  o workflow (token fino em `GITHUB_TOKEN`), e o app mostra "Atualização iniciada".
  O PythonAnywhere alcança `api.github.com` pela entrada `.github.com` da allowlist
  do plano grátis. O agendamento de 30 minutos saiu: em 7 horas o cron do GitHub
  não disparou nenhuma vez.

### Fase 3 — Homologação ponta a ponta (👤 + 💻) — **parcial em 2026-11-29**

- ✅ Credenciais de homologação no `.env` local; certificado fora do repositório.
- ✅ Leitura real: token, saldo, Pix recebidos, Pix enviados e `importar_efi --dry-run` funcionaram.
  A conta de homologação não tinha Pix na janela, então nada foi importado.
- ⏳ Dado de teste ponta a ponta: depende de um Pix na conta de homologação (exige operação de
  escrita, que o dono não quer fazer) ou do corte com o histórico real (Fase 4).

### Fase 4 — Corte (👤 + 💻) — **concluída em 2026-11-29**

- ✅ Conta `efi_bank` criada e padrão no PC e no servidor; a conta antiga foi desativada no PC.
- ✅ `EFI_DATA_CORTE`: a importação pula o que é anterior ao dia do corte. Sem isso, a rotina de 7
  dias reimportaria os dias anteriores, que já estão no saldo inicial, e o saldo dobraria. A data
  é lida do ambiente pelo comando e pelo endpoint.
- ✅ Certificado e `Client_Id`/`Client_Secret` de produção no `.env` e nos secrets do GitHub;
  workflow em `EFI_AMBIENTE=producao`; migrations 0007 a 0011 aplicadas no servidor no deploy.
- ✅ Saldo inicial do dia do corte: 0,00 (a conta tinha só o Pix do dia).
- ✅ Ensaio no PC em 29/11: dry-run apontou 1 Pix, a importação real criou 1 e a segunda execução
  pulou 1 (idempotência).
- ✅ Corte no servidor em 29/11: conta `efi_bank` criada com 0,00, `EFI_CONTA` e `EFI_DATA_CORTE` no
  `.env`, workflow disparado por `workflow_dispatch` e 1 Pix importado.
- ✅ **Verificação do dono em 29/11:** o saldo do app ficou em 121,33, igual à conta do Efí.

### Fase 5 — Remoção da Pluggy (💻) — **concluída em 2026-11-29**

- ✅ Apagados o cliente, o importador, o comando, os dois arquivos de teste, o workflow e o
  endpoint da Pluggy; as regras por descrição migraram para `importacao_efi.py`; a rotina mantém
  `Pluggy` e `Inter` fora do seletor de perfis como usernames históricos.
- ✅ **Decisão embutida:** `Origem.PLUGGY` **fica** no modelo, como `INTER`, porque os movimentos
  importados existem. Nada de apagar histórico (G3).
- ⏳ Ação do dono: remover `PLUGGY_*` e `IMPORT_CONTA` do `.env` do servidor (não são mais lidas).

### Fase 6 — Tempo real (opcional, só na opção B)

- Webhook com o proxy mTLS e validação por IP/HMAC.

## 8. O que preciso de você

### 8.1 Conferências na conta Efí (👤)

1. ✅ **Tipo da conta: MEI, e o menu API aparece** (respondido em 2026-11-28).
2. **Aplicação de homologação:** em API → Aplicações, criar uma aplicação com a API Pix e os
   escopos de leitura `pix.read`, `gn.pix.send.read` e `gn.balance.read` (e `gn.reports.read`/
   `gn.reports.write` só se formos usar o extrato de conciliação). Copiar `Client_Id` e
   `Client_Secret` **direto para o `.env`**, sem colar aqui.
3. **Certificado de homologação:** em API → Meus Certificados, gerar e baixar o `.p12`. Guardar fora
   do repositório (por exemplo `~/.config/efi/`); o `.gitignore` já bloqueia `*.p12`.
4. ✅ **Tarifas conferidas** em 2026-11-28 (seção 3, item 3).
5. ✅ **Uma chave Pix aleatória** (2026-11-28).

### 8.2 Decisões de produto (👤)

1. ✅ **O que passa pela Efí:** a conta MEI por onde passa o dinheiro do casal; o app lê o que
   passar por ela.
2. ✅ **Conta:** a do MEI, acessada pelo dono e pela esposa.
3. ✅ **Esposa:** usa a mesma conta MEI; o que passar por ela entra.
4. ✅ **Histórico da Pluggy:** fica; nada é apagado.
5. ✅ **Conta de destino:** criar uma `Conta` nova "efi_bank" com saldo inicial no dia do corte. As
   contas antigas não são apagadas: elas têm movimentos e o `PROTECT` impede; desativar é o
   caminho.
6. ✅ **Arquitetura: A**, coletor no GitHub Actions (custo zero, até ~30 min de atraso).
7. ✅ **Privacidade:** o dado pode transitar pelo runner do GitHub em memória.
8. ✅ **Tarifa:** o app só lê; a tarifa de 1,19% no recebimento de outra titularidade fica como
   custo da conta e não muda o desenho.

### 8.3 Infraestrutura (👤)

1. **GitHub:** adicionar os secrets `EFI_CLIENT_ID`, `EFI_CLIENT_SECRET` e
   `EFI_CERT_P12_BASE64` no repositório (o `IMPORT_TOKEN` já existe).
2. **Certificado local:** guardar o `.p12` em caminho fora do repositório, converter para PEM
   (`openssl pkcs12 -in arquivo.p12 -out arquivo.pem -nodes`) e apontar `EFI_CERTIFICADO` para o
   `.pem` no `.env`; `EFI_AMBIENTE=producao` só no corte. Sem senha no chat.
3. **Se escolher a B:** aprovar o custo (G3/G20) e me dizer o provedor; eu monto o passo a passo
   antes de criar qualquer recurso pago.

## 9. Suposições e como conferi (G2)

| Suposição | Como conferi | Estado |
| --- | --- | --- |
| Certificado é emitido pela Efí, não é e-CNPJ | Página de credenciais da API Pix | Conferido |
| PythonAnywhere não faz certificado de cliente | Fórum oficial, resposta do suporte | Conferido |
| Webhook exige mTLS de entrada | Doc de webhooks + repositório `mtls-webhook` | Conferido |
| Existe lista de Pix recebidos por período | Doc `GET /v2/pix` | Conferido; nomes da paginação não documentados |
| Existe lista de Pix enviados por período | Doc `GET /v2/gn/pix/enviados` | Conferido; se Pix feito no app aparece, **não conferido** |
| Extrato de conciliação é por dia, CSV, D+1 | Doc dos endpoints exclusivos | Conferido |
| CNAB 240 traz boleto, TED e tarifa | Doc da API Extratos | **Não conferido** (a doc não detalha o conteúdo) |
| Tarifa de 1,19% em Pix recebido de outra titularidade | Configurações → Tarifas e prazos | Conferido na conta do dono em 2026-11-28 (seção 3) |
| Conta do dono tem menu API e certificado | Painel da Efí | Conferido: MEI, menu API presente (2026-11-28) |
| `requests` lê `.p12` direto | Doc de credenciais (o exemplo Python usa PEM) | Conferido: exige conversão para PEM |
| Parâmetro de página na requisição de `/v2/pix` | Doc oficial | **Não documentado**; o cliente lê uma página e o comando consulta dia a dia |
| Envelope e paginação de `/v2/gn/pix/enviados` | Doc oficial | **Não conferido**; o cliente aceita `{"pix": [...]}` e a lista crua; a conta de produção não teve Pix enviado até 29/11 |
| O Pix recebido traz `infoPagador` | Payload real de 29/11 | **Não**: o item veio só com `endToEndId`, `valor`, `chave` e `horario`; a descrição cai em "Pix recebido" e o dono categoriza na tela de detalhe |
| Extrato de conciliação traz o nome do pagador | Doc oficial | Conferido: `dadosAdicionais` com `"nome"` para pixRecebido; colunas e formato do CSV não documentados |
| Agendamento do GitHub dispara a cada 30 minutos | GitHub Actions | **Não confiável**: nenhuma execução agendada em 7 horas em 29/11; o `schedule` saiu e a coleta passou a ser pelo botão "Atualizar agora" |
| Status de devolução além de `DEVOLVIDO` | Doc oficial | **Não conferido**; `EM_PROCESSAMENTO` e `NAO_REALIZADO` ficam fora e aparecem no relatório |

## 10. Fontes

- Credenciais e certificado da API Pix: <https://dev.efipay.com.br/docs/api-pix/credenciais/>
- Pix recebidos: <https://dev.efipay.com.br/docs/api-pix/gestao-de-pix/>
- Pix enviados: <https://dev.efipay.com.br/docs/api-pix/envio-pagamento-pix>
- Endpoints exclusivos (saldo, conciliação): <https://dev.efipay.com.br/docs/api-pix/endpoints-exclusivos-efi>
- Webhooks: <https://dev.efipay.com.br/docs/api-pix/webhooks/>
- API Extratos (CNAB 240): <https://dev.efipay.com.br/docs/api-extratos/extratos/> e
  <https://dev.efipay.com.br/docs/api-extratos/credenciais/>
- Proxy mTLS oficial: <https://github.com/efipay/mtls-webhook>
- Limite do PythonAnywhere: <https://www.pythonanywhere.com/forums/topic/28373/>

## 11. Decisões fechadas em 2026-11-28

- Conta **MEI** com menu API; o dono e a esposa acessam a mesma conta.
- A API é usada **só para ler** (saldo e Pix); nenhuma operação de envio.
- Uma chave Pix **aleatória**.
- Tarifas: recebido de mesma titularidade é grátis; de outra titularidade, 30 grátis por mês e
  1,19% depois disso. O envio via API é tarifado, mas não usamos.
- Arquitetura **A** (GitHub Actions), com o dado podendo transitar pelo runner em memória.
- Histórico da Pluggy fica; conta nova "efi_bank" com saldo inicial no corte; contas antigas não
  são apagadas.
- ✅ Fase 0 verificada em 2026-11-29: token e leitura de homologação funcionando, sem imprimir
  segredo.

## 12. Dados do pagador — pesquisa de 2026-11-30

O Pix recebido no payload real veio só com `endToEndId`, `valor`, `chave` e `horario`: sem
`infoPagador` e sem o nome do pagador. A consulta individual (`GET /v2/pix/:e2eId`) também não
traz nome nem documento; no máximo o código do banco do pagador.

**Por que o enviado traz o favorecido e o recebido não.** O enviado vem de
`GET /v2/gn/pix/enviados`, endpoint do próprio Efí, que guarda `favorecido` (nome, CPF, banco,
agência e conta) porque o Efí iniciou o pagamento. O recebido vem de `GET /v2/pix`, o dado do
Pix/BACEN, cujo conteúdo é `endToEndId`, `txid`, `valor`, `chave`, `horario`, `infoPagador`
(opcional) e o código do banco do pagador; nome e documento do pagador **não fazem parte** do
recebido. Não é o QR code: o QR carrega o recebedor, e quem pagou não vai na liquidação. Os
exemplos da doc do enviado mostram o favorecido tanto para pagamento por chave quanto por dados
bancários.

O **extrato de conciliação** é o único caminho documentado para o nome: ele aceita
`dadosAdicionais` com `"nome"` para Pix recebido e `"nome"`/`"documento"` para Pix enviado por
chave. Limites: é um CSV por dia (a data precisa ser anterior à corrente), o processamento leva em
média 30 segundos e a doc não detalha as colunas (há um PDF à parte). A API Extratos (CNAB 240)
pode trazer mais, mas o conteúdo não está documentado.

Se o dono quiser o nome do pagador nas transferências, o caminho é: pedir os escopos
`gn.reports.write`/`gn.reports.read` na aplicação, gerar o extrato no coletor (uma vez por dia) e
casar por `endToEndId` para completar a descrição. Fica como fase futura, depois do uso diário
estabilizado.
