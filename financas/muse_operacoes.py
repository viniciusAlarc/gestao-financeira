"""Operações permitidas ao Muse. Cada preparação valida sem gravar e devolve a ação."""

from django.apps import apps
from django.db import connection
from django.forms.models import model_to_dict
from django.utils import timezone

from . import forms
from .destinacoes import atualizar_plano_do_mes, garantir_planos_do_mes
from .gastos_fixos import (
    atualizar_previsto_da_entrada, atualizar_previsto_do_mes, criar_parcelas,
    garantir_previstos_do_mes,
)
from .importacao_pluggy import CATEGORIA_PADRAO
from .models import (
    Categoria, Conta, Destinacao, EntradaFixa, GastoFixo,
    Movimento, PlanoDestinacao, Previsto,
)
from .muse_api import interpretar_mes
from .rotina import perfis_reais


class PedidoInvalido(Exception):
    def __init__(self, motivo, status=400):
        self.motivo = motivo
        self.status = status


def _id(pk):
    if type(pk) is not int or not 0 < pk < 2**63:
        raise PedidoInvalido("ID inválido.")
    return pk


def _buscar(query, pk):
    item = query.select_for_update().filter(pk=_id(pk)).first()
    if not item:
        raise PedidoInvalido("Item indisponível.", 404)
    return item


def _perfil(pk):
    pk = _id(pk)
    for pessoa in perfis_reais():
        if pessoa.pk == pk:
            return pessoa
    raise PedidoInvalido("Perfil indisponível.", 404)


def _validar(form):
    if not form.is_valid():
        raise PedidoInvalido(form.errors)
    return form.cleaned_data


def _mes(valor):
    if not isinstance(valor, str) or not valor:
        raise PedidoInvalido("Informe o mês AAAA-MM.")
    return interpretar_mes(valor)


def _padrao():
    conta = Conta.objects.filter(ativa=True, padrao=True).first()
    if not conta:
        raise PedidoInvalido("Defina uma conta padrão ativa.")
    return conta


def _ultimo(model):
    return model.objects.order_by("-pk").values_list("pk", flat=True).first()


CADASTROS = {
    "conta": (Conta, forms.ContaForm),
    "categoria": (Categoria, forms.CategoriaForm),
    "fixo": (GastoFixo, forms.GastoFixoForm),
    "variavel": (GastoFixo, forms.GastoVariavelForm),
    "entrada": (EntradaFixa, forms.EntradaFixaForm),
    "destinacao": (Destinacao, forms.DestinacaoForm),
}


def _cadastro(recurso, pk, campos):
    modelo, formulario = CADASTROS[recurso]
    query = modelo.objects.all()
    if modelo == GastoFixo:
        query = query.filter(natureza=recurso)
    objeto = _buscar(query, pk) if pk else modelo()
    if modelo == Categoria and pk:
        formulario = forms.CategoriaEdicaoForm
    permitidos = formulario.Meta.fields
    if not campos or set(campos) - set(permitidos):
        raise PedidoInvalido("Campos inválidos para o cadastro.")
    antes = model_to_dict(objeto, fields=permitidos)
    estado = {"cadastro": antes} if pk else {"ultimo_id": _ultimo(modelo)}
    if modelo == Conta:
        estado["padrao"] = Conta.objects.filter(padrao=True).values_list("id", flat=True).first()
    if modelo == Categoria and "nome" in campos:
        nome = campos["nome"].strip()
        if nome != objeto.nome and CATEGORIA_PADRAO in (objeto.nome, nome):
            raise PedidoInvalido("Nome reservado para a importação.")
    if modelo in (GastoFixo, EntradaFixa):
        if not pk:
            objeto.conta = _padrao()
        elif modelo == GastoFixo:
            estado["aberto"] = list(objeto.previstos.filter(
                competencia=timezone.localdate().replace(day=1), status=Previsto.Status.ABERTO
            ).values("id", "valor", "vencimento"))
        estado["conta_id"] = objeto.conta_id
    valores = antes | campos
    # Conta.save desmarca a anterior. Validar a unicidade antes disso impediria a troca.
    tornar_padrao = modelo == Conta and valores["padrao"]
    if tornar_padrao:
        if not valores["ativa"]:
            raise PedidoInvalido("A conta padrão precisa estar ativa.")
        valores["padrao"] = False
    form = formulario(valores, instance=objeto)
    _validar(form)

    def salvar():
        if tornar_padrao:
            form.instance.padrao = True
        item = form.save()
        if modelo in (GastoFixo, EntradaFixa):
            if not pk:
                garantir_previstos_do_mes()
            elif modelo == EntradaFixa:
                atualizar_previsto_da_entrada(item)
            elif not item.ativo and antes["ativo"]:
                Previsto.objects.filter(
                    fixo=item, competencia=timezone.localdate().replace(day=1),
                    status=Previsto.Status.ABERTO,
                ).delete()
            else:
                atualizar_previsto_do_mes(item)
        elif modelo == Destinacao and item.ativa:
            garantir_planos_do_mes()
            atualizar_plano_do_mes(item)
        return {"id": item.pk}

    return estado, salvar


