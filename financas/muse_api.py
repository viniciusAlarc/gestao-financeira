"""Resumo financeiro somente leitura para o conector do Muse (WhatsApp).

Expõe os mesmos números que a tela Início e a aba Mês calculam, já prontos
em JSON (valores decimais como string e datas em ISO 8601), para o Muse
responder consultas no WhatsApp e enviar o resumo semanal.

Segurança (G13): a autenticação usa um token exclusivo e somente leitura
(`MUSE_TOKEN` no `.env`), nunca compartilhado com `IMPORT_TOKEN`.
"""

import os
import secrets
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.utils import timezone

from .destinacoes import garantir_planos_do_mes, gastos_por_categoria
from .gastos_fixos import garantir_previstos_do_mes
from .models import Conta, Movimento, PlanoDestinacao, Previsto, TipoValor

ZERO = Decimal("0.00")
SECOES_VALIDAS = frozenset({"pending", "categories"})


def _fmt_decimal(valor: Decimal) -> str:
    """Formata valor monetário como string decimal com 2 casas (ex.: '1234.56')."""
    return str(valor.quantize(Decimal("0.01")))


def _mes_seguinte(primeiro_dia: date) -> date:
    return (primeiro_dia.replace(day=28) + timedelta(days=4)).replace(day=1)


def validar_token_muse(header_authorization: str) -> bool:
    """Confere `Authorization: Bearer <token>` contra `MUSE_TOKEN` do ambiente."""
    esperado = os.getenv("MUSE_TOKEN", "").strip()
    if not esperado:
        return False

    partes = (header_authorization or "").strip().split(None, 1)
    if len(partes) != 2 or partes[0].lower() != "bearer":
        return False

    recebido = partes[1].strip()
    if not recebido:
        return False
    return secrets.compare_digest(esperado, recebido)


def interpretar_mes(valor: str | None) -> date | None:
    """Interpreta `AAAA-MM` para o primeiro dia do mês; lança ValueError se inválido."""
    if not valor:
        return None
    partes = valor.strip().split("-")
    if len(partes) != 2 or len(partes[0]) != 4 or len(partes[1]) != 2:
        raise ValueError("formato inválido")
    ano, mes = int(partes[0]), int(partes[1])
    return date(ano, mes, 1)


def _previstos_do_mes(mes: date):
    mes_seguinte = _mes_seguinte(mes)
    return Previsto.objects.filter(
        Q(competencia=mes)
        | Q(competencia__isnull=True, vencimento__gte=mes, vencimento__lt=mes_seguinte)
    )


def _status_pendente(vencimento: date, hoje: date) -> str:
    if vencimento < hoje:
        return "overdue"
    if vencimento == hoje:
        return "due_today"
    return "pending"


