"""Histórico da rotina diária: calendário do mês e detalhe do dia (2026-11-27).

Decisão do dono em 2026-11-27: a aba Rotina ganha um calendário mensal com
quatro níveis de cor — nenhuma, parcial, maioria e todas — e o dia tocado abre
a lista de tarefas daquele dia. O dia conta só as tarefas que já existiam nele,
pelo `criada_em` no fuso local; o futuro não recebe cor. O histórico sai de
`ConclusaoTarefa`, que já guarda uma linha por dia desde 2026-11-22.

Decisão do dono em 2026-11-29: cada tarefa escolhe os dias da semana em que
vale. Dia fora da tarefa não entra no total do dia (fica neutro, não vermelho)
nem no detalhe. O dia de hoje da lista também filtra pelos dias da tarefa.

Limite conhecido: excluir uma tarefa, ou mudar os dias dela, recalcula o
calendário dos dias passados, porque não há retrato congelado do dia. O
histórico é sempre lido com a configuração atual da tarefa.
"""

import calendar
from dataclasses import dataclass
from datetime import date

from django.contrib.auth import get_user_model
from django.db.models import F
from django.utils import timezone

from .importacao_pluggy import USUARIO_TECNICO as USUARIO_TECNICO_PLUGGY
from .models import ConclusaoTarefa, Tarefa

# Usernames que assinam importação e nunca são pessoas. O "Efí" e o "Inter"
# são históricos (movimentos importados antes do retorno à Pluggy em 2026-12-08);
# o "Pluggy" é o atual.
USUARIOS_TECNICOS = {USUARIO_TECNICO_PLUGGY, "Efí", "Inter"}

NENHUMA = 0
PARCIAL = 1
MAIORIA = 2
TODAS = 3


@dataclass
class DiaDaRotina:
    """Um dia do calendário: o quanto foi cumprido e a cor correspondente.

    `nivel` é None quando não há o que medir (dia futuro ou sem tarefas). O
    `link` e o `selecionado` são preenchidos pela view, que conhece as URLs e
    o perfil que está sendo visto.
    """

    data: date
    total: int
    concluidas: int
    nivel: int | None
    futuro: bool
    hoje: bool
    link: str = ""
    selecionado: bool = False

    @property
    def rotulo(self) -> str:
        """Texto do dia para leitor de tela; a cor nunca é o único sinal."""
        if self.futuro:
            return f"Dia {self.data.day}, ainda por vir"
        if not self.total:
            return f"Dia {self.data.day}, sem tarefas"
        plural = "tarefa concluída" if self.total == 1 else "tarefas concluídas"
        return (
            f"Dia {self.data.day}: {self.concluidas} de {self.total} {plural}"
        )


@dataclass(frozen=True)
class ItemDoDia:
    tarefa: Tarefa
    concluida: bool


@dataclass(frozen=True)
class DetalheDoDia:
    data: date
    itens: tuple[ItemDoDia, ...]

    @property
    def total(self) -> int:
        return len(self.itens)

    @property
    def concluidas(self) -> int:
        return sum(1 for item in self.itens if item.concluida)


def perfis_reais():
    """Pessoas que entram no app, na ordem do seletor de perfis.

    O usuário técnico das importações (Efí, Pluggy e o antigo Inter) só assina
    o lançamento e nunca faz login, então fica fora pelo username. O critério
    não pode ser a senha: a conta real da Kethlen foi criada ativa e ainda está
    sem senha (P3-9), e precisa aparecer para o dono gerenciar a rotina dela.
    """
    Usuario = get_user_model()
    return list(
        Usuario.objects.filter(is_active=True)
        .exclude(username__in=USUARIOS_TECNICOS)
        .order_by("first_name", "username")
    )


def _data_local(momento) -> date:
    """Data no fuso do app (o `criada_em` é gravado em UTC com USE_TZ)."""
    return timezone.localtime(momento).date()


