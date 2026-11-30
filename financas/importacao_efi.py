"""Importação dos Pix do Efí para `Movimento` (integração Efí, Fase 1).

Mapeamento decidido no plano `docs-dev/a-codar/04-integracao-efi-bank.md`
(seção 6), sobre a documentação oficial conferida em 2026-11-28:

- chave antiduplicidade: `endToEndId` em `Movimento.id_externo` (32 caracteres,
  cabe nos 100 do campo). Pix sem `endToEndId` é recusado, nunca ignorado.
- Pix recebido vira receita; Pix enviado com status `REALIZADO` vira despesa.
  Enviado `NAO_REALIZADO` e `EM_PROCESSAMENTO` ficam fora e aparecem no
  relatório; status desconhecido é erro daquela transação.
- devolução liquidada (`status` `DEVOLVIDO`) vira despesa com o `rtrId` como
  `id_externo` e o valor positivo; `EM_PROCESSAMENTO` e `NAO_REALIZADO` ficam
  fora e aparecem no relatório.
- data: `horario` (recebido) e `horario.liquidacao` (enviado), convertidos para
  o fuso de São Paulo e truncados (lição do fuso da Pluggy).
- valor: texto da API vira `Decimal`, sempre positivo com 2 casas.
- descrição: `infoPagador` no recebido e o nome do favorecido no enviado,
  truncada em 120.
- categoria: a Efí não manda categoria; usamos `Não categorizado` com as regras
  por descrição do projeto (as mesmas que a Pluggy usava).
- autoria: usuário técnico `Efí`, sem senha utilizável e sem privilégio.
- origem: `Movimento.Origem.EFI`.

Nada aqui chama a API: a função recebe as listas já lidas pelo cliente
(`efi_api.py`). Isso permite testar o mapeamento sem rede.
"""

from __future__ import annotations

import os
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

from .models import Categoria, Movimento, TipoValor

USUARIO_TECNICO = "Efí"
CATEGORIA_PADRAO = "Não categorizado"
# Regras por descrição, comparadas sem acento e em minúsculas. A categoria só é
# usada se existir no app com o tipo do movimento.
REGRAS_DESCRICAO = (
    (("ifood", "rappi", "uber eats"), "Alimentação", True),
    (("darf", "receita federal"), "Impostos", True),
    (("transferencia entre contas", "ted"), "Transferência", False),
)
FUSO_LOCAL = ZoneInfo("America/Sao_Paulo")
TAMANHO_MAXIMO_DESCRICAO = 120
STATUS_ENVIO_QUE_ENTRA = {"REALIZADO"}
STATUS_ENVIO_EM_ANDAMENTO = {"EM_PROCESSAMENTO"}
STATUS_DEVOLUCAO_LIQUIDADA = {"DEVOLVIDO"}
STATUS_DEVOLUCAO_EM_ANDAMENTO = {"EM_PROCESSAMENTO", "NAO_REALIZADO"}


@dataclass(frozen=True)
class PixPulado:
    """Pix que não entrou porque já existia ou porque o dinheiro não se moveu."""

    id_pix: str
    motivo: str


@dataclass(frozen=True)
class PixComErro:
    """Pix recusado por dado inválido; o motivo vai no relatório, nunca em silêncio."""

    id_pix: str
    motivo: str


@dataclass
class RelatorioImportacaoEfi:
    """Resultado de uma importação. `dry_run` diz se algo foi gravado de fato."""

    dry_run: bool = False
    criados: list[str] = field(default_factory=list)
    pulados: list[PixPulado] = field(default_factory=list)
    erros: list[PixComErro] = field(default_factory=list)

    @property
    def total(self) -> int:
        """Quantos itens foram lidos (cada um cai em criados, pulados ou erros)."""
        return len(self.criados) + len(self.pulados) + len(self.erros)


