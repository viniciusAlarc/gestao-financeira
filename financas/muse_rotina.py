"""Rotinas dos perfis reais, com o perfil configurado como padrão."""

import json
import os
from datetime import date

from django.core import signing
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .forms import TarefaForm
from .models import ConclusaoTarefa, Tarefa
from .muse_api import _validar_bearer
from .rotina import detalhe_do_dia, perfis_reais


def _perfis(request):
    token = os.getenv("MUSE_ROUTINE_TOKEN", "").strip()
    outros = ("MUSE_TOKEN", "IMPORT_TOKEN", "MUSE_CATEGORY_TOKEN")
    if token in {os.getenv(k, "").strip() for k in outros}:
        return None
    if not _validar_bearer(request.headers.get("Authorization", ""), token):
        return None
    perfil = os.getenv("MUSE_ROUTINE_USER_ID", "").strip()
    perfis = {str(p.pk): p for p in perfis_reais()}
    return perfis if perfil in perfis else None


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
    perfis = _perfis(request)
    if not perfis:
        return JsonResponse({"erro": "Não autorizado."}, status=401)
    hoje = timezone.localdate()
    padrao = os.environ["MUSE_ROUTINE_USER_ID"].strip()
    if request.method == "POST":
        return _alterar(request, perfis, padrao, hoje)

    dono = perfis.get(request.GET.get("profile_id", padrao))
    if not dono:
        return JsonResponse({"erro": "Perfil indisponível."}, status=404)
    contexto = {
        "profile_id": dono.pk,
        "profiles": [{"id": p.pk, "name": p.first_name or p.username} for p in perfis.values()],
    }
    if request.GET.get("scope") == "all":
        tarefas = Tarefa.objects.filter(dono=dono)
        return JsonResponse({**contexto, "tasks": [_cadastro(t) for t in tarefas]})

    dia = _data(request.GET.get("date", hoje.isoformat()))
    if dia is None:
        return JsonResponse({"erro": "Use AAAA-MM-DD."}, status=400)
    itens = detalhe_do_dia(dono, dia).itens
    return JsonResponse({
        **contexto,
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
def _alterar(request, perfis, padrao, hoje):
    if request.content_type != "application/json":
        return JsonResponse({"erro": "Envie JSON."}, status=415)
    try:
        dados = json.loads(request.body)
    except (ValueError, RecursionError):
        dados = None
    if not isinstance(dados, dict):
        return JsonResponse({"erro": "Objeto JSON inválido."}, status=400)
    perfil = dados.pop("profile_id", int(padrao))
    dono = perfis.get(str(perfil)) if type(perfil) is int else None
    if not dono:
        return JsonResponse({"erro": "Perfil indisponível."}, status=404)
    acao = dados.pop("action", "complete")
    if acao in ("create", "update", "prepare_delete", "delete"):
        return _gerenciar(dono, acao, dados)
    if acao not in ("complete", "uncomplete") or set(dados) != {"date", "task_ids"}:
        return JsonResponse({"erro": "Informe date e task_ids."}, status=400)
    dia = _data(dados["date"])
    if dia is None or dia > hoje:
        return JsonResponse({"erro": "Use hoje ou uma data passada."}, status=400)
    ids = dados["task_ids"]
    if not isinstance(ids, list) or not ids or any(
        type(pk) is not int or not 0 < pk < 2**63 for pk in ids
    ):
        return JsonResponse({"erro": "Lista de tarefas inválida."}, status=400)

    tarefas = Tarefa.objects.select_for_update().filter(dono=dono, pk__in=ids)
    itens = detalhe_do_dia(dono, dia, tarefas).itens
    if len(itens) != len(set(ids)):
        return JsonResponse({"erro": "Tarefa indisponível nesse dia."}, status=404)
    if acao == "uncomplete":
        ConclusaoTarefa.objects.filter(tarefa__dono=dono, tarefa_id__in=ids, data=dia).delete()
        return JsonResponse({"date": dia.isoformat(), "uncompleted_ids": list(dict.fromkeys(ids))})
    for item in itens:
        ConclusaoTarefa.objects.get_or_create(tarefa=item.tarefa, data=dia)
    return JsonResponse({"date": dia.isoformat(), "completed_ids": list(dict.fromkeys(ids))})


def _cadastro(tarefa):
    return {
        "id": tarefa.pk, "title": tarefa.titulo,
        "time": tarefa.horario.isoformat() if tarefa.horario else None,
        "weekdays": [int(d) for d in tarefa.dias_semana],
    }


def _gerenciar(dono, acao, dados):
    erro = JsonResponse({"erro": "Dados da tarefa inválidos."}, status=400)
    tarefa = Tarefa(dono=dono)
    if acao != "create":
        pk = dados.pop("task_id", None)
        if type(pk) is not int or not 0 < pk < 2**63:
            return erro
        tarefa = Tarefa.objects.select_for_update().filter(dono=dono, pk=pk).first()
        if tarefa is None:
            return JsonResponse({"erro": "Tarefa indisponível."}, status=404)
        if acao in ("prepare_delete", "delete"):
            return _excluir(tarefa, acao, dados)
    if not dados or set(dados) - {"title", "time", "weekdays"}:
        return erro
    if acao == "create" and not {"title", "weekdays"} <= dados.keys():
        return erro
    campos = _cadastro(tarefa) | dados
    dias = campos["weekdays"]
    if (
        not isinstance(campos["title"], str)
        or (campos["time"] is not None and not isinstance(campos["time"], str))
        or not isinstance(dias, list)
        or any(type(d) is not int or d not in range(7) for d in dias)
        or len(set(dias)) != len(dias)
    ):
        return erro
    form = TarefaForm({
        "titulo": campos["title"], "horario": campos["time"],
        "dias_semana": [str(d) for d in dias],
    }, instance=tarefa)
    if not form.is_valid():
        return JsonResponse({"erro": form.errors}, status=400)
    return JsonResponse(_cadastro(form.save()), status=201 if acao == "create" else 200)


def _excluir(tarefa, acao, dados):
    resumo = {
        "profile_id": tarefa.dono_id, "task": _cadastro(tarefa),
        "completions": tarefa.conclusoes.count(),
    }
    salt = "muse.rotina.excluir"
    if acao == "prepare_delete" and not dados:
        return JsonResponse({**resumo, "confirmation": signing.dumps(resumo, salt=salt)})
    if acao == "delete" and set(dados) == {"confirmation"} and isinstance(dados["confirmation"], str):
        try:
            confirmado = signing.loads(dados["confirmation"], salt=salt, max_age=600)
        except signing.BadSignature:
            confirmado = None
        if confirmado == resumo:
            pk = tarefa.pk
            tarefa.delete()
            return JsonResponse({"deleted_id": pk})
    return JsonResponse({"erro": "Solicite nova confirmação de exclusão."}, status=400)