def _parcelar(campos):
    mes = _mes(campos.pop("mes", None))
    if set(campos) != set(forms.GastoParceladoForm.Meta.fields):
        raise PedidoInvalido("Informe todos os campos das parcelas.")
    conta = _padrao()
    dados = _validar(forms.GastoParceladoForm(campos, mes=mes))

    def salvar():
        criar_parcelas(mes, conta, dados)
        return {"quantidade": dados["quantidade"]}

    return {"conta_id": conta.pk, "ultimo_id": _ultimo(Previsto)}, salvar


def _previsto(pk, campos):
    item = _buscar(Previsto.objects, pk)
    if item.status not in (Previsto.Status.ABERTO, Previsto.Status.IGNORADO):
        raise PedidoInvalido("Pagamento vinculado a lançamento.", 409)
    fechar = campos.get("resolvido")
    if type(fechar) is not bool:
        raise PedidoInvalido("Informe resolvido.")
    valor = None
    if fechar and item.eh_variavel:
        valor = _validar(forms.ValorPagoForm(campos))["valor_pago"]
    if set(campos) != ({"resolvido", "valor_pago"} if valor is not None else {"resolvido"}):
        raise PedidoInvalido("Campos incompatíveis com o previsto.")
    destino = Previsto.Status.IGNORADO if fechar else Previsto.Status.ABERTO
    if destino == item.status and valor != item.valor_pago:
        raise PedidoInvalido("Reabra o previsto antes de corrigir o valor.", 409)

    def salvar():
        if destino != item.status:
            item.status = destino
            item.valor_pago = valor
            item.save(update_fields=["status", "valor_pago"])
        return {"id": pk, "status": destino}

    return model_to_dict(item, exclude=["movimento"]), salvar


def _plano(pk, campos):
    item = _buscar(Destinacao.objects, pk)
    if set(campos) != {"mes", "ativo"} or type(campos["ativo"]) is not bool:
        raise PedidoInvalido("Informe mês e ativo.")
    mes = _mes(campos["mes"])
    plano = PlanoDestinacao.objects.filter(destinacao=item, competencia=mes).first()

    def salvar():
        if plano is None and campos["ativo"]:
            PlanoDestinacao.objects.create(destinacao=item, competencia=mes, valor=item.valor)
        elif plano and plano.ativo != campos["ativo"]:
            plano.ativo = campos["ativo"]
            if plano.ativo:
                plano.valor = item.valor
            plano.save()
        return {"id": pk, "ativo": campos["ativo"]}

    return {"valor": item.valor, "plano": model_to_dict(plano) if plano else None}, salvar


def _nome(pk, campos):
    perfil = _perfil(pk)
    if set(campos) != {"nome"}:
        raise PedidoInvalido("Informe apenas nome.")
    nome = _validar(forms.NomePerfilForm(campos))["nome"]

    def salvar():
        perfil.first_name, perfil.last_name = nome, ""
        perfil.save(update_fields=["first_name", "last_name"])
        return {"id": pk, "nome": nome}

    return {"nome": perfil.first_name or perfil.username}, salvar


