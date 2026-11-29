"""Cliente HTTP da API Pix do Efí (integração Efí, Fase 1).

Só transporte: autenticação OAuth com certificado de cliente (mTLS), saldo, Pix
recebidos e Pix enviados. A conversão para `Movimento` fica em
`importacao_efi.py`, para o mapeamento poder ser testado sem rede.

Caminhos e campos seguem a documentação oficial (`dev.efipay.com.br`), conferida
em 2026-11-28:

- `POST /oauth/token` com HTTP Basic Auth (`Client_Id`/`Client_Secret`, vindo do
  `.env`) e corpo `{"grant_type": "client_credentials"}` devolve `access_token`,
  `token_type` e `expires_in` (padrão 3600 segundos). O certificado de cliente é
  exigido em **todas** as requisições, inclusive na do token.
- `GET /v2/pix?inicio=&fim=` devolve `{"parametros": {...}, "pix": [...]}`;
  cada Pix traz `endToEndId`, `txid`, `valor` (texto), `horario` (ISO 8601),
  `infoPagador` e, quando houver, `devolucoes` (`rtrId`, `valor`,
  `horario.liquidacao`, `status`).
- `GET /v2/gn/pix/enviados?inicio=&fim=` devolve os Pix enviados com
  `endToEndId`, `valor`, `status`, `horario.solicitacao`,
  `horario.liquidacao` e `favorecido` (nome em `identificacao.nome` ou em
  `contaBanco.nome`).
- `GET /v2/gn/saldo/` devolve `{"saldo": "100.00"}`.

Limite conhecido (conferido em 2026-11-28): a documentação **não informa o
parâmetro de página** na requisição, só o objeto `paginacao` na resposta. Por
isso o cliente lê a primeira página e recusa a resposta quando ela diz que há
mais de uma; quem lê período longo consulta dia a dia (o comando `importar_efi`
já faz isso). O envelope da lista de enviados não está documentado: o cliente
aceita `{"pix": [...]}` ou a lista crua, e a Fase 3 confirma em homologação.

O módulo não importa Django e não grava nada. Segredo (G13): `EFI_CLIENT_ID`,
`EFI_CLIENT_SECRET` e o caminho do certificado (`EFI_CERTIFICADO`) vêm do
`.env` e nunca aparecem em mensagem de erro, log ou relatório.
"""

from __future__ import annotations

import os
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

URLS_POR_AMBIENTE = {
    "producao": "https://pix.api.efipay.com.br",
    "homologacao": "https://pix-h.api.efipay.com.br",
}
AMBIENTE_PADRAO = "homologacao"
FUSO_LOCAL = ZoneInfo("America/Sao_Paulo")
SEGUNDOS_DE_TIMEOUT = 30
# O token vale uma hora; renovamos um pouco antes para não usar um token vencido
# numa chamada que já estava em voo.
MARGEM_DO_TOKEN = timedelta(seconds=60)
VALIDADE_PADRAO_DO_TOKEN = 3600


class ErroEfi(Exception):
    """Falha ao falar com o Efí: status HTTP e mensagem da API, sem segredo."""

    def __init__(self, mensagem, status=None, detalhe=None):
        self.status = status
        self.detalhe = detalhe
        texto = mensagem
        if status is not None:
            texto = f"HTTP {status}: {texto}"
        if detalhe:
            texto = f"{texto} ({detalhe})"
        super().__init__(texto)


class ErroConfiguracaoEfi(ErroEfi):
    """Falta credencial, certificado ou ambiente válido na configuração."""


