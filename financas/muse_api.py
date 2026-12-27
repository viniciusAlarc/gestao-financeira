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

from django.db.models import Count, F, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from .gastos_fixos import garantir_previstos_do_mes
from .models import Conta, Movimento, NaturezaGasto, Previsto, TipoValor

ZERO = Decimal("0.00")
SECOES_VALIDAS = frozenset({"pending", "categories"})


def _fmt_decimal(valor: Decimal) -> str:
    """Formata valor monetário como string decimal com 2 casas (ex.: '1234.56')."""
    return str(valor.quantize(Decimal("0.01")))


def _mes_seguinte(primeiro_dia: date) -> date:
    return (primeiro_dia.replace(day=28) + timedelta(days=4)).replace(day=1)


TOKENS_MUSE = ("MUSE_TOKEN", "MUSE_ROUTINE_TOKEN", "MUSE_CATEGORY_TOKEN", "MUSE_MANAGEMENT_TOKEN")


def validar_token_muse(header_authorization: str) -> bool:
    return sufixo_muse(header_authorization, "MUSE_TOKEN") is not None


def sufixo_muse(header_authorization: str, servico: str) -> str | None:
    """Retorna '' para o principal, '_2' para o segundo e None para acesso negado."""
    partes = (header_authorization or "").strip().split(None, 1)
    if len(partes) != 2 or partes[0].lower() != "bearer":
        return None
    recebido = partes[1].strip().encode()
    # Um segredo repetido não identifica de forma inequívoca o conector e o serviço.
    correspondencias = [
        (chave, sufixo)
        for chave in TOKENS_MUSE
        for sufixo in ("", "_2")
        if secrets.compare_digest(recebido, os.getenv(chave + sufixo, "").strip().encode())
    ]
    if not recebido or secrets.compare_digest(recebido, os.getenv("IMPORT_TOKEN", "").strip().encode()):
        return None
    if len(correspondencias) != 1 or correspondencias[0][0] != servico:
        return None
    return correspondencias[0][1]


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


def _status_pendente(vencimento: date | None, hoje: date) -> str:
    if vencimento is None:
        return "pending"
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

    # Só garante previstos para o mês corrente ou futuro (não cria retroativo).
    if mes_ref >= mes_corrente:
        garantir_previstos_do_mes(mes_ref)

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
    entradas_planejadas = ZERO
    compromissos_planejados = ZERO
    variaveis_planejados = ZERO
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
            compromissos=Sum(
                "valor",
                filter=Q(tipo=TipoValor.DESPESA, natureza=NaturezaGasto.FIXO),
            ),
            variaveis=Sum(
                Coalesce("valor_pago", "valor"),
                filter=Q(tipo=TipoValor.DESPESA, natureza=NaturezaGasto.VARIAVEL),
            ),
        )
        previsto_aberto = totais_previstos["previsto_aberto"] or ZERO
        qtd_aberta = totais_previstos["qtd_aberta"] or 0
        entradas_planejadas = totais_previstos["entradas"] or ZERO
        compromissos_planejados = totais_previstos["compromissos"] or ZERO
        variaveis_planejados = totais_previstos["variaveis"] or ZERO

    if incluir_tudo:
        livre = entradas_planejadas - compromissos_planejados - variaveis_planejados
        payload["planned_month"] = {
            "income": _fmt_decimal(entradas_planejadas),
            "fixed_expenses": _fmt_decimal(compromissos_planejados),
            "variable_expenses": _fmt_decimal(variaveis_planejados),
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
            .order_by(F("vencimento").asc(nulls_last=True), "id")
        )
        payload["pending_payments"] = [
            {
                "description": item.descricao,
                "category": item.categoria.nome,
                "due_date": item.vencimento.isoformat() if item.vencimento else None,
                "amount": _fmt_decimal(item.valor),
                "status": _status_pendente(item.vencimento, hoje),
                "nature": item.natureza,
            }
            for item in pendentes
        ]

    if incluir_categorias:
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
            categorias.append(
                {
                    "category": linha["categoria__nome"],
                    "amount": _fmt_decimal(total_cat),
                    "percent": str(percentual),
                }
            )
        payload["expenses_by_category"] = categorias

    return payload
