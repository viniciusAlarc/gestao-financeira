# 07: App para outras pessoas (instalação própria + atualização automática)

> **Status:** plano escrito e revisto com o Vinícius em 29/12/2026. Fase 0 codada, falta publicar.
> Todas as decisões estão fechadas (seção 3). O que abriu está no `PENDENCIAS.md`.

## 1. O que vamos fazer e por quê

Hoje o app serve a uma casa só. O objetivo é oferecê-lo a conhecidos (o primeiro é o cunhado) assim:

- **cada pessoa tem a própria instalação:** conta no PythonAnywhere, banco e senhas dela;
- **o código é um só:** o Vinícius corrige uma vez e todos recebem;
- **o Vinícius não entra na conta de ninguém** para atualizar.

```
Vinícius altera e testa no próprio app
        │
        ▼
publica uma versão no GitHub
        │
        ▼
rotina automática ──► 1º app do Vinícius
                  └─► no dia seguinte, se deu certo, app do cunhado e dos próximos
```

**Não vamos** juntar várias famílias no mesmo banco. Hoje nenhum modelo financeiro tem "dono da casa":
todo login vê tudo. Separar isso mexeria em todas as consultas, e os dados de todos ficariam na conta do
Vinícius, que é justamente o que se quer evitar.

## 2. O que o levantamento encontrou

### 2.1 Urgente, já acontece hoje

| # | Problema | Onde |
|---|---|---|
| A1 | **O log público da rotina mostra dado bancário.** O workflow imprime a resposta do servidor, que traz o nome e o número da conta, o id da conta na Pluggy, os ids de transações puladas e a contagem por categoria. O repositório é público. Conferido na última execução com sucesso, sem exibir os valores. Não encontrei no resumo valor nem descrição de transação. | `.github/workflows/importar-pluggy.yml`, `_imprimir_resumo` em `importar_pluggy.py`, `importar_pluggy_tarefa` em `views.py` |

### 2.2 Preso à casa do Vinícius

| # | Ponto | Onde | O que fazer |
|---|---|---|---|
| B1 | Endereço do site fixo | `importar-pluggy.yml:19` | Sai do código (D3) |
| B2 | "Controle financeiro pessoal **do casal**" | `manifest.webmanifest` | Texto neutro |
| B3 | Exemplo "Ex.: Vinícius" no campo de nome | `forms.py:661` | Exemplo neutro |
| B4 | Nomes reais em comentários e ajuda de comando | `importar_pluggy.py`, `pluggy_api.py`, `rotina.py`, `.env.example` | Exemplos neutros (`pessoa1`, `pessoa2`) |
| B5 | Migration que dá nome ao login `viniciusapps` | `0014_nome_exibicao_vinicius.py` | **Não mexer.** Já foi aplicada e não faz nada em outra instalação; renomear quebraria o banco atual |
| B6 | Documentos pessoais no repositório público: nomes, histórico e rotina de uso | `PROGRESS.md`, `PENDENCIAS.md`, `AGENTS.md`, `docs-dev/` | Depende de D1 |
| B7 | Mapa de categorias com escolhas da casa. Ex.: serviços viram "Moradia" e Pix fica fora do gasto | `importacao_pluggy.py:55-86` | Depende de D4 |

### 2.3 Falta para alguém começar do zero

| # | Ponto | Situação hoje |
|---|---|---|
| C1 | Categorias iniciais | Não existem. O importador só usa uma categoria do mapa se ela já existir; sem isso, tudo cai em "Não categorizado" |
| C2 | Criar a segunda pessoa e trocar senha | Não há tela; só `/admin/` ou console |
| C3 | Instalação | Manual, com caminhos do Vinícius (doc 03) |
| C4 | Modo de depuração | `DJANGO_DEBUG` vem **ligado** se o `.env` faltar. Num site público, isso expõe detalhes internos em caso de erro |
| C5 | Cópia do banco | Só pela aba Files do PythonAnywhere |
| C6 | Importação automática | Depende do GitHub do Vinícius |

### 2.4 Já serve como está

- Chaves, endereço permitido e conexões da Pluggy já vêm do `.env`.
- O seletor de perfis da Rotina só aparece quando há outra pessoa, então uso individual funciona. Falta teste.
- A integração com o Muse recusa acesso quando não há token configurado. Fica desligada nas outras casas.
- `Origem.INTER` e `Origem.EFI` são só histórico e não atrapalham.

## 3. Decisões