class EfiCliente:
    """Cliente mínimo da API Pix: `/oauth/token`, `/v2/pix`, enviados e saldo.

    `sessao` existe para os testes trocarem o `requests` por um dublê; em
    produção fica a sessão padrão. O certificado é lido em PEM (o `requests`
    não lê `.p12`), então `EFI_CERTIFICADO` aponta para o arquivo `.pem`.
    """

    def __init__(
        self,
        client_id=None,
        client_secret=None,
        certificado=None,
        ambiente=None,
        url_base=None,
        sessao=None,
    ):
        self.client_id = (
            client_id if client_id is not None else os.getenv("EFI_CLIENT_ID", "")
        )
        self.client_secret = (
            client_secret
            if client_secret is not None
            else os.getenv("EFI_CLIENT_SECRET", "")
        )
        self.ambiente = (
            ambiente if ambiente is not None else os.getenv("EFI_AMBIENTE", AMBIENTE_PADRAO)
        )
        self.ambiente = str(self.ambiente).strip().lower() or AMBIENTE_PADRAO
        if url_base is None:
            url_base = self._url_do_ambiente(self.ambiente)
        self.url_base = url_base.rstrip("/")
        self._certificado = (
            certificado
            if certificado is not None
            else os.getenv("EFI_CERTIFICADO", "")
        )
        self.sessao = sessao if sessao is not None else requests.Session()
        self._token = None
        self._token_valido_ate = None

    # --- autenticação -------------------------------------------------------

    @staticmethod
    def _url_do_ambiente(ambiente):
        url = URLS_POR_AMBIENTE.get(ambiente)
        if url is None:
            validos = ", ".join(sorted(URLS_POR_AMBIENTE))
            raise ErroConfiguracaoEfi(
                f"EFI_AMBIENTE inválido: {ambiente!r} (use {validos})"
            )
        return url

    def token(self):
        """Devolve o token, pedindo um novo quando não existe ou está perto de vencer."""
        agora = datetime.now(timezone.utc)
        if self._token and self._token_valido_ate and agora < self._token_valido_ate:
            return self._token

        if not self.client_id or not self.client_secret:
            raise ErroConfiguracaoEfi(
                "EFI_CLIENT_ID e EFI_CLIENT_SECRET precisam estar no .env "
                "(ver .env.example)"
            )

        resposta = self._pedir(
            "POST",
            "/oauth/token",
            json={"grant_type": "client_credentials"},
            autenticacao_basica=(self.client_id, self.client_secret),
            autenticado=False,
        )
        token = resposta.get("access_token") if isinstance(resposta, dict) else None
        if not isinstance(token, str) or not token:
            raise ErroEfi("resposta do /oauth/token sem access_token")

        validade = resposta.get("expires_in")
        if isinstance(validade, bool) or not isinstance(validade, int) or validade <= 0:
            validade = VALIDADE_PADRAO_DO_TOKEN
        margem = int(MARGEM_DO_TOKEN.total_seconds())
        self._token = token
        self._token_valido_ate = agora + timedelta(seconds=max(validade - margem, 30))
        return token

    # --- leitura -----------------------------------------------------------

    def saldo(self):
        """Saldo da conta no Efí, em `Decimal` (pode ser negativo)."""
        resposta = self._pedir("GET", "/v2/gn/saldo")
        bruto = resposta.get("saldo") if isinstance(resposta, dict) else None
        valor = _ler_decimal(bruto)
        if valor is None:
            raise ErroEfi("resposta do /v2/gn/saldo sem um saldo válido")
        return valor

    def pix_recebidos(self, inicio, fim):
        """Pix recebidos entre `inicio` e `fim` (inclusivos), com as devoluções.

        `inicio` e `fim` podem ser `date` (o dia inteiro no fuso de São Paulo)
        ou `datetime`. A API exige os dois parâmetros.
        """
        resposta = self._pedir(
            "GET",
            "/v2/pix",
            params={
                "inicio": _limite_iso(inicio, fim=False),
                "fim": _limite_iso(fim, fim=True),
            },
        )
        return _lista_de_pix(resposta, "/v2/pix")

    def pix_enviados(self, inicio, fim):
        """Pix enviados entre `inicio` e `fim` (inclusivos).

        O envelope desta resposta não está documentado (conferido em
        2026-11-28); aceitamos `{"pix": [...]}` e a lista crua.
        """
        resposta = self._pedir(
            "GET",
            "/v2/gn/pix/enviados",
            params={
                "inicio": _limite_iso(inicio, fim=False),
                "fim": _limite_iso(fim, fim=True),
            },
        )
        return _lista_de_pix(resposta, "/v2/gn/pix/enviados")

    # --- HTTP --------------------------------------------------------------

    def _pedir(
        self,
        metodo,
        caminho,
        params=None,
        json=None,
        autenticado=True,
        autenticacao_basica=None,
    ):
        url = f"{self.url_base}{caminho}"
        cabecalhos = {"Content-Type": "application/json"}
        if autenticado:
            cabecalhos["Authorization"] = f"Bearer {self.token()}"

        dados = {
            "headers": cabecalhos,
            "timeout": SEGUNDOS_DE_TIMEOUT,
            "cert": self.caminho_do_certificado(),
        }
        if autenticacao_basica is not None:
            dados["auth"] = autenticacao_basica
        if params is not None:
            dados["params"] = params
        if json is not None:
            dados["json"] = json

        try:
            resposta = self.sessao.request(metodo, url, **dados)
        except requests.RequestException as erro:
            raise ErroEfi(f"falha de rede em {caminho}: {erro}") from erro

        if resposta.status_code >= 400:
            raise ErroEfi(
                f"erro em {caminho}",
                status=resposta.status_code,
                detalhe=_detalhe_do_erro(resposta),
            )
        try:
            return resposta.json()
        except ValueError as erro:
            raise ErroEfi(f"resposta de {caminho} não é JSON válido") from erro

    def caminho_do_certificado(self):
        """Caminho do certificado em PEM, validado antes de cada requisição.

        O `requests` só lê certificado em PEM; um `.p12` cru daria um erro
        obscuro na biblioteca, então recusamos aqui com o comando de conversão.
        """
        caminho = str(self._certificado or "").strip()
        if not caminho:
            raise ErroConfiguracaoEfi(
                "EFI_CERTIFICADO precisa estar no .env, apontando para o "
                "certificado em PEM (fora do repositório)"
            )
        arquivo = Path(caminho).expanduser()
        if arquivo.suffix.lower() in {".p12", ".pfx"}:
            raise ErroConfiguracaoEfi(
                "o certificado precisa estar em PEM; converta o .p12 com "
                "`openssl pkcs12 -in arquivo.p12 -out arquivo.pem -nodes`"
            )
        if not arquivo.is_file():
            raise ErroConfiguracaoEfi(f"certificado não encontrado: {arquivo}")
        return str(arquivo)