def importar_pix(
    recebidos, enviados, conta, usuario=None, dry_run=False, data_corte=None
):
    """Converte os Pix do Efí em `Movimento` da conta.

    `recebidos` e `enviados` são as listas devolvidas pelo cliente. `usuario` é
    o autor gravado em `criado_por`; sem ele, o usuário técnico `Efí` é criado.
    Com `dry_run=True` nada é escrito (nem movimento, nem categoria, nem
    usuário) e o relatório mostra o que *seria* feito.

    `data_corte` é a data mínima da conta: o que aconteceu antes dela já está no
    saldo inicial e é pulado, para a rotina de 7 dias não dobrar o saldo.
    """
    if conta is None:
        raise ValueError("Informe a conta de destino dos movimentos.")

    relatorio = RelatorioImportacaoEfi(dry_run=dry_run)
    autor = usuario
    if autor is None and not dry_run:
        autor = usuario_tecnico()
    cache_categorias: dict[tuple[str, str], Categoria | None] = {}
    ids_vistos: set[str] = set()

    contexto = {
        "conta": conta,
        "autor": autor,
        "dry_run": dry_run,
        "relatorio": relatorio,
        "ids_vistos": ids_vistos,
        "cache_categorias": cache_categorias,
    }
    for bruta in recebidos:
        _importar_recebido(bruta, data_corte=data_corte, **contexto)
    for bruta in enviados:
        _importar_enviado(bruta, data_corte=data_corte, **contexto)
    return relatorio


def data_de_corte(texto=None):
    """Data mínima da importação (`EFI_DATA_CORTE`), ou None quando não há corte."""
    if texto is None:
        texto = os.getenv("EFI_DATA_CORTE", "")
    texto = _texto(texto)
    if not texto:
        return None
    try:
        return date.fromisoformat(texto)
    except ValueError as erro:
        raise ValueError(
            f"EFI_DATA_CORTE inválida: {texto!r} (use o formato AAAA-MM-DD)"
        ) from erro


def usuario_tecnico():
    """Usuário que assina os movimentos importados: sem senha utilizável e sem privilégio."""
    Usuario = get_user_model()
    usuario, criado = Usuario.objects.get_or_create(username=USUARIO_TECNICO)
    if criado:
        usuario.set_unusable_password()
        usuario.save(update_fields=["password"])
    return usuario


def _importar_recebido(bruta, data_corte=None, **contexto):
    relatorio = contexto["relatorio"]
    if not isinstance(bruta, dict):
        relatorio.erros.append(
            PixComErro("", "item da resposta não é um objeto JSON")
        )
        return

    id_pix = _texto(bruta.get("endToEndId"))
    if not id_pix:
        relatorio.erros.append(
            PixComErro("", "sem endToEndId; Pix recebido recusado")
        )
        return

    valor = _ler_valor_positivo(bruta.get("valor"))
    if valor is None:
        relatorio.erros.append(
            PixComErro(id_pix, f"valor inválido: {bruta.get('valor')!r}")
        )
        return

    data_movimento = _ler_data_hora(bruta.get("horario"))
    if data_movimento is None:
        relatorio.erros.append(
            PixComErro(id_pix, "horario ausente ou inválido")
        )
        return

    descricao = (
        _texto(bruta.get("infoPagador"))[:TAMANHO_MAXIMO_DESCRICAO]
        or "Pix recebido"
    )
    if _antes_do_corte(data_movimento, data_corte):
        relatorio.pulados.append(PixPulado(id_pix, _motivo_do_corte(data_corte)))
    else:
        _gravar(
            id_externo=id_pix,
            data_movimento=data_movimento,
            valor=valor,
            tipo=TipoValor.RECEITA,
            descricao=descricao,
            **contexto,
        )

    devolucoes = bruta.get("devolucoes")
    if devolucoes is None:
        return
    if not isinstance(devolucoes, list):
        relatorio.erros.append(
            PixComErro(id_pix, "devolucoes não é uma lista")
        )
        return
    for devolucao in devolucoes:
        _importar_devolucao(
            devolucao,
            id_pix,
            "Devolução de Pix",
            data_corte=data_corte,
            **contexto,
        )


