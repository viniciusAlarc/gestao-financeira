"""Consulta e classificação dos lançamentos importados ainda sem categoria."""

import json
import os

from django.db.models import F
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .importacao_pluggy import CATEGORIA_PADRAO
from .models import Categoria, Movimento
from .muse_api import _validar_bearer


def _pendentes():
    return Movimento.objects.filter(
        cancelado=False,
        categoria__nome=CATEGORIA_PADRAO,
        categoria__tipo=F("tipo"),
    ).exclude(origem=Movimento.Origem.MANUAL)


def _categorias():
    return Categoria.objects.filter(ativa=True).exclude(nome=CATEGORIA_PADRAO)


@csrf_exempt
@never_cache
@require_http_methods(["GET", "POST"])
def categorizar_muse(request):
    token = os.getenv("MUSE_CATEGORY_TOKEN", "").strip()
    outros = ("MUSE_TOKEN", "MUSE_ROUTINE_TOKEN", "IMPORT_TOKEN")
    if token in {os.getenv(k, "").strip() for k in outros} or not _validar_bearer(
        request.headers.get("Authorization", ""), token
    ):
        return JsonResponse({"erro": "Não autorizado."}, status=401)

    if request.method == "POST":
        return _classificar(request)
    return JsonResponse({
        "categories": list(_categorias().values("id", "nome", "tipo", "entra_no_gasto")),
        "transactions": list(_pendentes().values("id", "descricao", "data", "valor", "tipo")),
    })


def _classificar(request):
    if request.content_type != "application/json":
        return JsonResponse({"erro": "Envie JSON."}, status=415)
    try:
        dados = json.loads(request.body)
    except (ValueError, RecursionError):
        dados = None
    if (
        not isinstance(dados, dict)
        or set(dados) != {"transaction_id", "category_id"}
        or any(type(pk) is not int or not 0 < pk < 2**63 for pk in dados.values())
    ):
        return JsonResponse({"erro": "Informe transaction_id e category_id."}, status=400)

    pendente = _pendentes().filter(pk=dados["transaction_id"])
    tipo = pendente.values_list("tipo", flat=True).first()
    if not tipo:
        return JsonResponse({"erro": "Lançamento indisponível."}, status=404)
    destino = _categorias().filter(pk=dados["category_id"], tipo=tipo)
    if not destino.exists():
        return JsonResponse({"erro": "Categoria indisponível para esse tipo."}, status=400)

    # Repete as condições na escrita para preservar uma classificação concorrente.
    alterados = pendente.filter(tipo=tipo, tipo__in=destino.values("tipo")).update(
        categoria_id=dados["category_id"]
    )
    if not alterados:
        return JsonResponse({"erro": "Lançamento ou categoria mudou."}, status=409)
    return JsonResponse(dados)
