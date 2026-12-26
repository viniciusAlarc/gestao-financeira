"""API do Muse para consultas e prévias de operações da casa."""

import json
import os

from django.core import signing
from django.core.serializers.json import DjangoJSONEncoder
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .gastos_fixos import garantir_previstos_do_mes
from .models import (
    Categoria, Conta, Destinacao, EntradaFixa, GastoFixo, Movimento, PlanoDestinacao,
)
from .muse_api import _mes_seguinte, _previstos_do_mes, _validar_bearer, interpretar_mes
from .muse_operacoes import PedidoInvalido, modelo_meta, preparar
from .rotina import perfis_reais

SALT = "financas.muse.gestao"


def _consultar(request):
    hoje = timezone.localdate().replace(day=1)
    mes = interpretar_mes(request.GET.get("month")) or hoje
    if mes.year == 9999 and mes.month == 12:
        raise PedidoInvalido("Mês inválido.")
    recurso = request.GET.get("resource", "cadastros")
    if recurso == "lancamentos":
        itens = Movimento.objects.filter(
            cancelado=False, data__gte=mes, data__lt=_mes_seguinte(mes)
        ).values("id", "data", "descricao", "valor", "tipo", "categoria_id", "conta_id")
        return {"mes": mes, "lancamentos": list(itens)}
    if recurso == "mes":
        if mes >= hoje:
            garantir_previstos_do_mes(mes)
        itens = _previstos_do_mes(mes).values(
            "id", "descricao", "tipo", "natureza", "vencimento", "valor", "valor_pago",
            "status", "categoria_id", "conta_id", "fixo_id", "entrada_fixa_id",
        )
        planos = PlanoDestinacao.objects.filter(competencia=mes).values(
            "destinacao_id", "valor", "ativo"
        )
        return {"mes": mes, "previstos": list(itens), "planos": list(planos)}
    if recurso == "metas":
        return {"metas": list(modelo_meta().objects.filter(
            ano=mes.year, dono__in=perfis_reais()
        ).values("id", "dono_id", "ano", "titulo", "descricao", "concluida"))}
    if recurso != "cadastros":
        raise PedidoInvalido("Recurso inválido.")
    campos = ("id", "descricao", "valor", "categoria_id", "conta_id", "ativo")
    return {
        "contas": [
            {"id": c.pk, "nome": c.nome, "tipo": c.tipo, "ativa": c.ativa,
             "padrao": c.padrao, "saldo_inicial": c.saldo_inicial, "saldo": c.saldo}
            for c in Conta.objects.all()
        ],
        "categorias": list(Categoria.objects.values("id", "nome", "tipo", "ativa", "entra_no_gasto")),
        "gastos": list(GastoFixo.objects.values(*campos, "natureza", "dia_vencimento")),
        "entradas": list(EntradaFixa.objects.values(*campos, "dia_recebimento")),
        "destinacoes": list(Destinacao.objects.values("id", "categoria_id", "valor", "ativa")),
        "perfis": [{"id": p.pk, "nome": p.first_name or p.username} for p in perfis_reais()],
    }


@transaction.atomic
def _post(body):
    dados = json.loads(body)
    if not isinstance(dados, dict):
        raise PedidoInvalido("Envie um objeto JSON.")
    confirmar = set(dados) == {"confirmation"}
    if confirmar:
        codigo = dados["confirmation"]
        if not isinstance(codigo, str) or not codigo.isascii():
            raise PedidoInvalido("Confirmação inválida.")
        previa = signing.loads(codigo, salt=SALT, max_age=600)
        dados = previa["pedido"]
    estado, executar = preparar(dados)
    # A assinatura liga o pedido aos dados que o Muse exibiu antes da aprovação.
    atual = json.loads(json.dumps({
        "pedido": dados, "antes": estado, "dia": timezone.localdate(),
    }, cls=DjangoJSONEncoder))
    if not confirmar:
        return {**atual, "confirmation": signing.dumps(atual, salt=SALT)}
    if previa != atual:
        raise PedidoInvalido("Dados alterados. Consulte novamente.", 409)
    return {"aplicado": True, **executar()}


@csrf_exempt
@never_cache
@require_http_methods(["GET", "POST"])
def gestao_muse(request):
    token = os.getenv("MUSE_MANAGEMENT_TOKEN", "").strip()
    outros = ("MUSE_TOKEN", "IMPORT_TOKEN", "MUSE_CATEGORY_TOKEN", "MUSE_ROUTINE_TOKEN")
    if token in {os.getenv(k, "").strip() for k in outros} or not _validar_bearer(
        request.headers.get("Authorization", ""), token
    ):
        return JsonResponse({"erro": "Não autorizado."}, status=401)
    try:
        if request.method == "GET":
            return JsonResponse(_consultar(request))
        if request.content_type != "application/json":
            return JsonResponse({"erro": "Envie JSON."}, status=415)
        return JsonResponse(_post(request.body))
    except PedidoInvalido as exc:
        return JsonResponse({"erro": exc.motivo}, status=exc.status)
    except (ValueError, RecursionError, signing.BadSignature):
        return JsonResponse({"erro": "Pedido inválido ou confirmação vencida."}, status=400)
    except IntegrityError:
        return JsonResponse({"erro": "Conflito no cadastro."}, status=409)