def _importar_devolucao(
    bruta, id_pix_original, descricao_original, data_corte=None, **contexto
):
    relatorio = contexto["relatorio"]
    if not isinstance(bruta, dict):
        relatorio.erros.append(
            PixComErro(id_pix_original, "devolução não é um objeto JSON")
        )
        return

    id_devolucao = _texto(bruta.get("rtrId")) or _texto(bruta.get("id"))
    if not id_devolucao:
        relatorio.erros.append(
            PixComErro(id_pix_original, "devolução sem rtrId nem id")
        )
        return

    status = _texto(bruta.get("status")).upper()
    if status not in STATUS_DEVOLUCAO_LIQUIDADA:
        if status in STATUS_DEVOLUCAO_EM_ANDAMENTO:
            relatorio.pulados.append(
                PixPulado(
                    id_devolucao,
                    f"devolução com status {status}; entra quando liquidar",
                )
            )
        else:
            relatorio.erros.append(
                PixComErro(
                    id_devolucao,
                    f"status de devolução inesperado: {bruta.get('status')!r}",
                )
            )
        return

    horario = bruta.get("horario")
    liquidacao = horario.get("liquidacao") if isinstance(horario, dict) else None
    data_movimento = _ler_data_hora(liquidacao)
    if data_movimento is None:
        relatorio.erros.append(
            PixComErro(id_devolucao, "devolução sem horario.liquidacao válido")
        )
        return
    if _antes_do_corte(data_movimento, data_corte):
        relatorio.pulados.append(
            PixPulado(id_devolucao, _motivo_do_corte(data_corte))
        )
        return

    valor = _ler_valor_positivo(bruta.get("valor"))
    if valor is None:
        relatorio.erros.append(
            PixComErro(id_devolucao, f"valor inválido: {bruta.get('valor')!r}")
        )
        return

    # O nome do pagador do Pix original é o que aparece; a devolução fica como
    # despesa (o dinheiro voltou para quem pagou).
    _gravar(
        id_externo=id_devolucao,
        data_movimento=data_movimento,
        valor=valor,
        tipo=TipoValor.DESPESA,
        descricao=descricao_original[:TAMANHO_MAXIMO_DESCRICAO],
        **contexto,
    )


def _importar_enviado(bruta, data_corte=None, **contexto):
    relatorio = contexto["relatorio"]
    if not isinstance(bruta, dict):
        relatorio.erros.append(
            PixComErro("", "item da resposta não é um objeto JSON")
        )
        return

    id_pix = _texto(bruta.get("endToEndId"))
    if not id_pix:
        relatorio.erros.append(
            PixComErro("", "sem endToEndId; Pix enviado recusado")
        )
        return

    status = _texto(bruta.get("status")).upper()
    if status not in STATUS_ENVIO_QUE_ENTRA:
        if status in STATUS_ENVIO_EM_ANDAMENTO or status == "NAO_REALIZADO":
            relatorio.pulados.append(
                PixPulado(
                    id_pix,
                    f"status {status or '(vazio)'}; o dinheiro não saiu",
                )
            )
        else:
            relatorio.erros.append(
                PixComErro(
                    id_pix,
                    f"status inesperado: {bruta.get('status')!r} "
                    "(esperado REALIZADO, NAO_REALIZADO ou EM_PROCESSAMENTO)",
                )
            )
        return

    horario = bruta.get("horario")
    liquidacao = horario.get("liquidacao") if isinstance(horario, dict) else None
    data_movimento = _ler_data_hora(liquidacao)
    if data_movimento is None:
        relatorio.erros.append(
            PixComErro(id_pix, "horario.liquidacao ausente ou inválido")
        )
        return
    if _antes_do_corte(data_movimento, data_corte):
        relatorio.pulados.append(PixPulado(id_pix, _motivo_do_corte(data_corte)))
        return

    valor = _ler_valor_positivo(bruta.get("valor"))
    if valor is None:
        relatorio.erros.append(
            PixComErro(id_pix, f"valor inválido: {bruta.get('valor')!r}")
        )
        return

    descricao = _nome_do_favorecido(bruta.get("favorecido")) or "Pix enviado"
    _gravar(
        id_externo=id_pix,
        data_movimento=data_movimento,
        valor=valor,
        tipo=TipoValor.DESPESA,
        descricao=descricao,
        **contexto,
    )


def _gravar(
    *,
    id_externo,
    data_movimento,
    valor,
    tipo,
    descricao,
    conta,
    autor,
    dry_run,
    relatorio,
    ids_vistos,
    cache_categorias,
):
    """Grava um movimento, pulando duplicata do payload e do banco."""
    if id_externo in ids_vistos:
        relatorio.pulados.append(
            PixPulado(id_externo, "duplicata no próprio payload")
        )
        return
    ids_vistos.add(id_externo)

    existente = Movimento.objects.filter(
        conta=conta, id_externo=id_externo
    ).exists()
    if existente:
        relatorio.pulados.append(
            PixPulado(id_externo, "já importado nesta conta")
        )
        return

    if dry_run:
        relatorio.criados.append(id_externo)
        return

    categoria = _garantir_categoria(cache_categorias, tipo, descricao)

    # A busca acima já descarta o caso comum; o `atomic` existe para uma corrida
    # entre a checagem e a gravação não derrubar a importação inteira.
    try:
        with transaction.atomic():
            Movimento.objects.create(
                data=data_movimento,
                valor=valor,
                tipo=tipo,
                conta=conta,
                categoria=categoria,
                descricao=descricao,
                origem=Movimento.Origem.EFI,
                criado_por=autor,
                id_externo=id_externo,
            )
    except IntegrityError:
        relatorio.pulados.append(
            PixPulado(id_externo, "já importado nesta conta")
        )
        return

    relatorio.criados.append(id_externo)