def montar_resumo_financeiro(
    mes: date | None = None, section: str | None = None
) -> dict:
    """Monta o JSON do resumo financeiro do mês para o Muse.

    Reaproveita exatamente as mesmas regras da tela Início:
    - Saldo: só contas ativas (saldos iniciais + receitas − despesas).
    - Planejado do mês: entradas − gastos fixos − gastos variáveis = livre.
    - Gasto realizado: despesas do mês com `categoria.entra_no_gasto=True`.
    - Falta pagar: despesas previstas com status `aberto` no mês.
    """
    agora = timezone.localtime()
    hoje = agora.date()
    mes_corrente = hoje.replace(day=1)
    mes_ref = mes or mes_corrente
    mes_seguinte = _mes_seguinte(mes_ref)
    ultimo_dia = mes_seguinte - timedelta(days=1)

    # Só garante previstos/planos para o mês corrente ou futuro (não cria retroativo).
    if mes_ref >= mes_corrente:
        garantir_previstos_do_mes(mes_ref)
        garantir_planos_do_mes(mes_ref)

    payload: dict = {
        "generated_at": agora.isoformat(timespec="seconds"),
        "timezone": "America/Sao_Paulo",
        "currency": "BRL",
        "period": {
            "start": mes_ref.isoformat(),
            "end": ultimo_dia.isoformat(),
        },
    }

    incluir_tudo = section is None
    incluir_pendentes = incluir_tudo or section == "pending"
    incluir_categorias = incluir_tudo or section == "categories"

    if incluir_tudo:
        saldo_inicial = (
            Conta.objects.filter(ativa=True).aggregate(total=Sum("saldo_inicial"))[
                "total"
            ]
            or ZERO
        )
        totais_saldo = Movimento.objects.filter(
            cancelado=False, conta__ativa=True
        ).aggregate(
            receitas=Sum("valor", filter=Q(tipo=TipoValor.RECEITA)),
            despesas=Sum("valor", filter=Q(tipo=TipoValor.DESPESA)),
        )
        saldo = (
            saldo_inicial
            + (totais_saldo["receitas"] or ZERO)
            - (totais_saldo["despesas"] or ZERO)
        )
        payload["balances"] = {"total": _fmt_decimal(saldo)}

    despesas_do_mes = Movimento.objects.filter(
        cancelado=False,
        tipo=TipoValor.DESPESA,
        data__gte=mes_ref,
        data__lt=mes_seguinte,
        categoria__entra_no_gasto=True,
    )
    gasto_mes = (
        (despesas_do_mes.aggregate(total=Sum("valor"))["total"] or ZERO)
        if incluir_categorias
        else ZERO
    )

    previsto_aberto = ZERO
    qtd_aberta = 0
    if incluir_pendentes:
        totais_previstos = _previstos_do_mes(mes_ref).aggregate(
            previsto_aberto=Sum(
                "valor",
                filter=Q(tipo=TipoValor.DESPESA, status=Previsto.Status.ABERTO),
            ),
            qtd_aberta=Count(
                "id",
                filter=Q(tipo=TipoValor.DESPESA, status=Previsto.Status.ABERTO),
            ),
            entradas=Sum("valor", filter=Q(tipo=TipoValor.RECEITA)),
            compromissos=Sum("valor", filter=Q(tipo=TipoValor.DESPESA)),
        )
        previsto_aberto = totais_previstos["previsto_aberto"] or ZERO
        qtd_aberta = totais_previstos["qtd_aberta"] or 0
        entradas_planejadas = totais_previstos["entradas"] or ZERO
        compromissos_planejados = totais_previstos["compromissos"] or ZERO

    planos_por_categoria: dict[int, Decimal] = {}
    if incluir_tudo or incluir_categorias:
        planos = list(
            PlanoDestinacao.objects.filter(competencia=mes_ref, ativo=True).values_list(
                "destinacao__categoria_id", "valor"
            )
        )
        planos_por_categoria = {cat_id: valor for cat_id, valor in planos}

    if incluir_tudo:
        destinacoes_planejadas = sum(planos_por_categoria.values(), ZERO)
        livre = entradas_planejadas - compromissos_planejados - destinacoes_planejadas
        payload["planned_month"] = {
            "income": _fmt_decimal(entradas_planejadas),
            "fixed_expenses": _fmt_decimal(compromissos_planejados),
            "variable_expenses": _fmt_decimal(destinacoes_planejadas),
            "free": _fmt_decimal(livre),
        }

    expenses: dict = {}
    if incluir_categorias:
        expenses["paid"] = _fmt_decimal(gasto_mes)
    if incluir_pendentes:
        expenses["pending"] = _fmt_decimal(previsto_aberto)
        expenses["pending_count"] = qtd_aberta
    payload["expenses"] = expenses

    if incluir_pendentes:
        pendentes = (
            _previstos_do_mes(mes_ref)
            .filter(tipo=TipoValor.DESPESA, status=Previsto.Status.ABERTO)
            .select_related("categoria")
            .order_by("vencimento", "id")
        )
        payload["pending_payments"] = [
            {
                "description": item.descricao,
                "category": item.categoria.nome,
                "due_date": item.vencimento.isoformat(),
                "amount": _fmt_decimal(item.valor),
                "status": _status_pendente(item.vencimento, hoje),
            }
            for item in pendentes
        ]

    if incluir_categorias:
        gastos_destinacao = (
            gastos_por_categoria(mes_ref) if planos_por_categoria else {}
        )
        linhas = (
            despesas_do_mes.values("categoria_id", "categoria__nome")
            .annotate(total=Sum("valor"))
            .order_by("-total", "categoria__nome")
        )
        categorias = []
        for linha in linhas:
            total_cat = linha["total"]
            percentual = (
                (total_cat / gasto_mes * 100).quantize(Decimal("0.1"))
                if gasto_mes
                else Decimal("0.0")
            )
            item_cat = {
                "category": linha["categoria__nome"],
                "amount": _fmt_decimal(total_cat),
                "percent": str(percentual),
            }
            cat_id = linha["categoria_id"]
            if cat_id in planos_por_categoria:
                planejado = planos_por_categoria[cat_id]
                gasto_var = gastos_destinacao.get(cat_id, ZERO)
                item_cat["planned"] = _fmt_decimal(planejado)
                item_cat["remaining"] = _fmt_decimal(planejado - gasto_var)
            categorias.append(item_cat)
        payload["expenses_by_category"] = categorias

    return payload