| # | Pergunta | Situação em 29/12/2026 |
|---|---|---|
| **D1** | De onde os apps baixam o código? | **Decidido:** repositório público novo, só com o código do app. O atual vira privado e continua sendo onde se trabalha |
| **D2** | Botão ou atualização automática? | **Decidido:** automática, por rotina. Sem botão |
| **D3** | Quando o extrato do banco é importado nas outras casas? | **Decidido:** na mesma rotina do Vinícius, 4x ao dia. Substitui a ideia inicial de importar ao abrir o app, porque a rotina de atualização já vai chamar cada site |
| **D4** | As outras casas começam com o mesmo mapa de categorias? | **Decidido:** sim |
| **D5** | Quem pode apertar "Atualizar app"? | **Não se aplica mais:** não há botão |
| **D6** | O que autoriza a migração do banco? | **Consequência da D2:** a rotina também aplica as migrations, com cópia do banco antes. O "pode" do Vinícius é o ato de publicar a versão; enviar código para o repositório de trabalho não atualiza ninguém |

## 4. Fases

A ordem importa: primeiro fechar o vazamento, depois deixar genérico, depois a rotina, e só então instalar para alguém.

### Fase 0: Fechar o log público

1. O endpoint responde só o necessário: se deu certo e quantas conexões atualizaram ou falharam. Sem conta, número ou ids.
2. As mensagens de erro também saem limpas; hoje podem listar nomes e números de contas.
3. O workflow deixa de imprimir o corpo da resposta e mostra só o status.
4. O detalhe de uma falha vai para o Error log do servidor; o resumo completo continua no comando rodado à mão.
5. 👤 Apagar as execuções antigas no GitHub. É irreversível, então o comando será mostrado antes.

**Pronto quando:** um teste garante que nome, número e id de conta não aparecem na resposta, com sucesso e com erro,
e uma execução nova não mostra esses dados.

### Fase 1: Deixar o código neutro

1. Trocar textos e exemplos de B2, B3 e B4.
2. `DJANGO_DEBUG` desligado por padrão (C4). 👤 Antes, pôr `DJANGO_DEBUG=1` no `.env` do PC.
3. Teste que falha se um nome pessoal ou `viniciusapps` voltar ao código do app (exceção: a migration 0014).
4. Teste de uso com uma pessoa só: Início, Mês, Lançamentos e Rotina.

### Fase 2: Começar do zero

1. Comando `preparar_instalacao`: cria as categorias padrão (as do mapa da Pluggy) e a primeira conta. Rodar de novo
   não duplica, e **não mexe em instalação que já tem dados**.
2. Tela **Pessoas**, em Ajustes, só para o administrador: criar pessoa, desativar e definir senha nova.
3. **Trocar minha senha**, em Ajustes, para qualquer pessoa.
4. Importação do extrato nas outras casas, conforme a D3.

### Fase 3: Atualização automática do app

**Quem dispara:** o plano grátis atual não tem tarefa agendada. A rotina roda no GitHub Actions do repositório privado
do Vinícius e chama cada site, como já faz com a Pluggy. Cada site tem um token próprio, que só manda atualizar: não
abre tela nem devolve dado.

**Quando:** uma vez por dia, de madrugada. Sem versão nova, nada acontece.

**Ordem:** primeiro o app do Vinícius. Os outros recebem a versão no dia seguinte, e só se o dele atualizou e está
respondendo. É o que evita uma versão com defeito derrubar todos juntos.

**Na tela:** só a versão instalada, em Ajustes, para ajudar no suporte, e **Baixar cópia dos meus dados** para o
administrador (C5).

**O que acontece em cada site:**

```
1. Confere    → há versão nova? algum arquivo foi alterado à mão? outra atualização em curso?
2. Copia      → cópia do banco em backups/ (guarda as 5 últimas)
3. Baixa      → código da versão publicada
4. Instala    → dependências, só se mudaram
5. Ajusta     → migrations e arquivos de estilo
6. Testa      → abre a tela de login pelo código novo, antes de colocar no ar
7. Reinicia   → toca o arquivo WSGI, e o PythonAnywhere recarrega o site
```

**Se falhar no meio:**

| Falhou em | O que acontece | Estado final |
|---|---|---|
| 1 ou 2 | Para | Nada mudou |
| 3 ou 4 | Volta o código e as dependências anteriores | Versão antiga funcionando |
| 5 ou 6 | Volta o código e restaura a cópia do banco | Versão antiga funcionando |
| 7, ou o site não voltou | Script `atualizar.sh` no console, com o dono da conta logado | Recuperação manual |

Em qualquer falha a rotina fica vermelha no GitHub e os sites seguintes não são atualizados.

**Estados** (G10): `parado → copiando → baixando → instalando → ajustando → testando → reiniciando → concluído`, com os
finais `desfeito` e `falhou`. Ficam em arquivo, não no banco, porque o banco pode ser restaurado no processo.

**Regras de segurança:**

