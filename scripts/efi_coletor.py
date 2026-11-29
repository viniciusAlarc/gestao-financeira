"""Coletor do Efí para o GitHub Actions (integração Efí, Fase 2).

O app no PythonAnywhere não consegue falar com a API Pix do Efí: toda chamada
exige certificado de cliente (mTLS), e o PythonAnywhere não suporta. Este script
roda no runner do GitHub Actions, autentica com o certificado, lê os Pix
recebidos e enviados dos últimos dias (dia a dia, porque a doc não informa o
parâmetro de página) e POSTa o JSON normalizado em `/tarefas/importar-efi/` do
app, que faz a importação.

Uso, na raiz do repositório:
    python -m scripts.efi_coletor

Variáveis de ambiente:
- `EFI_CLIENT_ID`, `EFI_CLIENT_SECRET`, `EFI_CERTIFICADO`, `EFI_AMBIENTE`:
  lidas pelo cliente de `financas.efi_api`; o certificado é o PEM que o workflow
  escreve a partir do segredo.
- `APP_URL`: base do app (padrão `https://viniciusapps.pythonanywhere.com`).
- `IMPORT_TOKEN`: token do header `X-Import-Token`.
- `EFI_JANELA_DIAS`: quantos dias reler (padrão 7).

Nada de segredo é impresso. Sai com código 1 quando o app recusa a chamada ou
quando algum Pix é recusado.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests

from financas.efi_api import EfiCliente, ErroEfi

FUSO_LOCAL = ZoneInfo("America/Sao_Paulo")
APP_PADRAO = "https://viniciusapps.pythonanywhere.com"
JANELA_PADRAO_DIAS = 7
SEGUNDOS_DE_TIMEOUT = 300


def hoje_local():
    """Data de hoje no fuso de São Paulo (o runner roda em UTC)."""
    return datetime.now(FUSO_LOCAL).date()


def janela(hoje, dias=JANELA_PADRAO_DIAS):
    """Os `dias` últimos dias, terminando em `hoje` e incluindo ele."""
    return [hoje - timedelta(days=atras) for atras in range(dias - 1, -1, -1)]


def coletar(cliente, dias, hoje=None):
    """Lê os Pix recebidos e enviados do período, consultando dia a dia."""
    hoje = hoje or hoje_local()
    recebidos = []
    enviados = []
    for dia in janela(hoje, dias):
        recebidos.extend(cliente.pix_recebidos(dia, dia))
        enviados.extend(cliente.pix_enviados(dia, dia))
    return recebidos, enviados


def enviar(app_url, token, recebidos, enviados, sessao=None):
    """POSTa o JSON normalizado no app e devolve o corpo da resposta.

    Levanta `ErroEfi` quando o app recusa (status 400 ou mais), para o workflow
    falhar em vez de perder a coleta em silêncio.
    """
    sessao = sessao if sessao is not None else requests.Session()
    try:
        resposta = sessao.post(
            f"{app_url.rstrip('/')}/tarefas/importar-efi/",
            json={"recebidos": recebidos, "enviados": enviados},
            headers={"X-Import-Token": token},
            timeout=SEGUNDOS_DE_TIMEOUT,
        )
    except requests.RequestException as erro:
        raise ErroEfi(f"falha de rede ao enviar para o app: {erro}") from erro
    if resposta.status_code >= 400:
        raise ErroEfi(
            "erro ao enviar para o app",
            status=resposta.status_code,
            detalhe=_detalhe(resposta),
        )
    try:
        return resposta.json()
    except ValueError as erro:
        raise ErroEfi("resposta do app não é JSON válido") from erro


def _detalhe(resposta):
    try:
        corpo = resposta.json()
    except ValueError:
        return ""
    if isinstance(corpo, dict) and corpo.get("erro"):
        return str(corpo["erro"])[:300]
    return ""


def main():
    token = os.getenv("IMPORT_TOKEN", "").strip()
    app_url = os.getenv("APP_URL", "").strip() or APP_PADRAO
    if not token:
        print("IMPORT_TOKEN não configurado", file=sys.stderr)
        return 1
    try:
        dias = int(os.getenv("EFI_JANELA_DIAS", "") or JANELA_PADRAO_DIAS)
    except ValueError:
        print("EFI_JANELA_DIAS inválido", file=sys.stderr)
        return 1
    if dias < 1:
        print("EFI_JANELA_DIAS precisa ser pelo menos 1", file=sys.stderr)
        return 1

    cliente = EfiCliente()
    try:
        recebidos, enviados = coletar(cliente, dias)
        print(f"Pix recebidos lidos: {len(recebidos)}")
        print(f"Pix enviados lidos: {len(enviados)}")
        resumo = enviar(app_url, token, recebidos, enviados)
    except ErroEfi as erro:
        print(f"Efí: {erro}", file=sys.stderr)
        return 1

    print(f"Criados: {resumo.get('criados')}")
    print(f"Pulados: {resumo.get('pulados')}")
    # O repositório é público, então o log do runner não leva id nem valor de
    # transação: só a contagem. O detalhe se reproduz no PC com --dry-run.
    erros = resumo.get("erros") or []
    print(f"Erros: {len(erros)}")
    if not resumo.get("ok"):
        print(
            "Importação terminou com erro; rode importar_efi --dry-run no PC "
            "para ver o motivo de cada Pix recusado",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