def _escolher_categoria(descricao, tipo, cache):
    """Nome e `entra_no_gasto` da categoria do movimento.

    Recebido usa a categoria "Pix recebido(s)" quando ela existe (criada pelo
    dono), porque a API não manda o pagador. Depois valem as regras por
    descrição e, por fim, `Não categorizado`.
    """
    if tipo == TipoValor.RECEITA:
        pix_recebido = _categoria_pix_recebido(cache)
        if pix_recebido is not None:
            return pix_recebido.nome, pix_recebido.entra_no_gasto

    descricao_normalizada = _normalizar_texto(descricao)
    for palavras, nome, entra_no_gasto in REGRAS_DESCRICAO:
        if any(palavra in descricao_normalizada for palavra in palavras):
            if _categoria_existente(cache, nome, tipo) is not None:
                return nome, entra_no_gasto
    return CATEGORIA_PADRAO, True


def _categoria_pix_recebido(cache):
    """Categoria ativa de receita cujo nome começa com "Pix recebid", ou None.

    Aceita "Pix recebido" e "Pix recebidos": o dono escolhe o nome, o importador
    só procura. Sem ela, o movimento cai nas regras por descrição.
    """
    chave = ("__pix_recebido__", TipoValor.RECEITA)
    if chave not in cache:
        cache[chave] = (
            Categoria.objects.filter(
                tipo=TipoValor.RECEITA,
                ativa=True,
                nome__istartswith="Pix recebid",
            )
            .order_by("nome")
            .first()
        )
    return cache[chave]


def _categoria_existente(cache, nome, tipo):
    chave = (nome, tipo)
    if chave not in cache:
        cache[chave] = Categoria.objects.filter(nome=nome, tipo=tipo).first()
    return cache[chave]


def _garantir_categoria(cache, tipo, descricao):
    nome, entra_no_gasto = _escolher_categoria(descricao, tipo, cache)
    chave = (nome, tipo)
    if chave not in cache or cache[chave] is None:
        categoria, _ = Categoria.objects.get_or_create(
            nome=nome, tipo=tipo, defaults={"entra_no_gasto": entra_no_gasto}
        )
        cache[chave] = categoria
    return cache[chave]


def _antes_do_corte(data_movimento, data_corte):
    return data_corte is not None and data_movimento < data_corte


def _motivo_do_corte(data_corte):
    return f"anterior ao corte ({data_corte:%d/%m/%Y})"


def _normalizar_texto(texto):
    decomposto = unicodedata.normalize("NFKD", texto)
    return "".join(
        caractere for caractere in decomposto if not unicodedata.combining(caractere)
    ).casefold()


def _texto(valor) -> str:
    if valor is None:
        return ""
    return str(valor).strip()


def _nome_do_favorecido(favorecido) -> str:
    """Nome do favorecido: `identificacao.nome` e, na falta, `contaBanco.nome`."""
    if not isinstance(favorecido, dict):
        return ""
    identificacao = favorecido.get("identificacao")
    if isinstance(identificacao, dict) and _texto(identificacao.get("nome")):
        return _texto(identificacao.get("nome"))[:TAMANHO_MAXIMO_DESCRICAO]
    conta_banco = favorecido.get("contaBanco")
    if isinstance(conta_banco, dict) and _texto(conta_banco.get("nome")):
        return _texto(conta_banco.get("nome"))[:TAMANHO_MAXIMO_DESCRICAO]
    return ""


def _ler_data_hora(bruto) -> date | None:
    """ISO 8601 em UTC (`2026-11-26T14:20:41.425Z`) vira data no fuso de São Paulo."""
    texto = _texto(bruto)
    if not texto:
        return None
    try:
        momento = datetime.fromisoformat(texto)
    except ValueError:
        return None
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    return momento.astimezone(FUSO_LOCAL).date()


def _ler_valor_positivo(bruto) -> Decimal | None:
    """Valor positivo com 2 casas, ou None quando não é um valor válido."""
    if bruto is None or isinstance(bruto, bool):
        return None
    if isinstance(bruto, (int, float)):
        bruto = str(bruto)
    texto = str(bruto).strip()
    if not texto:
        return None
    try:
        valor = Decimal(texto)
    except InvalidOperation:
        return None
    if not valor.is_finite():
        return None
    valor = abs(valor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if valor <= 0:
        return None
    return valor
