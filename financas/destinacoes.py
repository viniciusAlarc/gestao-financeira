"""Regras da destinação mensal (decisão de 2026-11-26).

O cadastro (`Destinacao`) é a intenção que se repete; o `PlanoDestinacao` é a
fotografia do mês. O gasto não é guardado: sai dos `Movimento` da categoria,
sem os pagamentos de compromisso feitos pelo check (ligados a `Previsto`).
"""

from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .models import Destinacao, Movimento, PlanoDestinacao, TipoValor

ZERO = Decimal("0.00")

# Cache em memória das competências já garantidas neste processo; limpo
# automaticamente pelos signals de Destinacao, PlanoDestinacao e Categoria.
_meses_garantidos: set[date] = set()


def invalidar_cache_planos() -> None:
    """Limpa o cache de meses garantidos quando uma destinação, plano ou categoria muda."""
    _meses_garantidos.clear()


def competencia_de(referencia: date) -> date:
    """Primeiro dia do mês da data de referência."""
    return referencia.replace(day=1)


def _mes_seguinte(primeiro_dia: date) -> date:
    return (primeiro_dia.replace(day=28) + timedelta(days=4)).replace(day=1)


def garantir_planos_do_mes(referencia: date | None = None) -> None:
    """Cria o plano do mês para cada destinação ativa, sem duplicar.

    Só gera para categoria ativa e que entra no gasto: desativar a categoria
    para o plano novo, como desativar a destinação. O mês já gerado fica.
    """
    competencia = competencia_de(referencia or timezone.localdate())
    if competencia in _meses_garantidos:
        return
    faltando = list(
        Destinacao.objects.filter(
            ativa=True,
            categoria__ativa=True,
            categoria__entra_no_gasto=True,
            categoria__tipo=TipoValor.DESPESA,
        ).exclude(planos__competencia=competencia)
    )
    if faltando:
        PlanoDestinacao.objects.bulk_create(
            [
                PlanoDestinacao(
                    destinacao=destinacao,
                    competencia=competencia,
                    valor=destinacao.valor,
                    ativo=True,
                )
                for destinacao in faltando
            ],
            ignore_conflicts=True,
        )

    transaction.on_commit(lambda comp=competencia: _meses_garantidos.add(comp))


def atualizar_plano_do_mes(
    destinacao: Destinacao, referencia: date | None = None
) -> None:
    """Faz o plano do mês corrente acompanhar a edição do cadastro.

    Mês passado não muda: o histórico é a fotografia que já foi gerada.
    """
    competencia = competencia_de(referencia or timezone.localdate())
    PlanoDestinacao.objects.filter(
        destinacao=destinacao, competencia=competencia
    ).update(valor=destinacao.valor)


def gastos_por_categoria(referencia: date) -> dict[int, Decimal]:
    """Gasto de destinação por categoria no mês, numa consulta só.

    `previsto__isnull=True` deixa de fora o pagamento de compromisso feito pelo
    check: o mesmo dinheiro não entra no compromisso e na destinação.
    """
    mes = competencia_de(referencia)
    seguinte = _mes_seguinte(mes)
    linhas = (
        Movimento.objects.filter(
            cancelado=False,
            tipo=TipoValor.DESPESA,
            data__gte=mes,
            data__lt=seguinte,
            previsto__isnull=True,
        )
        .values("categoria_id")
        .annotate(total=Sum("valor"))
    )
    return {linha["categoria_id"]: linha["total"] for linha in linhas}
