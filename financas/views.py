"""Telas do app.

Fase 2 do plano (2026-11-01): a tela inicial responde, sem esforço, "quanto tenho hoje,
quanto gastei neste mês e o que está comprometido à frente".
"""

import logging
import os
import secrets
from datetime import date, timedelta
from decimal import Decimal
from io import StringIO
from itertools import groupby
from operator import attrgetter, itemgetter

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.management import call_command
from django.db import transaction
from django.db.models import (
    BooleanField,
    Case,
    Count,
    Exists,
    F,
    IntegerField,
    OuterRef,
    Q,
    Subquery,
    Sum,
    Value,
    When,
)
from django.db.models.functions import Coalesce
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.cache import patch_vary_headers
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .destinacoes import (
    atualizar_plano_do_mes,
    gastos_por_categoria,
    garantir_planos_do_mes,
)
from .forms import (
    CategoriaEdicaoForm,
    CategoriaForm,
    ContaForm,
    DestinacaoForm,
    EntradaFixaForm,
    GastoFixoForm,
    GastoParceladoForm,
    GastoVariavelForm,
    MetaAnualForm,
    MovimentoCategorizacaoForm,
    MovimentoRapidoForm,
    NomePerfilForm,
    PrevistoAvulsoEdicaoForm,
    TarefaForm,
    ValorPagoForm,
)
from .gastos_fixos import (
    atualizar_previsto_da_entrada,
    atualizar_previsto_do_mes,
    criar_parcelas,
    garantir_previstos_do_mes,
)
from .muse_api import (
    SECOES_VALIDAS,
    interpretar_mes,
    montar_resumo_financeiro,
    validar_token_muse,
)
from .models import (
    Categoria,
    ConclusaoTarefa,
    Conta,
    Destinacao,
    EntradaFixa,
    GastoFixo,
    MetaAnual,
    Movimento,
    NaturezaGasto,
    PlanoDestinacao,
    Previsto,
    Tarefa,
    TipoValor,
)
from .rotina import calendario_do_mes, conclusoes_do_mes, perfis_reais
from .templatetags.financas_extra import dinheiro

ZERO = Decimal("0.00")


def _com_vary_htmx(resposta):
    """Garante `Vary: HX-Request, HX-Target` quando a mesma URL serve página e parcial."""
    patch_vary_headers(resposta, ("HX-Request", "HX-Target"))
    return resposta


def _mes_de_valor(valor):
    """`AAAA-MM` vira o primeiro dia do mês; ausente ou inválido cai no corrente."""
    try:
        ano, mes = (int(parte) for parte in valor.split("-"))
        return date(ano, mes, 1)
    except (TypeError, ValueError, OverflowError):
        return timezone.localdate().replace(day=1)


def _mes_da_querystring(request):
    """Mês pedido em `?mes=AAAA-MM`; ausente ou inválido cai no mês corrente."""
    return _mes_de_valor(request.GET.get("mes", ""))


def _data_da_querystring(request):
    """Data pedida em `?dia=AAAA-MM-DD`; ausente ou inválida vira None."""
    valor = request.GET.get("dia", "").strip()
    if not valor:
        return None
    try:
        return date.fromisoformat(valor)
    except ValueError:
        return None


def _mes_anterior(primeiro_dia):
    return (primeiro_dia - timedelta(days=1)).replace(day=1)


def _mes_seguinte(primeiro_dia):
    return (primeiro_dia.replace(day=28) + timedelta(days=4)).replace(day=1)


def _url_do_mes(nome_rota, quando):
    """URL limpa no mês corrente; `?mes=AAAA-MM` quando a data é de outro mês."""
    url = reverse(nome_rota)
    if quando.replace(day=1) == timezone.localdate().replace(day=1):
        return url
    return f"{url}?mes={quando:%Y-%m}"


def _url_da_rotina(usuario, perfil, mes=None, dia=None, ano_metas=None):
    """Link de `/rotina/` preservando o perfil visto e, opcionalmente, mês, dia ou ano das metas.

    O dia tem precedência sobre o mês: o calendário abre no mês do dia pedido.
    Mês corrente e ano corrente saem como URL limpa.
    """
    parametros = []
    if perfil.pk != usuario.pk:
        parametros.append(f"perfil={perfil.pk}")
    if dia is not None:
        parametros.append(f"dia={dia:%Y-%m-%d}")
    elif (
        mes is not None
        and mes.replace(day=1) != timezone.localdate().replace(day=1)
    ):
        parametros.append(f"mes={mes:%Y-%m}")
    if (
        ano_metas is not None
        and ano_metas != timezone.localdate().year
    ):
        parametros.append(f"ano_metas={ano_metas}")
    url = reverse("financas:rotina")
    return f"{url}?{'&'.join(parametros)}" if parametros else url


def _ano_metas_da_querystring(request):
    """Lê `?ano_metas=AAAA` (2000–2100); ausente ou inválido cai no ano atual."""
    valor = request.GET.get("ano_metas", "").strip()
    if valor.isdigit():
        ano = int(valor)
        if 2000 <= ano <= 2100:
            return ano
    return timezone.localdate().year


def _previstos_do_mes(mes, tipo=None):
    """Previstos que pertencem a um mês (decisão do dono de 2026-11-22).

    O previsto gerado de gasto fixo pertence ao mês da `competencia`; o
    vencimento dele é do mesmo mês por construção, mas quem manda é a
    competência. O previsto avulso não tem competência e pertence ao mês do
    `vencimento`. `tipo=None` traz despesa e receita; a tela de previstos traz
    as duas e o total em aberto da tela inicial pede só despesa.
    """
    seguinte = _mes_seguinte(mes)
    consulta = Previsto.objects.filter(
        Q(competencia=mes)
        | Q(competencia__isnull=True, vencimento__gte=mes, vencimento__lt=seguinte)
    )
    if tipo is not None:
        consulta = consulta.filter(tipo=tipo)
    return consulta


def _mes_do_previsto(previsto):
    """Mês a que o previsto pertence: o da competência ou, no avulso, o do vencimento."""
    if previsto.competencia:
        return previsto.competencia.replace(day=1)
    return previsto.vencimento.replace(day=1)


