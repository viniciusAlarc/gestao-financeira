"""Regras da destinação mensal (decisão de 2026-11-26).

O cadastro (`Destinacao`) é a intenção que se repete; o `PlanoDestinacao` é a
fotografia do mês. O gasto não é guardado: sai dos `Movimento` da categoria,
sem os pagamentos de compromisso feitos pelo check (ligados a `Previsto`).
"""

from datetime import date
from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

from .models import Destinacao, Movimento, PlanoDestinacao, TipoValor

ZERO = Decimal("0.00")


def competencia_de(referencia: date) -> date:
    """Primeiro dia do mês da data de referência."""
    return referencia.replace(day=1)


def garantir_planos_do_mes(referencia: date | None = None) -> None:
    """Cria o plano do mês para cada destinação ativa, sem duplicar.

    Só gera para categoria ativa e que entra no gasto: desativar a categoria
    para o plano novo, como desativar a destinação. O mês já gerado fica.
    """
    competencia = competencia_de(referencia or timezone.localdate())
    ativas = Destinacao.objects.filter(
        ativa=True,
        categoria__ativa=True,
        categoria__entra_no_gasto=True,
        categoria__tipo=TipoValor.DESPESA,
    ).select_related("categoria")
    for destinacao in ativas:
        PlanoDestinacao.objects.get_or_create(
            destinacao=destinacao,
            competencia=competencia,
            defaults={"valor": destinacao.valor, "ativo": True},
        )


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
    linhas = (
        Movimento.objects.filter(
            cancelado=False,
            tipo=TipoValor.DESPESA,
            data__year=referencia.year,
            data__month=referencia.month,
            previsto__isnull=True,
        )
        .values("categoria_id")
        .annotate(total=Sum("valor"))
    )
    return {linha["categoria_id"]: linha["total"] for linha in linhas}