- token por site, diferente do da importação; sem token configurado, a rota recusa;
- repositório e branch fixos na configuração, nunca vindos do pedido;
- a resposta e o log trazem só a versão e o resultado;
- cada passo roda em processo separado, porque o site aberto ainda tem o código antigo na memória;
- `backups/` e o arquivo de estado ficam fora do git e nunca são servidos como estático;
- a rotina e o `atualizar.sh` usam **o mesmo comando** (`atualizar_app`), para não haver duas lógicas.

**Testes:** repositório e banco temporários, com dado inventado. Cobrir sucesso, sem versão nova, arquivo alterado,
falha em cada passo, dois pedidos juntos e token errado.

### Fase 4: Publicação e instalação

1. Criar o repositório público (D1) e o script `publicar-versao.sh`: roda os testes, confere se não há arquivo pessoal,
   atualiza a versão e as novidades, e envia. 👤 O envio é sempre do Vinícius.
2. Script `instalar.sh`, para o console do PythonAnywhere: ambiente, `.env`, banco, administrador e arquivos de estilo.
   As chaves da Pluggy são digitadas sem aparecer na tela.
3. Guia do cunhado, sem termo técnico: criar conta, instalar, pôr no celular, renovar todo mês e guardar cópia.
   Avisa que o app se atualiza sozinho. A aba Web continua manual.
4. 👤 Migrar o app do Vinícius para o repositório novo, com cópia do banco antes.

### Fase 5: Ensaio e cunhado

1. A rotina atualiza o app do Vinícius em uma versão pequena e em uma com migration.
2. Instalação do cunhado em chamada, com **ele** logado e digitando as senhas.
3. Começar **lançando à mão**; ligar a Pluggy depois.
4. Publicar uma versão e o app dele se atualizar sem ninguém entrar na conta. Esse é o teste final.

## 5. Riscos e limites

| Risco | Como lidar |
|---|---|
| Quem publica o código poderia, em teoria, ler os dados de todos | Dizer isso com clareza a cada pessoa. A separação evita acesso no dia a dia, não substitui confiança |
| Invasão do GitHub do Vinícius atingiria todas as instalações | Verificação em duas etapas no GitHub |
| Site grátis expira todo mês | Clique de renovação de cada um; não encontrei como automatizar na API |
| Pluggy: uso pessoal grátis, até 5 conexões por usuário e sem garantia. O site indica plano pago (a partir de R$ 2.500/mês) para quem constrói para outros | Cada pessoa usa conta e CPF próprios, só com os próprios dados. **Ler os termos antes de ligar** a do cunhado. O app funciona sem ela |
| Disco de 512 MB | Limite de 5 cópias do banco |
| A atualização muda o banco sem ninguém olhando | Cópia antes, teste antes de pôr no ar, volta automática e app do Vinícius sempre primeiro |
| Suporte aumenta a cada pessoa | Só o cunhado primeiro; decidir sobre outros depois da Fase 5 |

## 6. Fora deste plano

- várias famílias no mesmo banco;
- cobrança, cadastro aberto ou loja de aplicativos;
- Muse/WhatsApp para outras casas;
- mapa de categorias configurável por casa;
- recuperar senha por e-mail (o administrador define outra; a dele se troca pelo console).

## 7. Suposições e como conferi

| Suposição | Como conferi |
|---|---|
| Tocar o WSGI recarrega o site | Documentação do PythonAnywhere (`ReloadWebApp`). Não testado na conta |
| A atualização cabe no tempo do site (5 minutos por requisição) | Limite lido na documentação. **Duração não medida**; medir na Fase 5 |
| O servidor grátis alcança GitHub e pacotes Python | A lista de sites liberados traz `.github.com` e `files.pythonhosted.org`; o doc 03 já usa `git pull` lá |
| O app consegue rodar `git`, `pip` e `manage.py` de dentro do site | **Não conferida.** Primeiro teste da Fase 3. Se falhar, a atualização automática precisa de outro desenho |
| O Python certo é o do virtualenv, não o `sys.executable` do site | **Não conferida**; testar junto |
| Pluggy grátis para uso pessoal | Página de preços lida em 29/12/2026. **Termos não lidos** |
| Histórico do git sem segredo | Conferi só **nomes** de arquivos: apenas `.env.example`. **Conteúdo antigo não conferido** |

Fontes: [recarregar o site](https://help.pythonanywhere.com/pages/ReloadWebApp/) ·
[limite de 5 minutos](https://help.pythonanywhere.com/pages/AsyncInWebApps/) ·
[plano grátis](https://help.pythonanywhere.com/pages/FreeAccountsFeatures/) ·
[sites liberados](https://www.pythonanywhere.com/whitelist/) ·
[preços da Pluggy](https://www.pluggy.ai/pricing)