def _nivel(concluidas: int, total: int) -> int | None:
    """Quatro faixas: nada, até metade, de metade a quase tudo, tudo."""
    if total == 0:
        return None
    if concluidas == 0:
        return NENHUMA
    if concluidas >= total:
        return TODAS
    if concluidas * 2 >= total:
        return MAIORIA
    return PARCIAL


def conclusoes_do_mes(dono, mes: date) -> dict[date, set[int]]:
    """Mapa `data -> {tarefa_id}` das conclusões de um perfil no mês."""
    mes = mes.replace(day=1)
    ultimo_dia = date(
        mes.year, mes.month, calendar.monthrange(mes.year, mes.month)[1]
    )
    conclusoes: dict[date, set[int]] = {}
    for data, tarefa_id in ConclusaoTarefa.objects.filter(
        tarefa__dono=dono, data__range=(mes, ultimo_dia)
    ).values_list("data", "tarefa_id"):
        conclusoes.setdefault(data, set()).add(tarefa_id)
    return conclusoes


def calendario_do_mes(
    dono, mes: date, tarefas=None, conclusoes: dict[date, set[int]] | None = None
) -> list[list[DiaDaRotina | None]]:
    """Semanas do mês (domingo a sábado) com o cumprimento de cada dia.

    Só entram no total de um dia as tarefas do perfil criadas até aquele dia e
    que valem no dia da semana dele. Conclusão de tarefa de outro perfil nunca
    entra (G9). Quando `tarefas` ou `conclusoes` já foram carregadas pela view,
    reaproveita sem consultar o banco de novo.
    """
    mes = mes.replace(day=1)
    hoje = timezone.localdate()

    if tarefas is not None:
        criacoes = [
            (tarefa.id, _data_local(tarefa.criada_em), tarefa.dias_semana)
            for tarefa in tarefas
        ]
    else:
        criacoes = [
            (tarefa_id, _data_local(momento), dias_semana)
            for tarefa_id, momento, dias_semana in Tarefa.objects.filter(
                dono=dono
            ).values_list("id", "criada_em", "dias_semana")
        ]

    if conclusoes is None:
        conclusoes = conclusoes_do_mes(dono, mes)

    semanas = []
    for semana in calendar.Calendar(firstweekday=6).monthdatescalendar(
        mes.year, mes.month
    ):
        linha = []
        for dia in semana:
            if dia.month != mes.month:
                linha.append(None)
                continue
            if dia > hoje:
                linha.append(
                    DiaDaRotina(dia, 0, 0, None, futuro=True, hoje=False)
                )
                continue
            tarefas_do_dia = {
                tarefa_id
                for tarefa_id, criada_em, dias_semana in criacoes
                if criada_em <= dia and str(dia.weekday()) in dias_semana
            }
            total = len(tarefas_do_dia)
            concluidas = len(conclusoes.get(dia, set()) & tarefas_do_dia)
            linha.append(
                DiaDaRotina(
                    data=dia,
                    total=total,
                    concluidas=concluidas,
                    nivel=_nivel(concluidas, total),
                    futuro=False,
                    hoje=dia == hoje,
                )
            )
        semanas.append(linha)
    return semanas


def detalhe_do_dia(dono, dia: date, tarefas=None) -> DetalheDoDia:
    """Tarefas que existiam e valiam no dia, concluídas ou em aberto."""
    origem_tarefas = (
        tarefas
        if tarefas is not None
        else Tarefa.objects.filter(dono=dono).order_by(
            F("horario").asc(nulls_last=True), "id"
        )
    )
    tarefas_do_dia = [
        tarefa
        for tarefa in origem_tarefas
        if _data_local(tarefa.criada_em) <= dia and tarefa.acontece_em(dia)
    ]
    concluidas = set(
        ConclusaoTarefa.objects.filter(tarefa__dono=dono, data=dia).values_list(
            "tarefa_id", flat=True
        )
    )
    return DetalheDoDia(
        data=dia,
        itens=tuple(
            ItemDoDia(tarefa=tarefa, concluida=tarefa.pk in concluidas)
            for tarefa in tarefas_do_dia
        ),
    )