def _lancamento(pk, campos):
    item = _buscar(Movimento.objects.filter(cancelado=False), pk)
    if set(campos) != {"categoria"}:
        raise PedidoInvalido("Informe apenas categoria.")
    destino = (
        Categoria.objects.filter(
            pk=campos["categoria"], ativa=True, tipo=item.tipo
        )
        .exclude(nome=CATEGORIA_PADRAO)
        .first()
    )
    if not destino:
        raise PedidoInvalido("Categoria indisponível para esse tipo.")

    def salvar():
        if item.categoria_id != destino.pk:
            item.categoria = destino
            item.save(update_fields=["categoria"])
        return {"id": pk, "categoria_id": destino.pk}

    estado = {
        "lancamento": {
            "id": item.pk,
            "data": item.data,
            "descricao": item.descricao,
            "valor": item.valor,
            "tipo": item.tipo,
            "conta_id": item.conta_id,
            "categoria_id": item.categoria_id,
        },
        "categoria_destino": {
            "id": destino.pk,
            "nome": destino.nome,
            "tipo": destino.tipo,
            "entra_no_gasto": destino.entra_no_gasto,
        },
    }
    return estado, salvar


def modelo_meta():
    # A publicação da rotina anual e sua migration são independentes do Muse.
    try:
        modelo = apps.get_model("financas", "MetaAnual")
    except LookupError:
        modelo = None
    if modelo is None or modelo._meta.db_table not in connection.introspection.table_names():
        raise PedidoInvalido("Metas anuais indisponíveis nesta instalação.", 409)
    return modelo


def _meta(pk, campos):
    MetaAnual = modelo_meta()

    perfil = _perfil(campos.pop("perfil", None))
    if pk:
        meta = _buscar(MetaAnual.objects.filter(dono=perfil), pk)
        estado = model_to_dict(meta)
    else:
        ano = campos.pop("ano", None)
        if type(ano) is not int or not 2000 <= ano <= 2100:
            raise PedidoInvalido("Ano inválido.")
        meta = MetaAnual(dono=perfil, ano=ano)
        estado = {"ultimo_id": _ultimo(MetaAnual)}
    if pk and campos == {"excluir": True}:
        def excluir():
            meta.delete()
            return {"excluida": pk}
        return estado, excluir
    if pk and set(campos) == {"concluida"} and type(campos["concluida"]) is bool:
        if campos["concluida"] != meta.concluida:
            meta.concluida = campos["concluida"]
            meta.concluida_em = timezone.now() if meta.concluida else None
    elif campos and not set(campos) - {"titulo", "descricao"}:
        form = forms.MetaAnualForm(model_to_dict(meta) | campos, instance=meta)
        _validar(form)
    else:
        raise PedidoInvalido("Campos inválidos para a meta.")

    def salvar():
        meta.save()
        return {"id": meta.pk}

    return estado, salvar


def preparar(pedido):
    """Sem despacho dinâmico de modelos ou de views. Só estes recursos admitem escrita."""
    recurso = pedido.get("recurso")
    dados = pedido.get("campos")
    if (set(pedido) - {"recurso", "id", "campos"} or not isinstance(recurso, str)
            or not isinstance(dados, dict) or not dados):
        raise PedidoInvalido("Informe recurso, campos e, para editar, id.")
    pk = _id(pedido["id"]) if "id" in pedido else None
    for chave, valor in dados.items():
        if chave in ("ativo", "ativa", "padrao", "entra_no_gasto", "excluir", "concluida", "resolvido"):
            valido = type(valor) is bool
        elif chave in ("categoria", "perfil", "ano", "quantidade", "dia_vencimento", "dia_recebimento"):
            valido = type(valor) is int or (chave == "dia_vencimento" and valor is None)
        else:
            valido = isinstance(valor, str)
        if not valido:
            raise PedidoInvalido(f"Tipo inválido em {chave}.")
    campos = dados.copy()
    if "categoria" in campos:
        _id(campos["categoria"])
    if recurso in CADASTROS:
        return _cadastro(recurso, pk, campos)
    if recurso == "parcelas" and not pk:
        return _parcelar(campos)
    if recurso == "meta":
        return _meta(pk, campos)
    if pk and recurso in ("previsto", "plano", "perfil", "lancamento"):
        return {
            "previsto": _previsto,
            "plano": _plano,
            "perfil": _nome,
            "lancamento": _lancamento,
        }[recurso](pk, campos)
    raise PedidoInvalido("Operação indisponível.")
