"""Rotina do perfil configurado para o Muse. A sessão web não concede acesso."""

import json
import os
from datetime import date

from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .models import ConclusaoTarefa, Tarefa
from .muse_api import _validar_bearer
from .rotina import detalhe_do_dia, perfis_reais


def _perfil(request):
    token = os.getenv("MUSE_ROUTINE_TOKEN", "").strip()
    if token in {os.getenv(k, "").strip() for k in ("MUSE_TOKEN", "IMPORT_TOKEN")}:
        return None
    if not _validar_bearer(request.headers.get("Authorization", ""), token):
        return None
    perfil = os.getenv("MUSE_ROUTINE_USER_ID", "").strip()
    return next((p for p in perfis_reais() if str(p.pk) == perfil), None)


def _data(valor):
    if isinstance(valor, str):
        try:
            dia = date.fromisoformat(valor)
        except ValueError:
            return None
        if dia.isoformat() == valor:
            return dia
    return None


@csrf_exempt
@never_cache
@require_http_methods(["GET", "POST"])
def rotina_muse(request):
    dono = _perfil(request)
    if dono is None:
        return JsonResponse({"erro": "Não autorizado."}, status=401)
    hoje = timezone.localdate()
    if request.method == "POST":
        return _concluir(request, dono, hoje)

    dia = _data(request.GET.get("date", hoje.isoformat()))
    if dia is None:
        return JsonResponse({"erro": "Use AAAA-MM-DD."}, status=400)
    itens = detalhe_do_dia(dono, dia).itens
    return JsonResponse({
        "date": dia.isoformat(),
        "tasks": [
            {
                "id": item.tarefa.pk,
                "title": item.tarefa.titulo,
                "time": item.tarefa.horario,
                "completed": item.concluida,
            }
            for item in itens
        ],
    })


@transaction.atomic
def _concluir(request, dono, hoje):
    if request.content_type != "application/json":
        return JsonResponse({"erro": "Envie JSON."}, status=415)
    try:
        dados = json.loads(request.body)
    except (ValueError, RecursionError):
        dados = None
    if not isinstance(dados, dict) or set(dados) != {"date", "task_ids"}:
        return JsonResponse({"erro": "Informe date e task_ids."}, status=400)
    dia = _data(dados["date"])
    if dia != hoje:
        return JsonResponse({"erro": "Use a data de hoje."}, status=400)
    ids = dados["task_ids"]
    if not isinstance(ids, list) or not ids or any(
        type(pk) is not int or not 0 < pk < 2**63 for pk in ids
    ):
        return JsonResponse({"erro": "Lista de tarefas inválida."}, status=400)

    tarefas = Tarefa.objects.select_for_update().filter(dono=dono, pk__in=ids)
    itens = detalhe_do_dia(dono, dia, tarefas).itens
    if len(itens) != len(set(ids)):
        return JsonResponse({"erro": "Tarefa indisponível nesse dia."}, status=404)
    for item in itens:
        ConclusaoTarefa.objects.get_or_create(tarefa=item.tarefa, data=dia)
    return JsonResponse({"date": dia.isoformat(), "completed_ids": list(dict.fromkeys(ids))})