@login_required
def inicio(request):
    """Os números da tela inicial, calculados a cada leitura (nunca guardados).

    Ordem decidida em 2026-11-28 (F2 da reestruturação de UX): saldo →
    "Livre no mês" (com a conta por extenso) → falta pagar e gasto realizado →
    prévia de "para onde foi". Leituras:
    - Saldo: só as contas ativas (decisão do dono em 2026-11-29), pela regra do plano
      (saldos iniciais + receitas − despesas).
    - Livre no mês: entradas previstas − gastos fixos do mês − gastos variáveis
      planejados. Não se soma ao gasto realizado.
    - Gasto realizado: despesas do mês corrente, de todas as contas, menos as
      categorias marcadas como fora do gasto (ex.: Investimento).
    - Falta pagar: só despesas abertas do mês corrente (decisão do dono).
    - Para onde foi: as cinco maiores categorias do gasto realizado.
    """
    hoje = timezone.localdate()
    mes = hoje.replace(day=1)
    mes_seguinte = _mes_seguinte(mes)

    # Antes de somar, garante que o mês corrente tem o previsto de cada cadastro
    # ativo (fixo, variável e entrada). Idempotente; só cria o que falta.
    garantir_previstos_do_mes()

    contas_ativas = Conta.objects.filter(ativa=True).annotate(
        receitas=Sum("movimentos__valor", filter=Q(
            movimentos__cancelado=False, movimentos__tipo=TipoValor.RECEITA
        )),
        despesas=Sum("movimentos__valor", filter=Q(
            movimentos__cancelado=False, movimentos__tipo=TipoValor.DESPESA
        )),
    )
    saldos = [
        (c.nome, c.saldo_inicial + (c.receitas or ZERO) - (c.despesas or ZERO))
        for c in contas_ativas
    ]
    totais = Movimento.objects.filter(cancelado=False).aggregate(
        gasto_mes=Sum(
            "valor",
            filter=Q(
                tipo=TipoValor.DESPESA,
                data__gte=mes,
                data__lt=mes_seguinte,
                categoria__entra_no_gasto=True,
            ),
        ),
        total_movimentos=Count("id"),
    )
    saldo = sum((valor for _, valor in saldos), ZERO)
    gasto_mes = totais["gasto_mes"] or ZERO

    # Prévia de "para onde foi" (2026-11-28): cinco maiores categorias do mês;
    # o percentual usa o mesmo total do gasto realizado, para a conta fechar.
    # Só consulta o banco quando existe gasto no mês.
    top_categorias = (
        list(
            Movimento.objects.filter(
                cancelado=False,
                tipo=TipoValor.DESPESA,
                data__gte=mes,
                data__lt=mes_seguinte,
                categoria__entra_no_gasto=True,
            )
            .values("categoria__nome")
            .annotate(total=Sum("valor"))
            .order_by("-total", "categoria__nome")[:5]
        )
        if gasto_mes
        else []
    )
    for item in top_categorias:
        item["percentual"] = (
            (item["total"] / gasto_mes * 100).quantize(Decimal("0.1"))
            if gasto_mes
            else ZERO
        )

    # Decisão do dono de 2026-12-15: fixos e variáveis vivem na tabela Previsto.
    # "Falta pagar" soma fixos + variáveis em aberto; "Livre no mês" subtrai
    # fixos e variáveis (usando o valor real pago quando o variável já foi pago).
    totais_previstos = _previstos_do_mes(mes).aggregate(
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
    destinacoes_planejadas = totais_previstos["variaveis"] or ZERO

    proximas_contas = (
        list(
            _previstos_do_mes(mes, tipo=TipoValor.DESPESA)
            .filter(status=Previsto.Status.ABERTO)
            .select_related("categoria")
            .order_by(F("vencimento").asc(nulls_last=True), "id")[:5]
        )
        if qtd_aberta
        else []
    )

    livre = entradas_planejadas - compromissos_planejados - destinacoes_planejadas

    # Estado vazio (2026-11-28): o cartão de primeiros passos só aparece quando
    # não há lançamento nem conta prevista.
    tem_dados = bool(
        totais["total_movimentos"]
        or entradas_planejadas
        or compromissos_planejados
        or destinacoes_planejadas
        or Previsto.objects.exists()
    )

    return render(
        request,
        "inicio.html",
        {
            "saldo": saldo,
            "saldos": saldos,
            "entradas_planejadas": entradas_planejadas,
            "compromissos_planejados": compromissos_planejados,
            "destinacoes_planejadas": destinacoes_planejadas,
            "livre": livre,
            "gasto_mes": gasto_mes,
            "previsto_aberto": previsto_aberto,
            "qtd_aberta": qtd_aberta,
            "proximas_contas": proximas_contas,
            "top_categorias": top_categorias,
            "tem_dados": tem_dados,
            "hoje": hoje,
        },
    )


LANCAMENTOS_POR_PAGINA = 40


def _pagina_da_querystring(request):
    """Página pedida em `?pagina=N`; ausente ou inválida cai na primeira."""
    try:
        pagina = int(request.GET.get("pagina", "1"))
    except (TypeError, ValueError):
        return 1
    return pagina if pagina >= 1 else 1


def _ultimo_dia_da_querystring(request):
    """Último dia já renderizado (`?ultimo_dia=AAAA-MM-DD`) para não repetir o cabeçalho."""
    valor = request.GET.get("ultimo_dia", "").strip()
    if not valor:
        return None
    try:
        return date.fromisoformat(valor)
    except ValueError:
        return None


def _eh_htmx_lancamentos_painel(request):
    """Indica troca de mês parcial no `#painel-lancamentos`."""
    return (
        request.headers.get("HX-Request") == "true"
        and request.headers.get("HX-Target") == "painel-lancamentos"
    )


def _eh_htmx_lancamentos_mais(request):
    """Indica carregamento incremental do botão 'Carregar mais'."""
    return (
        request.headers.get("HX-Request") == "true"
        and request.headers.get("HX-Target") == "lancamentos-mais"
    )


def _carregar_pagina_lancamentos(
    mes, pagina=1, ultimo_dia_anterior=None, incluir_total=True
):
    """Busca uma fatia leve dos movimentos do mês usando `.values()` e URL pré-montada.

    Quando o mês cabe inteiro na primeira página (`<= LANCAMENTOS_POR_PAGINA`),
    o total de despesas sai direto dos registros já lidos, sem consulta extra.
    """
    mes_seguinte = _mes_seguinte(mes)
    offset = (pagina - 1) * LANCAMENTOS_POR_PAGINA
    base_qs = Movimento.objects.filter(
        cancelado=False, data__gte=mes, data__lt=mes_seguinte
    )
    registros = list(
        base_qs.order_by("-data", "-id")
        .values(
            "id",
            "data",
            "valor",
            "tipo",
            "descricao",
            "categoria__nome",
            "categoria__entra_no_gasto",
            "criado_por__username",
            "conta__nome",
        )[offset : offset + LANCAMENTOS_POR_PAGINA + 1]
    )
    tem_mais = len(registros) > LANCAMENTOS_POR_PAGINA
    if tem_mais:
        registros = registros[:LANCAMENTOS_POR_PAGINA]

    # Resolve o padrão da URL uma única vez em vez de chamar `{% url %}` por linha.
    url_molde = reverse("financas:editar_movimento", args=[0])
    prefixo_url, sufixo_url = url_molde.split("0", 1)

    itens_prontos = [
        {
            "id": r["id"],
            "url_editar": f"{prefixo_url}{r['id']}{sufixo_url}",
            "descricao": r["descricao"],
            "titulo": r["descricao"] or r["categoria__nome"],
            "categoria_nome": r["categoria__nome"],
            "criado_por": r["criado_por__username"],
            "conta_nome": r["conta__nome"],
            "tipo": r["tipo"],
            "valor": r["valor"],
            "data": r["data"],
        }
        for r in registros
    ]
    dias = [
        {
            "data": dia,
            "continuacao": dia == ultimo_dia_anterior,
            "itens": list(itens),
        }
        for dia, itens in groupby(itens_prontos, key=itemgetter("data"))
    ]
    ultimo_dia = dias[-1]["data"] if dias else ultimo_dia_anterior

    total_despesas = None
    if incluir_total:
        if pagina == 1 and not tem_mais:
            total_despesas = sum(
                (
                    r["valor"]
                    for r in registros
                    if r["tipo"] == TipoValor.DESPESA
                    and r["categoria__entra_no_gasto"]
                ),
                ZERO,
            )
        else:
            total_despesas = (
                base_qs.filter(
                    tipo=TipoValor.DESPESA, categoria__entra_no_gasto=True
                ).aggregate(total=Sum("valor"))["total"]
                or ZERO
            )

    return {
        "dias": dias,
        "total_despesas": total_despesas,
        "tem_mais": tem_mais,
        "proxima_pagina": pagina + 1 if tem_mais else None,
        "ultimo_dia": ultimo_dia,
        "mes_atual": mes,
        "mes_anterior": _mes_anterior(mes),
        "mes_seguinte": mes_seguinte,
    }


@login_required
def lancamentos(request):
    """Fase 3: lançar em 3 toques e ver a lista do mês, que pode ser navegado.

    Decisões de 2026-11-03: o tipo vem da categoria escolhida e a conta é a
    marcada como padrão. Sem conta padrão ativa, a tela explica o que fazer em
    vez de escolher uma conta em silêncio.

    F4 da reestruturação de UX (2026-11-28): a lista vem primeiro e o formulário
    só aparece com `?novo=1` no celular (no desktop ele fica no painel lateral).
    O total usa o mesmo escopo do "Gasto realizado" da home e do Relatório: só
    categorias que entram no gasto (D-UX-5). A linha inteira leva para a edição.

    Performance (2026-12-16): consulta enxuta com `.values()`, paginação de 40 em
    40 com "Carregar mais" via HTMX e troca de mês parcial sem re-renderizar o
    formulário nem `base.html`.
    """
    hoje = timezone.localdate()
    mes = _mes_da_querystring(request)
    pagina = _pagina_da_querystring(request)

    if request.method == "GET" and _eh_htmx_lancamentos_mais(request):
        ultimo_dia_anterior = _ultimo_dia_da_querystring(request)
        contexto_mais = _carregar_pagina_lancamentos(
            mes,
            pagina=pagina,
            ultimo_dia_anterior=ultimo_dia_anterior,
            incluir_total=False,
        )
        return _com_vary_htmx(
            render(request, "_lancamentos_itens.html", contexto_mais)
        )

    if request.method == "GET" and _eh_htmx_lancamentos_painel(request):
        contexto_painel = _carregar_pagina_lancamentos(
            mes, pagina=pagina, incluir_total=True
        )
        contexto_painel["htmx_oob_cabecalho"] = True
        return _com_vary_htmx(
            render(request, "_painel_lancamentos.html", contexto_painel)
        )

    conta_padrao = Conta.objects.filter(padrao=True, ativa=True).first()
    categorias_ativas = list(Categoria.objects.filter(ativa=True))
    tem_categoria_ativa = bool(categorias_ativas)
    pode_lancar = conta_padrao is not None and tem_categoria_ativa

    form = (
        MovimentoRapidoForm(
            request.POST or None, categorias_prontas=categorias_ativas
        )
        if pode_lancar
        else None
    )
    mostrar_form = bool(request.GET.get("novo")) or request.method == "POST"

    if request.method == "POST" and form is not None and form.is_valid():
        movimento = form.save(commit=False)
        movimento.data = form.cleaned_data["data"] or hoje
        movimento.tipo = movimento.categoria.tipo
        movimento.conta = conta_padrao
        movimento.criado_por = request.user
        movimento.save()
        messages.success(
            request,
            f"Lançado: {movimento.descricao or movimento.categoria.nome} · {dinheiro(movimento.valor)}",
        )
        return redirect(_url_do_mes("financas:lancamentos", movimento.data))

    contexto_lista = _carregar_pagina_lancamentos(
        mes, pagina=pagina, incluir_total=True
    )
    return _com_vary_htmx(
        render(
            request,
            "lancamentos.html",
            {
                "form": form,
                "mostrar_form": mostrar_form,
                "conta_padrao": conta_padrao,
                "tem_categoria_ativa": tem_categoria_ativa,
                "hoje": hoje,
                "htmx_oob_cabecalho": False,
                **contexto_lista,
            },
        )
    )


def _motivo_sem_edicao(movimento):
    """Explica por que o lançamento não entra no formulário de edição."""
    if movimento.cancelado:
        return "Este lançamento foi desfeito e não pode ser editado."
    if movimento.origem != Movimento.Origem.MANUAL:
        return (
            "Lançamento importado do banco: valor e data são do banco. "
            "Ajuste a categoria e a descrição abaixo."
        )
    return (
        "Este lançamento veio de um gasto fixo pago. "
        "Desfaça o pagamento e lance de novo."
    )


@login_required
def editar_movimento(request, pk):
    """Corrige data, valor e categoria de um lançamento manual (2026-11-08).

    Importado do banco e lançamento vindo de previsto pago não entram: o primeiro
    tem o banco como fonte; o segundo desalinharia o previsto do movimento. A
    partir da F4 (2026-11-28) esses casos abrem a tela de detalhe, que explica o
    motivo e oferece o desfazer quando ele existe, em vez de sumir num redirect.
    """
    movimento = get_object_or_404(Movimento, pk=pk)
    if not movimento.pode_ser_editado:
        formulario = None
        if movimento.origem != Movimento.Origem.MANUAL and not movimento.cancelado:
            formulario = MovimentoCategorizacaoForm(
                instance=movimento, movimento=movimento
            )
        return render(
            request,
            "detalhe_movimento.html",
            {
                "movimento": movimento,
                "motivo": _motivo_sem_edicao(movimento),
                "form": formulario,
            },
        )

    # O ModelForm zera `instance.data` na validação quando o campo vem vazio;
    # a data original precisa ser guardada antes para o caso de a pessoa limpar.
    data_original = movimento.data
    form = MovimentoRapidoForm(request.POST or None, instance=movimento)
    if request.method == "POST" and form.is_valid():
        movimento = form.save(commit=False)
        movimento.data = form.cleaned_data["data"] or data_original
        movimento.tipo = movimento.categoria.tipo
        movimento.save()
        messages.success(
            request,
            f"Atualizado: {movimento.descricao or movimento.categoria.nome} · {dinheiro(movimento.valor)}",
        )
        return redirect(_url_do_mes("financas:lancamentos", movimento.data))

    return render(
        request, "editar_movimento.html", {"form": form, "movimento": movimento}
    )


@login_required
@require_POST
def categorizar_movimento(request, pk):
    """Categoriza e descreve um lançamento importado (2026-11-29).

    O app não consegue descrever o Pix sozinho: a API do Efí não manda o nome do
    pagador no recebido. Valor, data e conta continuam sendo do banco; aqui o
    dono ajusta categoria e descrição para a lista ficar útil. O manual usa a
    edição completa e o desfeito não se mexe.
    """
    movimento = get_object_or_404(Movimento, pk=pk)
    destino = _url_do_mes("financas:lancamentos", movimento.data)
    if movimento.origem == Movimento.Origem.MANUAL or movimento.cancelado:
        messages.error(
            request, "Só lançamento importado e ativo pode ser categorizado aqui."
        )
        return redirect(destino)

    form = MovimentoCategorizacaoForm(
        request.POST, instance=movimento, movimento=movimento
    )
    if form.is_valid():
        form.save()
        messages.success(request, "Categoria e descrição atualizadas.")
    else:
        messages.error(
            request, "Escolha uma categoria ativa do mesmo tipo do lançamento."
        )
    return redirect(destino)


@login_required
@require_POST
@transaction.atomic
def desfazer_movimento(request, pk):
    """Desfaz um lançamento manual sem apagar o registro (decisão de 2026-11-08).

    Se o lançamento veio do botão "Paguei", o previsto volta para aberto. O
    desfazer é idempotente e só roda para lançamento manual ativo: importado do
    Inter tem o banco como fonte e não se desfaz aqui.
    """
    movimento = get_object_or_404(Movimento.objects.select_for_update(), pk=pk)
    destino = _url_do_mes("financas:lancamentos", movimento.data)

    if movimento.cancelado:
        messages.info(request, "Este lançamento já foi desfeito.")
        return redirect(destino)
    if movimento.origem != Movimento.Origem.MANUAL:
        messages.error(
            request,
            "Lançamento importado do banco não pode ser desfeito: o banco é a fonte.",
        )
        return redirect(destino)

    previsto_reaberto = False
    previsto = getattr(movimento, "previsto", None)
    if previsto is not None and previsto.status == Previsto.Status.PAGO:
        previsto.status = Previsto.Status.ABERTO
        previsto.movimento = None
        previsto.save(update_fields=["status", "movimento"])
        previsto_reaberto = True

    movimento.cancelado = True
    movimento.cancelado_em = timezone.now()
    movimento.cancelado_por = request.user
    movimento.save(update_fields=["cancelado", "cancelado_em", "cancelado_por"])

    texto = (
        f"Desfeito: {movimento.descricao or movimento.categoria.nome} · "
        f"{dinheiro(movimento.valor)}"
    )
    if previsto_reaberto:
        texto += " O gasto fixo voltou para aberto."
    messages.success(request, texto)
    return redirect(destino)


def _eh_htmx_painel_mes(request):
    """Requisição HTMX direcionada ao painel do mês (não navegação hx-boost)."""
    return (
        request.headers.get("HX-Request") == "true"
        and request.headers.get("HX-Target") == "painel-mes"
    )


def _contexto_mes(
    request,
    mes,
    *,
    form_aberto="",
    forms_prontos=None,
    aviso_painel=None,
    parcial=False,
):
    """Monta o contexto da tela/painel Mês em uma consulta única de previstos.

    Quando `parcial=True` (trocas HTMX do `#painel-mes` sem formulário aberto),
    pula a instanciação dos quatro ModelForms e o agregado de `total_fixos`,
    mantendo o tempo de resposta mínimo.
    """
    hoje = timezone.localdate()
    conta_padrao = Conta.objects.filter(padrao=True, ativa=True).first()

    form_parcelado = None
    if parcial and not form_aberto:
        tipos_ativos = set(
            Categoria.objects.filter(ativa=True)
            .values_list("tipo", flat=True)
            .distinct()
        )
        tem_categoria_despesa_ativa = TipoValor.DESPESA in tipos_ativos
        tem_categoria_receita_ativa = TipoValor.RECEITA in tipos_ativos
        pode_criar = conta_padrao is not None and tem_categoria_despesa_ativa
        pode_criar_entrada = (
            conta_padrao is not None and tem_categoria_receita_ativa
        )
        form_fixo = form_variavel = form_entrada = None
        total_fixos = ZERO
    else:
        categorias_ativas = list(Categoria.objects.filter(ativa=True))
        categorias_despesa = [
            cat for cat in categorias_ativas if cat.tipo == TipoValor.DESPESA
        ]
        categorias_receita = [
            cat for cat in categorias_ativas if cat.tipo == TipoValor.RECEITA
        ]
        tem_categoria_despesa_ativa = bool(categorias_despesa)
        tem_categoria_receita_ativa = bool(categorias_receita)
        pode_criar = conta_padrao is not None and tem_categoria_despesa_ativa
        pode_criar_entrada = (
            conta_padrao is not None and tem_categoria_receita_ativa
        )
        forms_prontos = forms_prontos or {}
        if form_aberto == "parcelado" and pode_criar:
            form_parcelado = forms_prontos.get("form_parcelado") or GastoParceladoForm(
                prefix="parcelado", mes=mes, categorias_prontas=categorias_despesa
            )
        form_fixo = forms_prontos.get("form_fixo") or (
            GastoFixoForm(prefix="fixo", categorias_prontas=categorias_despesa)
            if pode_criar
            else None
        )
        form_variavel = forms_prontos.get("form_variavel") or (
            GastoVariavelForm(
                prefix="variavel", categorias_prontas=categorias_despesa
            )
            if pode_criar
            else None
        )
        form_entrada = forms_prontos.get("form_entrada") or (
            EntradaFixaForm(
                prefix="entrada", categorias_prontas=categorias_receita
            )
            if pode_criar_entrada
            else None
        )
        total_fixos = (
            GastoFixo.objects.filter(ativo=True).aggregate(total=Sum("valor"))[
                "total"
            ]
            or ZERO
        )

    # Uma única consulta traz todos os previstos do mês (lista + totais + metadados de histórico).
    fixo_meses_pagos_sq = (
        Previsto.objects.filter(
            fixo_id=OuterRef("fixo_id"),
            status__in=[Previsto.Status.IGNORADO, Previsto.Status.PAGO],
        )
        .values("fixo_id")
        .annotate(total=Count("id"))
        .values("total")
    )
    entrada_meses_pagos_sq = (
        Previsto.objects.filter(
            entrada_fixa_id=OuterRef("entrada_fixa_id"),
            status__in=[Previsto.Status.IGNORADO, Previsto.Status.PAGO],
        )
        .values("entrada_fixa_id")
        .annotate(total=Count("id"))
        .values("total")
    )
    fixo_tem_movimento_sq = Previsto.objects.filter(
        fixo_id=OuterRef("fixo_id"),
        movimento__isnull=False,
    )
    entrada_tem_movimento_sq = Previsto.objects.filter(
        entrada_fixa_id=OuterRef("entrada_fixa_id"),
        movimento__isnull=False,
    )
    todos_do_mes = list(
        _previstos_do_mes(mes)
        .select_related("categoria", "fixo", "entrada_fixa")
        .annotate(
            meses_pagos=Case(
                When(
                    fixo_id__isnull=False,
                    then=Coalesce(Subquery(fixo_meses_pagos_sq), Value(0)),
                ),
                When(
                    entrada_fixa_id__isnull=False,
                    then=Coalesce(Subquery(entrada_meses_pagos_sq), Value(0)),
                ),
                default=Value(0),
                output_field=IntegerField(),
            ),
            tem_movimento_vinculado=Case(
                When(fixo_id__isnull=False, then=Exists(fixo_tem_movimento_sq)),
                When(
                    entrada_fixa_id__isnull=False,
                    then=Exists(entrada_tem_movimento_sq),
                ),
                When(movimento__isnull=False, then=Value(True)),
                default=Value(False),
                output_field=BooleanField(),
            ),
        )
        .order_by(F("vencimento").asc(nulls_last=True), "id")
    )
    lista_previstos = [
        previsto
        for previsto in todos_do_mes
        if previsto.status in (Previsto.Status.ABERTO, Previsto.Status.IGNORADO)
    ]

    abertas = [
        previsto
        for previsto in lista_previstos
        if previsto.tipo == TipoValor.DESPESA
        and previsto.status == Previsto.Status.ABERTO
    ]
    total_aberto = sum((previsto.valor for previsto in abertas), ZERO)
    qtd_aberta = len(abertas)
    qtd_paga = sum(
        1
        for previsto in lista_previstos
        if previsto.tipo == TipoValor.DESPESA
        and previsto.status == Previsto.Status.IGNORADO
    )
    previstos_despesa = [
        previsto
        for previsto in lista_previstos
        if previsto.tipo == TipoValor.DESPESA
    ]
    previstos_receita = [
        previsto
        for previsto in lista_previstos
        if previsto.tipo == TipoValor.RECEITA
    ]

    entradas_planejadas_mes = sum(
        (p.valor for p in todos_do_mes if p.tipo == TipoValor.RECEITA),
        ZERO,
    )
    compromissos_planejados_mes = sum(
        (
            p.valor
            for p in todos_do_mes
            if p.tipo == TipoValor.DESPESA and p.natureza == NaturezaGasto.FIXO
        ),
        ZERO,
    )
    variaveis_planejados_mes = sum(
        (
            p.valor_pago if p.valor_pago is not None else p.valor
            for p in todos_do_mes
            if p.tipo == TipoValor.DESPESA
            and p.natureza == NaturezaGasto.VARIAVEL
        ),
        ZERO,
    )
    total_previstos_despesa_mes = (
        compromissos_planejados_mes + variaveis_planejados_mes
    )

    grupos_despesa = [
        {"chave": "atrasadas", "titulo": "Atrasadas", "itens": []},
        {"chave": "semana", "titulo": "Esta semana", "itens": []},
        {"chave": "mais_tarde", "titulo": "Mais tarde", "itens": []},
        {"chave": "sem_data", "titulo": "Sem data", "itens": []},
        {"chave": "pagas", "titulo": "Pagas", "itens": []},
    ]
    mapa_grupos = {grupo["chave"]: grupo for grupo in grupos_despesa}
    limite_semana = hoje + timedelta(days=7)
    for previsto in previstos_despesa:
        if previsto.status == Previsto.Status.IGNORADO:
            chave = "pagas"
        elif previsto.vencimento is None:
            chave = "sem_data"
        elif previsto.vencimento < hoje:
            chave = "atrasadas"
        elif previsto.vencimento <= limite_semana:
            chave = "semana"
        else:
            chave = "mais_tarde"
        mapa_grupos[chave]["itens"].append(previsto)

    entradas_abertas = [
        previsto
        for previsto in previstos_receita
        if previsto.status == Previsto.Status.ABERTO
    ]
    total_a_receber = sum((previsto.valor for previsto in entradas_abertas), ZERO)
    qtd_a_receber = len(entradas_abertas)
    livre = (
        entradas_planejadas_mes
        - compromissos_planejados_mes
        - variaveis_planejados_mes
    )

    previstos_qs = (
        _previstos_do_mes(mes)
        .filter(status__in=[Previsto.Status.ABERTO, Previsto.Status.IGNORADO])
        .order_by(F("vencimento").asc(nulls_last=True), "id")
    )

    return {
        "form_fixo": form_fixo,
        "form_parcelado": form_parcelado,
        "form_variavel": form_variavel,
        "form_entrada": form_entrada,
        "form_aberto": form_aberto,
        "pode_criar": pode_criar,
        "pode_criar_entrada": pode_criar_entrada,
        "aviso_painel": aviso_painel,
        "total_fixos": total_fixos,
        "previstos": previstos_qs,
        "total_aberto": total_aberto,
        "qtd_aberta": qtd_aberta,
        "qtd_paga": qtd_paga,
        "previstos_despesa": previstos_despesa,
        "previstos_receita": previstos_receita,
        "grupos_despesa": grupos_despesa,
        "entradas_planejadas_mes": entradas_planejadas_mes,
        "compromissos_planejados_mes": compromissos_planejados_mes,
        "variaveis_planejados_mes": variaveis_planejados_mes,
        "total_previstos_despesa_mes": total_previstos_despesa_mes,
        "total_destinacoes": variaveis_planejados_mes,
        "livre": livre,
        "total_a_receber": total_a_receber,
        "qtd_a_receber": qtd_a_receber,
        "hoje": hoje,
        "conta_padrao": conta_padrao,
        "tem_categoria_despesa_ativa": tem_categoria_despesa_ativa,
        "tem_categoria_receita_ativa": tem_categoria_receita_ativa,
        "mes_atual": mes,
        "mes_anterior": _mes_anterior(mes),
        "mes_seguinte": _mes_seguinte(mes),
    }


@login_required
def previstos(request):
    """Fase 4: gastos fixos mensais e os previstos do mês, em lista única.

    Decisão de 2026-11-08: o previsto nasce de um cadastro fixo e cada mês gera
    a instância daquele mês. O parcelado de 1x cobre o gasto pontual.

    Decisão do dono de 2026-11-22: a tela mostra uma lista única do mês, com a
    navegação de mês de Lançamentos e Relatório. O check grava `ignorado` e a
    tela chama esse estado de "Pago" (2026-11-20): o app não faz transação e
    quem lança o gasto real é a importação. Marcar não cria `Movimento`; a
    rota `pagar_previsto` continua existindo para pagamento manual fora da tela.
    A entrada fixa (2026-11-22) entra como previsto de receita na mesma lista;
    ela não soma no gasto do mês nem no previsto em aberto de despesas.

    Decisão do dono de 2026-11-26: a aba passa a se chamar "Mês" e ganha o
    bloco de destinações. A destinação não tem vencimento nem check; o gasto é
    a soma dos lançamentos da categoria no mês, sem os pagamentos de compromisso.
    """
    garantir_previstos_do_mes()
    mes = _mes_da_querystring(request)
    form_aberto = request.GET.get("novo", "").strip()
    forms_prontos = {}

    if request.method == "POST":
        conta_padrao = Conta.objects.filter(padrao=True, ativa=True).first()
        categorias_ativas = list(Categoria.objects.filter(ativa=True))
        categorias_despesa = [
            cat for cat in categorias_ativas if cat.tipo == TipoValor.DESPESA
        ]
        categorias_receita = [
            cat for cat in categorias_ativas if cat.tipo == TipoValor.RECEITA
        ]
        pode_criar = conta_padrao is not None and bool(categorias_despesa)
        pode_criar_entrada = conta_padrao is not None and bool(
            categorias_receita
        )

        enviou_fixo = (
            "fixo-dia_vencimento" in request.POST
            or "fixo-descricao" in request.POST
        )
        enviou_variavel = "variavel-descricao" in request.POST
        enviou_entrada = "entrada-dia_recebimento" in request.POST
        enviou_parcelado = any(chave.startswith("parcelado-") for chave in request.POST)
        if enviou_parcelado:
            form_aberto = "parcelado"
        elif enviou_fixo:
            form_aberto = "fixo"
        elif enviou_variavel:
            form_aberto = "variavel"
        elif enviou_entrada:
            form_aberto = "entrada"

        if enviou_parcelado and pode_criar:
            form_parcelado = GastoParceladoForm(
                request.POST, prefix="parcelado", mes=mes,
                categorias_prontas=categorias_despesa,
            )
            forms_prontos["form_parcelado"] = form_parcelado
            if form_parcelado.is_valid():
                criar_parcelas(mes, conta_padrao, form_parcelado.cleaned_data)
                messages.success(request, "Gasto parcelado adicionado.")
                return redirect(_url_do_mes("financas:previstos", mes))
        elif enviou_fixo and pode_criar:
            form_fixo = GastoFixoForm(
                request.POST,
                prefix="fixo",
                categorias_prontas=categorias_despesa,
            )
            forms_prontos["form_fixo"] = form_fixo
            if form_fixo.is_valid():
                gasto = form_fixo.save(commit=False)
                gasto.natureza = NaturezaGasto.FIXO
                gasto.conta = conta_padrao
                gasto.save()
                garantir_previstos_do_mes()
                messages.success(
                    request,
                    f"Gasto fixo: {gasto.descricao} · "
                    f"todo dia {gasto.dia_vencimento}",
                )
                return redirect("financas:previstos")
        elif enviou_variavel and pode_criar:
            form_variavel = GastoVariavelForm(
                request.POST,
                prefix="variavel",
                categorias_prontas=categorias_despesa,
            )
            forms_prontos["form_variavel"] = form_variavel
            if form_variavel.is_valid():
                gasto = form_variavel.save(commit=False)
                gasto.natureza = NaturezaGasto.VARIAVEL
                gasto.conta = conta_padrao
                gasto.save()
                garantir_previstos_do_mes()
                detalhe_dia = (
                    f" · todo dia {gasto.dia_vencimento}"
                    if gasto.dia_vencimento
                    else ""
                )
                messages.success(
                    request,
                    f"Gasto variável: {gasto.descricao} · "
                    f"{dinheiro(gasto.valor)} estimado{detalhe_dia}",
                )
                return redirect("financas:previstos")
        elif enviou_entrada and pode_criar_entrada:
            form_entrada = EntradaFixaForm(
                request.POST,
                prefix="entrada",
                categorias_prontas=categorias_receita,
            )
            forms_prontos["form_entrada"] = form_entrada
            if form_entrada.is_valid():
                entrada = form_entrada.save(commit=False)
                entrada.conta = conta_padrao
                entrada.save()
                garantir_previstos_do_mes()
                messages.success(
                    request,
                    f"Entrada fixa: {entrada.descricao} · "
                    f"todo dia {entrada.dia_recebimento}",
                )
                return redirect("financas:previstos")

    parcial = _eh_htmx_painel_mes(request)
    contexto = _contexto_mes(
        request,
        mes,
        form_aberto=form_aberto,
        forms_prontos=forms_prontos,
        parcial=parcial,
    )
    if parcial:
        return _com_vary_htmx(render(request, "_painel_mes.html", contexto))
    return _com_vary_htmx(render(request, "previstos.html", contexto))


def _responder_acao_mes(request, texto, *, tipo="sucesso", mes=None, voltar=""):
    """Responde uma ação de cadastro/previsto no painel HTMX do Mês ou com redirect."""
    if _eh_htmx_painel_mes(request):
        alvo_mes = mes or _mes_de_valor(request.POST.get("mes", ""))
        contexto = _contexto_mes(
            request,
            alvo_mes,
            aviso_painel={"texto": texto, "tipo": tipo},
            parcial=True,
        )
        return _com_vary_htmx(render(request, "_painel_mes.html", contexto))

    if tipo == "erro":
        messages.error(request, texto)
    elif tipo == "info":
        messages.info(request, texto)
    else:
        messages.success(request, texto)

    if voltar == "cadastros":
        return redirect("financas:cadastros")
    if mes is not None:
        return redirect(_url_do_mes("financas:previstos", mes))
    mes_post = request.POST.get("mes", "").strip()
    if mes_post:
        return redirect(_url_do_mes("financas:previstos", _mes_de_valor(mes_post)))
    return redirect("financas:previstos")


@login_required
def cadastros(request):
    """Gastos fixos, gastos variáveis e entradas que se repetem, fora do mês.

    A tela Mês mostra o mês; esta mostra os cadastros que geram as contas de
    cada mês. Editar vale do mês atual para frente; desativar para de gerar os
    meses seguintes e não apaga o histórico; excluir apaga o cadastro e seus
    previstos (exceto quando algum previsto tem lançamento vinculado).
    """
    anotacoes_gasto = {
        "meses_pagos": Count(
            "previstos",
            filter=Q(
                previstos__status__in=[
                    Previsto.Status.IGNORADO,
                    Previsto.Status.PAGO,
                ]
            ),
        ),
        "tem_movimento_vinculado": Exists(
            Previsto.objects.filter(
                fixo_id=OuterRef("pk"), movimento__isnull=False
            )
        ),
    }
    gastos_fixos = (
        GastoFixo.objects.filter(natureza=NaturezaGasto.FIXO)
        .select_related("categoria", "conta")
        .annotate(**anotacoes_gasto)
        .order_by("descricao")
    )
    gastos_variaveis = (
        GastoFixo.objects.filter(natureza=NaturezaGasto.VARIAVEL)
        .select_related("categoria", "conta")
        .annotate(**anotacoes_gasto)
        .order_by("descricao")
    )
    entradas_fixas = (
        EntradaFixa.objects.select_related("categoria", "conta")
        .annotate(
            meses_pagos=Count(
                "previstos",
                filter=Q(
                    previstos__status__in=[
                        Previsto.Status.IGNORADO,
                        Previsto.Status.PAGO,
                    ]
                ),
            ),
            tem_movimento_vinculado=Exists(
                Previsto.objects.filter(
                    entrada_fixa_id=OuterRef("pk"), movimento__isnull=False
                )
            ),
        )
        .order_by("descricao")
    )
    return render(
        request,
        "cadastros.html",
        {
            "gastos_fixos": gastos_fixos,
            "gastos_variaveis": gastos_variaveis,
            "entradas_fixas": entradas_fixas,
        },
    )


@login_required
def editar_gasto_fixo(request, pk):
    """Edita o cadastro do gasto fixo ou variável (decisões de 2026-11-08 e 2026-12-15).

    O previsto do mês corrente, se ainda aberto, acompanha descrição, valor,
    dia, categoria e conta. Mês pago ou ignorado não muda. Desativar para de
    gerar os meses seguintes; reativar volta a gerar a partir do mês corrente.
    """
    gasto = get_object_or_404(GastoFixo, pk=pk)
    eh_variavel = gasto.natureza == NaturezaGasto.VARIAVEL
    form_cls = GastoVariavelForm if eh_variavel else GastoFixoForm
    form = form_cls(request.POST or None, instance=gasto, prefix="fixo")
    if request.method == "POST" and form.is_valid():
        gasto = form.save()
        atualizar_previsto_do_mes(gasto)
        rotulo = "Gasto variável" if eh_variavel else "Gasto fixo"
        messages.success(request, f"{rotulo} atualizado: {gasto.descricao}")
        return redirect("financas:previstos")

    meses_pagos = gasto.previstos.filter(
        status__in=[Previsto.Status.IGNORADO, Previsto.Status.PAGO]
    ).count()
    tem_movimento_vinculado = gasto.previstos.filter(
        movimento__isnull=False
    ).exists()
    return render(
        request,
        "editar_gasto_fixo.html",
        {
            "form": form,
            "gasto": gasto,
            "eh_variavel": eh_variavel,
            "meses_pagos": meses_pagos,
            "tem_movimento_vinculado": tem_movimento_vinculado,
        },
    )


@login_required
@require_POST
@transaction.atomic
def desativar_gasto_fixo(request, pk):
    """Desativa o gasto fixo ou variável e apaga o previsto aberto do mês corrente."""
    gasto = get_object_or_404(GastoFixo.objects.select_for_update(), pk=pk)
    eh_variavel = gasto.natureza == NaturezaGasto.VARIAVEL
    rotulo = "Gasto variável" if eh_variavel else "Gasto fixo"
    voltar = request.POST.get("voltar", "")
    if not gasto.ativo:
        return _responder_acao_mes(
            request,
            f"Este {rotulo.lower()} já está inativo.",
            tipo="info",
            voltar=voltar,
        )

    gasto.ativo = False
    gasto.save(update_fields=["ativo"])
    removidos, _ = Previsto.objects.filter(
        fixo=gasto,
        competencia=timezone.localdate().replace(day=1),
        status=Previsto.Status.ABERTO,
    ).delete()

    texto = f"{rotulo} desativado: {gasto.descricao}."
    if removidos:
        texto += f" O {rotulo.lower()} aberto deste mês foi removido."
    return _responder_acao_mes(request, texto, voltar=voltar)


@login_required
@require_POST
@transaction.atomic
def excluir_gasto_fixo(request, pk):
    """Exclui o cadastro de gasto fixo/variável e todos os seus previstos.

    Recusa se algum previsto estiver vinculado a um Movimento antigo (integridade
    do histórico bancário/manual).
    """
    gasto = get_object_or_404(GastoFixo.objects.select_for_update(), pk=pk)
    eh_variavel = gasto.natureza == NaturezaGasto.VARIAVEL
    rotulo = "Gasto variável" if eh_variavel else "Gasto fixo"
    voltar = request.POST.get("voltar", "")

    if gasto.previstos.filter(movimento__isnull=False).exists():
        return _responder_acao_mes(
            request,
            f"Não é possível excluir {gasto.descricao}: existe pagamento vinculado a lançamento. Use Desativar.",
            tipo="erro",
            voltar=voltar,
        )

    descricao = gasto.descricao
    gasto.previstos.all().delete()
    gasto.delete()
    return _responder_acao_mes(
        request, f"{rotulo} excluído: {descricao}.", voltar=voltar
    )


@login_required
def editar_destinacao(request, pk):
    """Edita o cadastro da destinação; o plano do mês corrente acompanha.

    Meses passados não mudam. Desativar para de gerar os meses seguintes; o
    plano do mês corrente fica e pode ser removido pela tela "Mês".
    """
    destinacao = get_object_or_404(Destinacao, pk=pk)
    form = DestinacaoForm(
        request.POST or None, instance=destinacao, prefix="destinacao"
    )
    if request.method == "POST" and form.is_valid():
        destinacao = form.save()
        if destinacao.ativa:
            garantir_planos_do_mes()
            atualizar_plano_do_mes(destinacao)
        messages.success(
            request, f"Gasto variável atualizado: {destinacao.categoria.nome}"
        )
        return redirect("financas:previstos")

    return render(
        request,
        "editar_destinacao.html",
        {"form": form, "destinacao": destinacao},
    )


@login_required
@require_POST
@transaction.atomic
def alternar_destinacao_do_mes(request, pk):
    """Tira ou devolve a destinação no mês escolhido, sem apagar o plano.

    O plano inativo fica guardado: a geração do mês não o recria, e a mesma
    ação devolve com o valor do cadastro. É o "Remover do mês" da tela "Mês".
    """
    destinacao = get_object_or_404(Destinacao, pk=pk)
    mes = _mes_de_valor(request.POST.get("mes", ""))
    plano = PlanoDestinacao.objects.filter(
        destinacao=destinacao, competencia=mes
    ).first()

    if plano is None:
        PlanoDestinacao.objects.create(
            destinacao=destinacao,
            competencia=mes,
            valor=destinacao.valor,
            ativo=True,
        )
        messages.success(
            request,
            f"Gasto variável planejado no mês: {destinacao.categoria.nome}",
        )
    elif plano.ativo:
        plano.ativo = False
        plano.save(update_fields=["ativo"])
        messages.success(
            request,
            f"Gasto variável removido do mês: {destinacao.categoria.nome}",
        )
    else:
        plano.ativo = True
        plano.valor = destinacao.valor
        plano.save(update_fields=["ativo", "valor"])
        messages.success(
            request,
            f"Gasto variável de volta ao mês: {destinacao.categoria.nome}",
        )
    return redirect(_url_do_mes("financas:previstos", mes))


@login_required
def editar_entrada_fixa(request, pk):
    """Edita o cadastro da entrada fixa (decisão de 2026-11-22).

    O previsto de receita do mês corrente, se ainda aberto, acompanha descrição,
    valor, dia, categoria e conta. Mês marcado como "Pago" (`ignorado`) não
    muda. Desativar para de gerar os meses seguintes; reativar volta a gerar do
    mês corrente em diante.
    """
    entrada = get_object_or_404(EntradaFixa, pk=pk)
    form = EntradaFixaForm(
        request.POST or None, instance=entrada, prefix="entrada"
    )
    if request.method == "POST" and form.is_valid():
        entrada = form.save()
        atualizar_previsto_da_entrada(entrada)
        messages.success(
            request, f"Entrada fixa atualizada: {entrada.descricao}"
        )
        return redirect("financas:previstos")

    meses_pagos = entrada.previstos.filter(
        status__in=[Previsto.Status.IGNORADO, Previsto.Status.PAGO]
    ).count()
    tem_movimento_vinculado = entrada.previstos.filter(
        movimento__isnull=False
    ).exists()
    return render(
        request,
        "editar_entrada_fixa.html",
        {
            "form": form,
            "entrada": entrada,
            "meses_pagos": meses_pagos,
            "tem_movimento_vinculado": tem_movimento_vinculado,
        },
    )


@login_required
@require_POST
@transaction.atomic
def desativar_entrada_fixa(request, pk):
    """Desativa a entrada fixa e apaga o previsto aberto do mês corrente."""
    entrada = get_object_or_404(EntradaFixa.objects.select_for_update(), pk=pk)
    voltar = request.POST.get("voltar", "")
    if not entrada.ativo:
        return _responder_acao_mes(
            request,
            "Esta entrada fixa já está inativa.",
            tipo="info",
            voltar=voltar,
        )

    entrada.ativo = False
    entrada.save(update_fields=["ativo"])
    removidos, _ = Previsto.objects.filter(
        entrada_fixa=entrada,
        competencia=timezone.localdate().replace(day=1),
        status=Previsto.Status.ABERTO,
    ).delete()

    texto = f"Entrada fixa desativada: {entrada.descricao}."
    if removidos:
        texto += " A entrada aberta deste mês foi removida."
    return _responder_acao_mes(request, texto, voltar=voltar)


@login_required
@require_POST
@transaction.atomic
def excluir_entrada_fixa(request, pk):
    """Exclui a entrada fixa e todos os seus previstos, salvo se houver lançamento vinculado."""
    entrada = get_object_or_404(EntradaFixa.objects.select_for_update(), pk=pk)
    voltar = request.POST.get("voltar", "")

    if entrada.previstos.filter(movimento__isnull=False).exists():
        return _responder_acao_mes(
            request,
            f"Não é possível excluir {entrada.descricao}: existe recebimento vinculado a lançamento. Use Desativar.",
            tipo="erro",
            voltar=voltar,
        )

    descricao = entrada.descricao
    entrada.previstos.all().delete()
    entrada.delete()
    return _responder_acao_mes(
        request, f"Entrada fixa excluída: {descricao}.", voltar=voltar
    )


@login_required
def editar_previsto(request, pk):
    """Edita um gasto parcelado ou pontual (Previsto sem cadastro recorrente)."""
    previsto = get_object_or_404(Previsto, pk=pk)
    if previsto.fixo_id:
        return redirect("financas:editar_gasto_fixo", pk=previsto.fixo_id)
    if previsto.entrada_fixa_id:
        return redirect(
            "financas:editar_entrada_fixa", pk=previsto.entrada_fixa_id
        )
    mes = _mes_do_previsto(previsto)
    if previsto.movimento_id:
        messages.error(
            request,
            "Não é possível editar: este gasto está vinculado a um lançamento.",
        )
        return redirect(_url_do_mes("financas:previstos", mes))

    form = PrevistoAvulsoEdicaoForm(request.POST or None, instance=previsto)
    if request.method == "POST" and form.is_valid():
        previsto = form.save()
        messages.success(request, f"Gasto atualizado: {previsto.descricao}")
        return redirect(
            _url_do_mes("financas:previstos", _mes_do_previsto(previsto))
        )

    return render(
        request,
        "editar_previsto.html",
        {
            "form": form,
            "previsto": previsto,
            "mes_voltar": mes,
        },
    )


@login_required
@require_POST
@transaction.atomic
def excluir_previsto(request, pk):
    """Exclui somente este gasto parcelado ou pontual (Previsto sem cadastro recorrente)."""
    previsto = get_object_or_404(Previsto.objects.select_for_update(), pk=pk)
    mes = _mes_do_previsto(previsto)
    if previsto.fixo_id or previsto.entrada_fixa_id:
        return _responder_acao_mes(
            request,
            "Este item vem de um cadastro recorrente. Use as opções do cadastro.",
            tipo="erro",
            mes=mes,
        )
    if previsto.movimento_id:
        return _responder_acao_mes(
            request,
            f"Não é possível excluir {previsto.descricao}: está vinculado a um lançamento.",
            tipo="erro",
            mes=mes,
        )

    descricao = previsto.descricao
    previsto.delete()
    return _responder_acao_mes(
        request, f"Gasto excluído: {descricao}.", mes=mes
    )


@login_required
def contas(request):
    """Lista e cria contas (F5, 2026-11-28).

    O saldo de hoje é calculado (saldo inicial + receitas − despesas); só o
    saldo inicial é digitado. A conta padrão é a usada pelo lançamento rápido;
    o `save` do modelo desmarca as outras.
    """
    if request.method == "POST":
        form = ContaForm(request.POST)
        if form.is_valid():
            conta = form.save()
            messages.success(request, f"Conta criada: {conta.nome}")
            return redirect("financas:contas")
    else:
        form = ContaForm()

    lista_contas = list(Conta.objects.order_by("-padrao", "nome"))
    if lista_contas:
        totais_por_conta = {
            linha["conta_id"]: (
                (linha["receitas"] or ZERO) - (linha["despesas"] or ZERO)
            )
            for linha in Movimento.objects.filter(cancelado=False)
            .values("conta_id")
            .annotate(
                receitas=Sum("valor", filter=Q(tipo=TipoValor.RECEITA)),
                despesas=Sum("valor", filter=Q(tipo=TipoValor.DESPESA)),
            )
        }
        for conta in lista_contas:
            conta._saldo_calculado = conta.saldo_inicial + totais_por_conta.get(
                conta.pk, ZERO
            )

    return render(
        request,
        "contas.html",
        {"form": form, "contas": lista_contas},
    )


@login_required
def editar_conta(request, pk):
    conta = get_object_or_404(Conta, pk=pk)
    form = ContaForm(request.POST or None, instance=conta)
    if request.method == "POST" and form.is_valid():
        conta = form.save()
        messages.success(request, f"Conta atualizada: {conta.nome}")
        return redirect("financas:contas")
    return render(
        request, "editar_conta.html", {"form": form, "conta": conta}
    )


@login_required
@require_POST
@transaction.atomic
def marcar_conta_padrao(request, pk):
    conta = get_object_or_404(Conta.objects.select_for_update(), pk=pk)
    if not conta.ativa:
        messages.error(request, "Ative a conta antes de torná-la padrão.")
        return redirect("financas:contas")
    conta.padrao = True
    conta.save()
    messages.success(request, f"Conta padrão: {conta.nome}")
    return redirect("financas:contas")


@login_required
def categorias(request):
    """Cria e lista categorias por tipo (decisão de 2026-11-08).

    O tipo é escolhido na criação e fica fixo; desativar tira a categoria dos
    formulários sem apagar o histórico. Nome repetido no mesmo tipo é recusado.
    """
    if request.method == "POST":
        form = CategoriaForm(request.POST)
        if form.is_valid():
            categoria = form.save()
            messages.success(request, f"Categoria criada: {categoria.nome}")
            return redirect("financas:categorias")
    else:
        form = CategoriaForm()

    categorias_despesa = Categoria.objects.filter(
        tipo=TipoValor.DESPESA
    ).order_by("-ativa", "nome")
    categorias_receita = Categoria.objects.filter(
        tipo=TipoValor.RECEITA
    ).order_by("-ativa", "nome")

    return render(
        request,
        "categorias.html",
        {
            "form": form,
            "categorias_despesa": categorias_despesa,
            "categorias_receita": categorias_receita,
        },
    )


@login_required
def editar_categoria(request, pk):
    """Edita nome, ativa e 'entra no gasto'; o tipo fica fixo (2026-11-08)."""
    categoria = get_object_or_404(Categoria, pk=pk)
    form = CategoriaEdicaoForm(request.POST or None, instance=categoria)
    if request.method == "POST" and form.is_valid():
        categoria = form.save()
        messages.success(request, f"Categoria atualizada: {categoria.nome}")
        return redirect("financas:categorias")
    return render(
        request,
        "editar_categoria.html",
        {"form": form, "categoria": categoria},
    )


@login_required
@require_POST
@transaction.atomic
def pagar_previsto(request, pk):
    """Marca um previsto como pago e cria exatamente um movimento manual.

    O movimento usa a conta do próprio previsto, não a conta padrão: a padrão
    só decide onde um previsto novo nasce, e pode mudar depois.
    """
    hoje = timezone.localdate()
    previsto = get_object_or_404(
        Previsto.objects.select_for_update().filter(
            pk=pk,
            tipo=TipoValor.DESPESA,
        )
    )

    if previsto.status != Previsto.Status.ABERTO:
        messages.info(request, "Este gasto fixo já não está em aberto.")
        return redirect("financas:previstos")

    movimento = Movimento.objects.create(
        data=hoje,
        valor=previsto.valor,
        tipo=TipoValor.DESPESA,
        conta=previsto.conta,
        categoria=previsto.categoria,
        descricao=previsto.descricao,
        origem=Movimento.Origem.MANUAL,
        criado_por=request.user,
    )
    previsto.movimento = movimento
    previsto.status = Previsto.Status.PAGO
    previsto.save(update_fields=["movimento", "status"])

    messages.success(
        request,
        f"Pago: {previsto.descricao} · {dinheiro(previsto.valor)}",
    )
    return redirect("financas:previstos")


@login_required
@require_POST
@transaction.atomic
def ignorar_previsto(request, pk):
    """Marca o previsto do mês como "Pago" sem criar movimento (2026-11-08 / 2026-12-15).

    Para gasto fixo e entrada, marca direto. Para gasto variável, exige o campo
    `valor_pago` (valor real pago no mês) e grava junto com `status=ignorado`.
    Par simétrico de `reabrir_previsto` (G10) e idempotente.
    """
    previsto = get_object_or_404(Previsto.objects.select_for_update(), pk=pk)
    htmx_painel = _eh_htmx_painel_mes(request)
    aviso_painel = None

    if previsto.status == Previsto.Status.IGNORADO:
        if not htmx_painel:
            if previsto.tipo == TipoValor.RECEITA:
                messages.info(request, "Esta entrada já está recebida.")
            else:
                messages.info(request, "Este gasto previsto já está pago.")
    elif previsto.status != Previsto.Status.ABERTO:
        erro = "Só um item em aberto pode ser resolvido."
        if htmx_painel:
            aviso_painel = {"tipo": "error", "texto": erro}
        else:
            messages.error(request, erro)
    elif previsto.tipo == TipoValor.DESPESA and previsto.eh_variavel:
        form_valor = ValorPagoForm(request.POST)
        if not form_valor.is_valid():
            erro = f"Informe um valor válido para marcar {previsto.descricao} como pago."
            if htmx_painel:
                aviso_painel = {"tipo": "error", "texto": erro}
            else:
                messages.error(request, erro)
        else:
            previsto.valor_pago = form_valor.cleaned_data["valor_pago"]
            previsto.status = Previsto.Status.IGNORADO
            previsto.save(update_fields=["status", "valor_pago"])
            if not htmx_painel:
                messages.success(
                    request,
                    f"Pago: {previsto.descricao} · {dinheiro(previsto.valor_pago)}",
                )
    else:
        previsto.status = Previsto.Status.IGNORADO
        previsto.save(update_fields=["status"])
        if not htmx_painel:
            if previsto.tipo == TipoValor.RECEITA:
                messages.success(
                    request,
                    f"Recebido: {previsto.descricao} · {dinheiro(previsto.valor)}",
                )
            else:
                messages.success(
                    request,
                    f"Pago: {previsto.descricao} · {dinheiro(previsto.valor)}",
                )

    mes = _mes_do_previsto(previsto)
    if htmx_painel:
        contexto = _contexto_mes(
            request, mes, aviso_painel=aviso_painel, parcial=True
        )
        return _com_vary_htmx(render(request, "_painel_mes.html", contexto))
    return redirect(_url_do_mes("financas:previstos", mes))


@login_required
@require_POST
@transaction.atomic
def reabrir_previsto(request, pk):
    """Desfaz a resolução de um previsto, devolvendo-o para aberto (limpa `valor_pago`)."""
    previsto = get_object_or_404(Previsto.objects.select_for_update(), pk=pk)
    htmx_painel = _eh_htmx_painel_mes(request)
    aviso_painel = None

    if previsto.status == Previsto.Status.ABERTO:
        if not htmx_painel:
            messages.info(request, "Este item já está em aberto.")
    elif previsto.status != Previsto.Status.IGNORADO:
        erro = (
            "Só um item resolvido pode ser desfeito. Para desfazer um pagamento, "
            "use o desfazer do lançamento."
        )
        if htmx_painel:
            aviso_painel = {"tipo": "error", "texto": erro}
        else:
            messages.error(request, erro)
    else:
        previsto.status = Previsto.Status.ABERTO
        previsto.valor_pago = None
        previsto.save(update_fields=["status", "valor_pago"])
        if not htmx_painel:
            messages.success(
                request,
                f"De volta aos abertos: {previsto.descricao} · {dinheiro(previsto.valor)}",
            )

    mes = _mes_do_previsto(previsto)
    if htmx_painel:
        contexto = _contexto_mes(
            request, mes, aviso_painel=aviso_painel, parcial=True
        )
        return _com_vary_htmx(render(request, "_painel_mes.html", contexto))
    return redirect(_url_do_mes("financas:previstos", mes))


@login_required
def relatorio(request):
    """Fase 5: para onde foi o dinheiro do mês, por categoria.

    Só despesas do mês escolhido em `?mes=AAAA-MM`, em ordem decrescente de
    total, fora as categorias marcadas como fora do gasto e os movimentos
    desfeitos. O percentual é calculado sobre o total de despesas do mês. A soma
    das categorias é o mesmo total; a verificação do plano é coberta pela suíte.
    """
    hoje = timezone.localdate()
    mes = _mes_da_querystring(request)
    mes_seguinte = _mes_seguinte(mes)
    despesas = Movimento.objects.filter(
        cancelado=False,
        tipo=TipoValor.DESPESA,
        data__gte=mes,
        data__lt=mes_seguinte,
        categoria__entra_no_gasto=True,
    )
    movimentos = list(
        despesas.select_related("categoria").order_by(
            "categoria__nome", "-data", "-id"
        )
    )
    total_despesas = sum((movimento.valor for movimento in movimentos), ZERO)

    por_categoria: dict[str, list[Movimento]] = {}
    for movimento in movimentos:
        por_categoria.setdefault(movimento.categoria.nome, []).append(movimento)

    linhas = []
    for nome, itens in por_categoria.items():
        total = sum((item.valor for item in itens), ZERO)
        percentual = (
            (total / total_despesas * 100).quantize(Decimal("0.1"))
            if total_despesas
            else ZERO
        )
        linhas.append(
            {
                "nome": nome,
                "total": total,
                "percentual": percentual,
                "movimentos": itens,
            }
        )
    linhas.sort(key=lambda linha: (-linha["total"], linha["nome"]))

    return render(
        request,
        "relatorio.html",
        {
            "linhas": linhas,
            "total_despesas": total_despesas,
            "hoje": hoje,
            "mes_atual": mes,
            "mes_anterior": _mes_anterior(mes),
            "mes_seguinte": _mes_seguinte(mes),
        },
    )


# Rotina diária (2026-11-22): cada login tem as suas tarefas; os perfis reais
# desde 2026-11-29 criam e gerenciam a rotina um do outro. O check é por dia
# (`ConclusaoTarefa`), então a mesma lista reaparece em aberto à meia-noite sem
# perder o histórico.


def _nome_de_perfil(usuario):
    """Nome para a tela: nome completo quando existe, senão o login."""
    return usuario.get_full_name() or usuario.get_username()


def _tarefa_gerenciavel(pk, travar=False, perfis=None):
    """Tarefa de um perfil real; a de usuário técnico responde 404 (G9).

    `travar` pede `select_for_update` nas ações de check, que são atômicas.
    """
    if perfis is None:
        perfis = perfis_reais()
    consulta = (
        Tarefa.objects.select_related("dono").select_for_update()
        if travar
        else Tarefa.objects.select_related("dono")
    )
    return get_object_or_404(consulta, pk=pk, dono__in=perfis)


def _meta_gerenciavel(pk, travar=False, perfis=None):
    """Meta anual de um perfil real; a de usuário técnico responde 404 (G9)."""
    if perfis is None:
        perfis = perfis_reais()
    consulta = (
        MetaAnual.objects.select_related("dono").select_for_update()
        if travar
        else MetaAnual.objects.select_related("dono")
    )
    return get_object_or_404(consulta, pk=pk, dono__in=perfis)


def _eh_htmx_painel_rotina(request):
    """Requisição HTMX direcionada ao painel da rotina (não navegação hx-boost)."""
    return (
        request.headers.get("HX-Request") == "true"
        and request.headers.get("HX-Target") == "painel-rotina"
    )


def _contexto_rotina(
    request,
    dono,
    dia_pedido=None,
    mes_atual=None,
    form=None,
    perfis_visiveis=None,
    ano_metas=None,
    form_meta=None,
):
    """Monta o contexto completo da tela/painel de rotina para a data escolhida."""
    hoje = timezone.localdate()
    if perfis_visiveis is None:
        perfis_visiveis = perfis_reais()
    perfis = [
        {"pk": pessoa.pk, "nome": _nome_de_perfil(pessoa)}
        for pessoa in perfis_visiveis
        if pessoa.pk != request.user.pk
    ]

    if dia_pedido and dia_pedido > hoje:
        dia_pedido = None
    dia_selecionado = dia_pedido or hoje
    eh_hoje = dia_selecionado == hoje
    eh_ontem = dia_selecionado == (hoje - timedelta(days=1))

    if mes_atual is None:
        mes_atual = (
            dia_pedido.replace(day=1)
            if dia_pedido
            else _mes_da_querystring(request)
        )

    todas = list(
        Tarefa.objects.filter(dono=dono).order_by(
            F("horario").asc(nulls_last=True), "id"
        )
    )
    conclusoes_mes = conclusoes_do_mes(dono, mes_atual)
    if (
        dia_selecionado.year == mes_atual.year
        and dia_selecionado.month == mes_atual.month
    ):
        concluidas_no_dia = conclusoes_mes.get(dia_selecionado, set())
    else:
        concluidas_no_dia = set(
            ConclusaoTarefa.objects.filter(
                tarefa__dono=dono, data=dia_selecionado
            ).values_list("tarefa_id", flat=True)
        )

    for tarefa in todas:
        tarefa.concluida_no_dia = tarefa.pk in concluidas_no_dia

    # Na data selecionada entram apenas as tarefas que já existiam naquele dia
    # e valem naquele dia da semana; as demais ficam em "Outros dias" para
    # preservar o acesso ao Editar.
    tarefas = [
        tarefa
        for tarefa in todas
        if timezone.localtime(tarefa.criada_em).date() <= dia_selecionado
        and tarefa.acontece_em(dia_selecionado)
    ]
    agora = timezone.localtime().time()
    for tarefa in tarefas:
        tarefa.concluida_hoje = tarefa.concluida_no_dia
        tarefa.atrasada_hoje = bool(
            eh_hoje
            and tarefa.horario
            and not tarefa.concluida_no_dia
            and agora > tarefa.horario
        )
    ids_no_dia = {tarefa.pk for tarefa in tarefas}
    outras_tarefas = [tarefa for tarefa in todas if tarefa.pk not in ids_no_dia]
    concluidas = sum(1 for tarefa in tarefas if tarefa.concluida_no_dia)

    semanas = calendario_do_mes(
        dono, mes_atual, tarefas=todas, conclusoes=conclusoes_mes
    )
    for semana in semanas:
        for dia in semana:
            if dia is None:
                continue
            dia.selecionado = dia.data == dia_selecionado
            if not dia.futuro and dia.total:
                dia.link = _url_da_rotina(request.user, dono, dia=dia.data)

    mes_anterior = _mes_anterior(mes_atual)
    mes_seguinte = _mes_seguinte(mes_atual)
    dia_anterior = dia_selecionado - timedelta(days=1)
    dia_seguinte = dia_selecionado + timedelta(days=1)
    if eh_hoje:
        url_dia_seguinte = ""
    elif dia_seguinte == hoje:
        url_dia_seguinte = _url_da_rotina(request.user, dono)
    else:
        url_dia_seguinte = _url_da_rotina(request.user, dono, dia=dia_seguinte)

    if ano_metas is None:
        ano_metas = _ano_metas_da_querystring(request)
    ano_metas_atual = hoje.year
    metas_anuais = list(MetaAnual.objects.filter(dono=dono, ano=ano_metas))
    metas_concluidas = sum(1 for meta in metas_anuais if meta.concluida)
    dia_para_link = dia_pedido if dia_pedido else None
    mes_para_link = mes_atual if dia_pedido is None else None
    url_ano_metas_anterior = (
        _url_da_rotina(
            request.user,
            dono,
            mes=mes_para_link,
            dia=dia_para_link,
            ano_metas=ano_metas - 1,
        )
        if ano_metas > 2000
        else ""
    )
    url_ano_metas_seguinte = (
        _url_da_rotina(
            request.user,
            dono,
            mes=mes_para_link,
            dia=dia_para_link,
            ano_metas=ano_metas + 1,
        )
        if ano_metas < 2100
        else ""
    )
    url_ano_metas_atual = _url_da_rotina(
        request.user,
        dono,
        mes=mes_para_link,
        dia=dia_para_link,
        ano_metas=ano_metas_atual,
    )

    return {
        "perfis": perfis,
        "perfil_visto": dono,
        "nome_perfil_visto": _nome_de_perfil(dono),
        "outro_perfil": dono.pk != request.user.pk,
        "form": form if form is not None else TarefaForm(),
        "form_nome_perfil": NomePerfilForm(initial={"nome": _nome_de_perfil(dono)}),
        "tarefas": tarefas,
        "outras_tarefas": outras_tarefas,
        "total": len(tarefas),
        "concluidas": concluidas,
        "tem_tarefas": bool(todas),
        "hoje": hoje,
        "dia_selecionado": dia_selecionado,
        "eh_hoje": eh_hoje,
        "eh_ontem": eh_ontem,
        "url_dia_anterior": _url_da_rotina(
            request.user, dono, dia=dia_anterior, ano_metas=ano_metas
        ),
        "url_dia_seguinte": (
            _url_da_rotina(
                request.user,
                dono,
                dia=None if dia_seguinte == hoje else dia_seguinte,
                ano_metas=ano_metas,
            )
            if not eh_hoje
            else ""
        ),
        "url_hoje": _url_da_rotina(request.user, dono, ano_metas=ano_metas),
        "mes_atual": mes_atual,
        "mes_anterior": mes_anterior,
        "mes_seguinte": mes_seguinte,
        "url_mes_anterior": _url_da_rotina(
            request.user, dono, mes=mes_anterior, ano_metas=ano_metas
        ),
        "url_mes_seguinte": _url_da_rotina(
            request.user, dono, mes=mes_seguinte, ano_metas=ano_metas
        ),
        "url_historico": _url_da_rotina(
            request.user, dono, mes=mes_atual, ano_metas=ano_metas
        ),
        "semanas": semanas,
        "metas_anuais": metas_anuais,
        "metas_total": len(metas_anuais),
        "metas_concluidas": metas_concluidas,
        "ano_metas": ano_metas,
        "ano_metas_atual": ano_metas_atual,
        "url_ano_metas_anterior": url_ano_metas_anterior,
        "url_ano_metas_seguinte": url_ano_metas_seguinte,
        "url_ano_metas_atual": url_ano_metas_atual,
        "form_meta": form_meta if form_meta is not None else MetaAnualForm(),
    }


@login_required
def rotina(request):
    """Tarefas do perfil escolhido na data selecionada, com atualização via HTMX.

    `?perfil=<id>` abre a rotina da outra pessoa; desde 2026-11-29 os dois
    perfis reais criam, editam, excluem e marcam tarefa na rotina um do
    outro, então não existe mais o modo somente leitura. Usuário técnico da
    importação (Efí, Pluggy e o antigo Inter) não é perfil: não aparece no
    seletor e a rotina dele responde 404 (G9).
    `?dia=AAAA-MM-DD` seleciona qualquer data até hoje para a lista principal e
    alinhada ao calendário; `?mes=AAAA-MM` navega o calendário do histórico.
    """
    perfis_visiveis = perfis_reais()
    dono = request.user
    perfil_pedido = request.GET.get("perfil", "").strip()
    if perfil_pedido and perfil_pedido != str(request.user.pk):
        # Id não numérico também é "não existe": 404, nunca 500 (G9).
        if not perfil_pedido.isdigit():
            raise Http404("Perfil não encontrado.")
        dono = next(
            (
                pessoa
                for pessoa in perfis_visiveis
                if pessoa.pk == int(perfil_pedido)
            ),
            None,
        )
        if dono is None:
            raise Http404("Perfil não encontrado.")

    if request.method == "POST":
        form = TarefaForm(request.POST)
        if form.is_valid():
            tarefa = form.save(commit=False)
            tarefa.dono = dono
            tarefa.save()
            if dono.pk == request.user.pk:
                messages.success(request, f"Tarefa criada: {tarefa.titulo}")
            else:
                messages.success(
                    request,
                    f"Tarefa criada para {_nome_de_perfil(dono)}: {tarefa.titulo}",
                )
            return redirect(_url_da_rotina(request.user, dono))
    else:
        form = TarefaForm()

    dia_pedido = _data_da_querystring(request)
    contexto = _contexto_rotina(
        request,
        dono,
        dia_pedido=dia_pedido,
        form=form,
        perfis_visiveis=perfis_visiveis,
    )
    if _eh_htmx_painel_rotina(request):
        return _com_vary_htmx(render(request, "_painel_rotina.html", contexto))
    return _com_vary_htmx(render(request, "rotina.html", contexto))


@login_required
@require_POST
def alterar_nome_perfil(request, pk):
    """Atualiza o nome de exibição (`first_name`) de um perfil real da rotina.

    Usuário técnico ou inexistente responde 404 (G9). Limpa `last_name` para
    que `_nome_de_perfil` exiba exatamente o nome curto escolhido.
    """
    perfil = next((pessoa for pessoa in perfis_reais() if pessoa.pk == pk), None)
    if perfil is None:
        raise Http404("Perfil não encontrado.")

    form = NomePerfilForm(request.POST)
    if form.is_valid():
        perfil.first_name = form.cleaned_data["nome"]
        perfil.last_name = ""
        perfil.save(update_fields=["first_name", "last_name"])
        messages.success(request, f"Nome atualizado para {perfil.first_name}.")
    else:
        messages.error(request, "Informe um nome de exibição.")

    return redirect(_url_da_rotina(request.user, perfil))


def _data_do_post_rotina(request):
    """Lê `dia` opcional do POST da rotina; vazio usa hoje.

    Retorna `(data, veio_dia)`. Quando `dia` vem preenchido mas é inválido,
    retorna `(None, True)` para a view recusar com erro.
    """
    valor = request.POST.get("dia", "").strip()
    if not valor:
        return timezone.localdate(), False
    try:
        return date.fromisoformat(valor), True
    except ValueError:
        return None, True


@login_required
@require_POST
@transaction.atomic
def concluir_tarefa(request, pk):
    """Marca a tarefa de um perfil real como concluída hoje ou num dia anterior (idempotente)."""
    perfis_visiveis = perfis_reais()
    tarefa = _tarefa_gerenciavel(pk, travar=True, perfis=perfis_visiveis)
    hoje = timezone.localdate()
    data, veio_dia = _data_do_post_rotina(request)
    if data is None:
        if _eh_htmx_painel_rotina(request):
            return JsonResponse({"erro": "Data inválida."}, status=400)
        messages.error(request, "Data inválida.")
        return redirect(_url_da_rotina(request.user, tarefa.dono))
    if data > hoje:
        if _eh_htmx_painel_rotina(request):
            return JsonResponse(
                {"erro": "Não é possível marcar uma tarefa em um dia futuro."},
                status=400,
            )
        messages.error(request, "Não é possível marcar uma tarefa em um dia futuro.")
        return redirect(_url_da_rotina(request.user, tarefa.dono))

    _, criada = ConclusaoTarefa.objects.get_or_create(tarefa=tarefa, data=data)
    if _eh_htmx_painel_rotina(request):
        contexto = _contexto_rotina(
            request,
            tarefa.dono,
            dia_pedido=None if data == hoje else data,
            mes_atual=data.replace(day=1),
            perfis_visiveis=perfis_visiveis,
        )
        return _com_vary_htmx(render(request, "_painel_rotina.html", contexto))

    if data == hoje:
        if criada:
            messages.success(request, f"Concluída: {tarefa.titulo}")
        else:
            messages.info(request, "Esta tarefa já estava concluída hoje.")
    else:
        if criada:
            messages.success(
                request, f"Concluída em {data:%d/%m}: {tarefa.titulo}"
            )
        else:
            messages.info(
                request, f"Esta tarefa já estava concluída em {data:%d/%m}."
            )
    if veio_dia and data != hoje:
        return redirect(_url_da_rotina(request.user, tarefa.dono, dia=data))
    return redirect(_url_da_rotina(request.user, tarefa.dono))


@login_required
@require_POST
@transaction.atomic
def desfazer_conclusao_tarefa(request, pk):
    """Desmarca a tarefa de hoje ou de um dia anterior, preservando os demais dias (idempotente)."""
    perfis_visiveis = perfis_reais()
    tarefa = _tarefa_gerenciavel(pk, travar=True, perfis=perfis_visiveis)
    hoje = timezone.localdate()
    data, veio_dia = _data_do_post_rotina(request)
    if data is None:
        if _eh_htmx_painel_rotina(request):
            return JsonResponse({"erro": "Data inválida."}, status=400)
        messages.error(request, "Data inválida.")
        return redirect(_url_da_rotina(request.user, tarefa.dono))
    if data > hoje:
        if _eh_htmx_painel_rotina(request):
            return JsonResponse(
                {"erro": "Não é possível alterar um dia futuro."}, status=400
            )
        messages.error(request, "Não é possível alterar um dia futuro.")
        return redirect(_url_da_rotina(request.user, tarefa.dono))

    apagadas, _ = ConclusaoTarefa.objects.filter(
        tarefa=tarefa, data=data
    ).delete()
    if _eh_htmx_painel_rotina(request):
        contexto = _contexto_rotina(
            request,
            tarefa.dono,
            dia_pedido=None if data == hoje else data,
            mes_atual=data.replace(day=1),
            perfis_visiveis=perfis_visiveis,
        )
        return _com_vary_htmx(render(request, "_painel_rotina.html", contexto))

    if data == hoje:
        if apagadas:
            messages.success(request, f"Reaberta: {tarefa.titulo}")
        else:
            messages.info(request, "Esta tarefa já estava em aberto.")
    else:
        if apagadas:
            messages.success(
                request, f"Reaberta em {data:%d/%m}: {tarefa.titulo}"
            )
        else:
            messages.info(
                request, f"Esta tarefa já estava em aberto em {data:%d/%m}."
            )
    if veio_dia and data != hoje:
        return redirect(_url_da_rotina(request.user, tarefa.dono, dia=data))
    return redirect(_url_da_rotina(request.user, tarefa.dono))


@login_required
def editar_tarefa(request, pk):
    """Renomeia tarefa de um perfil real; a de usuário técnico responde 404 (G9)."""
    tarefa = _tarefa_gerenciavel(pk)
    form = TarefaForm(request.POST or None, instance=tarefa)
    if request.method == "POST" and form.is_valid():
        tarefa = form.save()
        messages.success(request, f"Tarefa atualizada: {tarefa.titulo}")
        return redirect(_url_da_rotina(request.user, tarefa.dono))
    return render(
        request,
        "editar_tarefa.html",
        {
            "form": form,
            "tarefa": tarefa,
            "url_voltar": _url_da_rotina(request.user, tarefa.dono),
        },
    )


@login_required
@require_POST
@transaction.atomic
def excluir_tarefa(request, pk):
    """Exclui a tarefa de um perfil real e o histórico dela (G9)."""
    tarefa = _tarefa_gerenciavel(pk)
    dono = tarefa.dono
    titulo = tarefa.titulo
    tarefa.delete()
    messages.success(request, f"Tarefa excluída: {titulo}")
    return redirect(_url_da_rotina(request.user, dono))


@login_required
@require_POST
def criar_meta_anual(request):
    """Cria uma meta anual no perfil e ano selecionados (G9)."""
    perfis_visiveis = perfis_reais()
    dono = request.user
    perfil_pedido = request.POST.get("perfil", "").strip()
    if perfil_pedido and perfil_pedido != str(request.user.pk):
        if not perfil_pedido.isdigit():
            raise Http404("Perfil não encontrado.")
        dono = next(
            (
                pessoa
                for pessoa in perfis_visiveis
                if pessoa.pk == int(perfil_pedido)
            ),
            None,
        )
        if dono is None:
            raise Http404("Perfil não encontrado.")

    ano_pedido = request.POST.get("ano", "").strip()
    if not ano_pedido:
        ano = timezone.localdate().year
    elif ano_pedido.isdigit() and 2000 <= int(ano_pedido) <= 2100:
        ano = int(ano_pedido)
    else:
        messages.error(request, "Ano inválido para a meta.")
        return redirect(_url_da_rotina(request.user, dono))

    form = MetaAnualForm(request.POST)
    if form.is_valid():
        meta = form.save(commit=False)
        meta.dono = dono
        meta.ano = ano
        meta.save()
        if dono.pk == request.user.pk:
            messages.success(request, f"Meta criada: {meta.titulo}")
        else:
            messages.success(
                request,
                f"Meta criada para {_nome_de_perfil(dono)}: {meta.titulo}",
            )
        return redirect(
            f"{_url_da_rotina(request.user, dono, ano_metas=ano)}#metas-anuais"
        )

    contexto = _contexto_rotina(
        request,
        dono,
        dia_pedido=_data_da_querystring(request),
        perfis_visiveis=perfis_visiveis,
        ano_metas=ano,
        form_meta=form,
    )
    return _com_vary_htmx(render(request, "rotina.html", contexto, status=400))


def _parametros_contexto_meta(request, meta):
    """Lê `dia` opcional enviado pelo check da meta para preservar o painel."""
    valor_dia = request.POST.get("dia", "").strip()
    dia_pedido = None
    if valor_dia:
        try:
            lido = date.fromisoformat(valor_dia)
            if lido <= timezone.localdate():
                dia_pedido = lido if lido != timezone.localdate() else None
        except ValueError:
            pass
    return dia_pedido


@login_required
@require_POST
@transaction.atomic
def concluir_meta_anual(request, pk):
    """Marca a meta anual de um perfil real como concluída (idempotente)."""
    perfis_visiveis = perfis_reais()
    meta = _meta_gerenciavel(pk, travar=True, perfis=perfis_visiveis)
    criada = not meta.concluida
    if criada:
        meta.concluida = True
        meta.concluida_em = timezone.now()
        meta.save(update_fields=["concluida", "concluida_em"])

    if _eh_htmx_painel_rotina(request):
        dia_pedido = _parametros_contexto_meta(request, meta)
        contexto = _contexto_rotina(
            request,
            meta.dono,
            dia_pedido=dia_pedido,
            perfis_visiveis=perfis_visiveis,
            ano_metas=meta.ano,
        )
        return _com_vary_htmx(render(request, "_painel_rotina.html", contexto))

    if criada:
        messages.success(request, f"Meta concluída: {meta.titulo}")
    else:
        messages.info(request, "Esta meta já estava concluída.")
    return redirect(
        f"{_url_da_rotina(request.user, meta.dono, ano_metas=meta.ano)}#metas-anuais"
    )


@login_required
@require_POST
@transaction.atomic
def desfazer_conclusao_meta_anual(request, pk):
    """Desmarca a conclusão de uma meta anual (idempotente)."""
    perfis_visiveis = perfis_reais()
    meta = _meta_gerenciavel(pk, travar=True, perfis=perfis_visiveis)
    alterada = meta.concluida
    if alterada:
        meta.concluida = False
        meta.concluida_em = None
        meta.save(update_fields=["concluida", "concluida_em"])

    if _eh_htmx_painel_rotina(request):
        dia_pedido = _parametros_contexto_meta(request, meta)
        contexto = _contexto_rotina(
            request,
            meta.dono,
            dia_pedido=dia_pedido,
            perfis_visiveis=perfis_visiveis,
            ano_metas=meta.ano,
        )
        return _com_vary_htmx(render(request, "_painel_rotina.html", contexto))

    if alterada:
        messages.success(request, f"Meta reaberta: {meta.titulo}")
    else:
        messages.info(request, "Esta meta já estava em aberto.")
    return redirect(
        f"{_url_da_rotina(request.user, meta.dono, ano_metas=meta.ano)}#metas-anuais"
    )


@login_required
def editar_meta_anual(request, pk):
    """Edita título e descrição de uma meta anual de perfil real (G9)."""
    meta = _meta_gerenciavel(pk)
    form = MetaAnualForm(request.POST or None, instance=meta)
    if request.method == "POST" and form.is_valid():
        meta = form.save()
        messages.success(request, f"Meta atualizada: {meta.titulo}")
        return redirect(
            f"{_url_da_rotina(request.user, meta.dono, ano_metas=meta.ano)}#metas-anuais"
        )
    return render(
        request,
        "editar_meta_anual.html",
        {
            "form": form,
            "meta": meta,
            "url_voltar": (
                f"{_url_da_rotina(request.user, meta.dono, ano_metas=meta.ano)}"
                "#metas-anuais"
            ),
        },
    )


@login_required
@require_POST
@transaction.atomic
def excluir_meta_anual(request, pk):
    """Exclui uma meta anual de um perfil real (G9)."""
    meta = _meta_gerenciavel(pk)
    dono = meta.dono
    ano = meta.ano
    titulo = meta.titulo
    meta.delete()
    messages.success(request, f"Meta excluída: {titulo}")
    return redirect(
        f"{_url_da_rotina(request.user, dono, ano_metas=ano)}#metas-anuais"
    )


from .pluggy_api import ErroConfiguracaoPluggy, ler_conexoes_pluggy

logger = logging.getLogger(__name__)


def _executar_importacao_pluggy(desde):
    """Roda `importar_pluggy` para todas as conexões configuradas no ambiente.

    No modo múltiplas conexões (`PLUGGY_CONEXOES`), importa uma por vez para que
    a falha de um banco não impeça a atualização dos demais. No modo legado
    (só `IMPORT_CONTA`), mantém a chamada direta com `conta=...`.
    """
    saida = StringIO()
    if not os.getenv("PLUGGY_CONEXOES", "").strip():
        conta = os.getenv("IMPORT_CONTA", "").strip()
        if not conta:
            raise ErroConfiguracaoPluggy(
                "falta definir PLUGGY_CONEXOES ou IMPORT_CONTA no servidor."
            )
        try:
            call_command(
                "importar_pluggy",
                conta=conta,
                desde=desde,
                stdout=saida,
                stderr=saida,
            )
        except Exception as erro:
            return [], [(conta, str(erro))], saida.getvalue(), False
        return [conta], [], saida.getvalue(), False

    conexoes = ler_conexoes_pluggy()
    if not conexoes:
        raise ErroConfiguracaoPluggy(
            "falta definir PLUGGY_CONEXOES ou IMPORT_CONTA no servidor."
        )

    sucessos = []
    falhas = []
    for conexao in conexoes:
        try:
            call_command(
                "importar_pluggy",
                conexao=conexao.nome,
                desde=desde,
                stdout=saida,
                stderr=saida,
            )
            sucessos.append(conexao.nome)
        except Exception as erro:
            falhas.append((conexao.nome, str(erro)))
    return sucessos, falhas, saida.getvalue(), True


@csrf_exempt
@require_POST
def importar_pluggy_tarefa(request):
    """Dispara o `importar_pluggy` para a rotina do GitHub Actions.

    O chamador é um cron, não uma pessoa: a autenticação é o token do header
    `X-Import-Token`, comparado com `IMPORT_TOKEN` do ambiente. Sem login e sem
    CSRF, porque não há sessão. Suporta `PLUGGY_CONEXOES` (múltiplas contas) e
    o modo legado (`IMPORT_CONTA`).

    A resposta sai do servidor e pode parar num log público, então leva só
    quantidades. Nome, número e id de conta ficam no log do servidor.
    """
    token = os.getenv("IMPORT_TOKEN", "").strip()
    recebido = request.headers.get("X-Import-Token", "").strip()
    if not token or not secrets.compare_digest(token, recebido):
        return JsonResponse({"erro": "não autorizado"}, status=403)

    # A rotina é incremental: a Pluggy relê os últimos 4 a 7 dias, então pedir
    # 7 dias basta e evita reprocessar todo o histórico a cada execução.
    desde = (timezone.localdate() - timedelta(days=7)).isoformat()
    try:
        sucessos, falhas, resumo, _multi = _executar_importacao_pluggy(desde)
    except ErroConfiguracaoPluggy as erro:
        logger.error("Importação da Pluggy sem configuração válida: %s", erro)
        return JsonResponse(
            {"ok": False, "erro": "Configuração incompleta; veja o log do servidor."},
            status=500,
        )

    corpo = {"ok": not falhas, "atualizadas": len(sucessos), "falhas": len(falhas)}
    if falhas:
        detalhes = "; ".join(f"{nome}: {motivo}" for nome, motivo in falhas)
        logger.error("Falha na importação da Pluggy: %s\n%s", detalhes, resumo)
        corpo["erro"] = "Falha na importação; veja o log do servidor."
    return JsonResponse(corpo, status=500 if falhas else 200)


@login_required
@require_POST
def atualizar_pluggy(request):
    """Roda o `importar_pluggy` direto do app (botão "Atualizar agora") e volta para o Início.

    A Pluggy não exige certificado de cliente (mTLS) e `api.pluggy.ai` está na
    allowlist gratuita do PythonAnywhere, então o app fala direto com a API sem
    intermediário. Suporta `PLUGGY_CONEXOES` (várias contas) e `IMPORT_CONTA`.
    """
    desde = (timezone.localdate() - timedelta(days=7)).isoformat()
    try:
        sucessos, falhas, _resumo, multi = _executar_importacao_pluggy(desde)
    except ErroConfiguracaoPluggy as erro:
        messages.error(request, f"A atualização não está configurada: {erro}")
        return redirect("financas:inicio")

    if not falhas:
        if multi and len(sucessos) > 1:
            messages.success(
                request,
                f"Extratos atualizados pela Pluggy ({', '.join(sucessos)}).",
            )
        else:
            messages.success(request, "Extrato atualizado pela Pluggy.")
        return redirect("financas:inicio")

    if sucessos:
        messages.success(
            request, f"Extrato atualizado para: {', '.join(sucessos)}."
        )
        detalhes = "; ".join(f"{nome} ({motivo})" for nome, motivo in falhas)
        messages.error(request, f"Falha ao atualizar: {detalhes}")
        return redirect("financas:inicio")

    detalhes = (
        "; ".join(f"{nome}: {motivo}" for nome, motivo in falhas)
        if multi
        else falhas[0][1]
    )
    messages.error(request, f"Não foi possível atualizar agora: {detalhes}")
    return redirect("financas:inicio")


@require_GET
def muse_financial_summary(request):
    """Resumo financeiro somente leitura para o conector do Muse (WhatsApp).

    Autenticado por `Authorization: Bearer <token>` comparado a `MUSE_TOKEN`.
    Aceita `?month=AAAA-MM` (padrão: mês atual) e `?section=pending|categories`.
    """
    if not validar_token_muse(request.headers.get("Authorization", "")):
        return JsonResponse({"erro": "não autorizado"}, status=401)

    section = request.GET.get("section", "").strip() or None
    if section and section not in SECOES_VALIDAS:
        return JsonResponse(
            {"erro": "seção inválida; use pending ou categories"}, status=400
        )

    mes_param = request.GET.get("month", "").strip() or None
    try:
        mes = interpretar_mes(mes_param)
    except ValueError:
        return JsonResponse({"erro": "mês inválido; use AAAA-MM"}, status=400)

    resposta = JsonResponse(montar_resumo_financeiro(mes=mes, section=section))
    resposta["Cache-Control"] = "no-store"
    return resposta


@require_GET
def service_worker(request):
    """Service Worker do PWA na raiz (`/`), fazendo cache só de estáticos."""
    resposta = render(
        request,
        "sw.js",
        content_type="application/javascript; charset=utf-8",
    )
    resposta["Cache-Control"] = "no-cache"
    return resposta