def _lista_de_pix(resposta, caminho):
    """Extrai a lista de Pix, recusando resposta com mais de uma página.

    Como a requisição não tem parâmetro de página documentado, ler só a
    primeira e fingir que está completa perderia lançamento em silêncio.
    """
    if isinstance(resposta, list):
        return list(resposta)
    if isinstance(resposta, dict):
        itens = resposta.get("pix")
        if isinstance(itens, list):
            _recusar_se_ha_mais_paginas(resposta, caminho)
            return list(itens)
    raise ErroEfi(f"resposta de {caminho} sem a lista 'pix'")


def _recusar_se_ha_mais_paginas(resposta, caminho):
    parametros = resposta.get("parametros")
    if not isinstance(parametros, dict):
        return
    paginacao = parametros.get("paginacao")
    if not isinstance(paginacao, dict):
        return
    paginas = paginacao.get("quantidadeDePaginas")
    if isinstance(paginas, int) and paginas > 1:
        raise ErroEfi(
            f"{caminho}: a resposta tem {paginas} páginas e a API não documenta "
            "o parâmetro de página; reduza a janela (o comando importar_efi "
            "consulta dia a dia)"
        )


def _limite_iso(valor, fim=False):
    """Converte `date`/`datetime` no ISO 8601 em UTC que a API espera.

    `date` vira o começo ou o fim do dia no fuso de São Paulo, sempre em UTC:
    usar meia-noite UTC perderia as últimas horas do dia local.
    """
    if isinstance(valor, datetime):
        momento = valor
        if momento.tzinfo is None:
            momento = momento.replace(tzinfo=FUSO_LOCAL)
    else:
        momento = datetime.combine(
            valor, time.max if fim else time.min, tzinfo=FUSO_LOCAL
        )
    return (
        momento.astimezone(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def _ler_decimal(bruto):
    """Texto ou número JSON vira `Decimal` com 2 casas; inválido vira `None`."""
    if bruto is None or isinstance(bruto, bool):
        return None
    if isinstance(bruto, (int, float)):
        bruto = str(bruto)
    texto = str(bruto).strip()
    if not texto:
        return None
    try:
        valor = Decimal(texto)
    except InvalidOperation:
        return None
    if not valor.is_finite():
        return None
    return valor


def _detalhe_do_erro(resposta):
    """Mensagem da API quando ela vier em JSON; nunca inclui o corpo inteiro."""
    try:
        corpo = resposta.json()
    except ValueError:
        return ""
    if isinstance(corpo, dict):
        for campo in ("mensagem", "message", "detail", "title"):
            if corpo.get(campo):
                return str(corpo[campo])[:300]
    return ""
