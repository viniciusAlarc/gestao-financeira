"""Dias da semana da tarefa da rotina (2026-11-29).

A tarefa escolhe em que dias vale; fora deles não é pendência na lista de hoje
e o dia fica neutro no calendário, sem vermelho. Dado inventado; nenhum banco
real é aberto.
"""

from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import ConclusaoTarefa, Tarefa

SENHA = "senha-de-teste-dias"
SEGUNDA, TERCA, QUARTA, QUINTA, SEXTA, SABADO, DOMINGO = range(7)
DIAS_UTEIS = "01234"


class BaseDias(TestCase):
    def setUp(self):
        Usuario = get_user_model()
        self.vinicius = Usuario.objects.create_user(
            username="vinicius", password=SENHA, first_name="Vinícius"
        )
        self.esposa = Usuario.objects.create_user(
            username="esposa", password=SENHA, first_name="Ana"
        )
        self.client.login(username="vinicius", password=SENHA)
        self.hoje = timezone.localdate()

    @property
    def mes_passado(self):
        """Mês inteiro no passado, para os dias nunca serem futuro."""
        return (self.hoje.replace(day=1) - timedelta(days=1)).replace(day=1)

    def _momento(self, dia):
        return timezone.make_aware(
            datetime.combine(dia, time(9, 0)), timezone.get_current_timezone()
        )

    def criar_tarefa(self, titulo, dias="0123456", criada_em=None, dono=None):
        tarefa = Tarefa.objects.create(
            dono=dono or self.vinicius, titulo=titulo, dias_semana=dias
        )
        if criada_em is not None:
            # auto_now_add prende em hoje; o update é o jeito de recuar.
            Tarefa.objects.filter(pk=tarefa.pk).update(
                criada_em=self._momento(criada_em)
            )
            tarefa.refresh_from_db()
        return tarefa

    def dia_com(self, weekday, mes=None):
        """Primeiro dia com aquele dia da semana no mês (padrão: mês passado)."""
        dia = (mes or self.mes_passado).replace(day=1)
        while dia.weekday() != weekday:
            dia += timedelta(days=1)
        return dia

    def dia_do_contexto(self, resposta, data):
        for semana in resposta.context["semanas"]:
            for dia in semana:
                if dia is not None and dia.data == data:
                    return dia
        self.fail(f"{data} não apareceu no calendário")

    def url_rotina(self, perfil=None, mes=None, dia=None):
        parametros = []
        if perfil is not None:
            parametros.append(f"perfil={perfil.pk}")
        if mes is not None:
            parametros.append(f"mes={mes:%Y-%m}")
        if dia is not None:
            parametros.append(f"dia={dia:%Y-%m-%d}")
        url = reverse("financas:rotina")
        return f"{url}?{'&'.join(parametros)}" if parametros else url


class ModeloTarefaTests(BaseDias):
    def test_default_vale_todos_os_dias(self):
        tarefa = Tarefa.objects.create(dono=self.vinicius, titulo="Tomar água")
        self.assertEqual(tarefa.dias_semana, "0123456")
        for deslocamento in range(7):
            dia = self.hoje + timedelta(days=deslocamento)
            self.assertTrue(tarefa.acontece_em(dia))

    def test_dias_uteis_nao_valem_no_fim_de_semana(self):
        tarefa = self.criar_tarefa("Academia", dias=DIAS_UTEIS)
        self.assertTrue(tarefa.acontece_em(self.dia_com(SEGUNDA)))
        self.assertTrue(tarefa.acontece_em(self.dia_com(SEXTA)))
        self.assertFalse(tarefa.acontece_em(self.dia_com(SABADO)))
        self.assertFalse(tarefa.acontece_em(self.dia_com(DOMINGO)))

    def test_dias_rotulo_em_texto(self):
        uteis = self.criar_tarefa("Academia", dias="135")
        todos = self.criar_tarefa("Água", dias="0123456")
        self.assertEqual(uteis.dias_rotulo, "Ter, Qui, Sáb")
        self.assertEqual(todos.dias_rotulo, "Todos os dias")

    def test_tarefa_sem_dia_falha_na_validacao(self):
        tarefa = Tarefa(dono=self.vinicius, titulo="Sem dia", dias_semana="")
        with self.assertRaises(ValidationError):
            tarefa.full_clean()

    def test_dia_fora_da_semana_falha_na_validacao(self):
        tarefa = Tarefa(dono=self.vinicius, titulo="Errada", dias_semana="09")
        with self.assertRaises(ValidationError):
            tarefa.full_clean()


class FormularioTarefaTests(BaseDias):
    def test_criar_com_dias_escolhidos_normaliza_a_ordem(self):
        resposta = self.client.post(
            reverse("financas:rotina"),
            {"titulo": "Academia", "dias_semana": ["5", "1", "3"]},
        )
        self.assertRedirects(resposta, reverse("financas:rotina"))
        tarefa = Tarefa.objects.get(titulo="Academia")
        self.assertEqual(tarefa.dias_semana, "135")

    def test_sem_dia_nao_cria(self):
        resposta = self.client.post(
            reverse("financas:rotina"), {"titulo": "Sem dia"}
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("dias_semana", resposta.context["form"].errors)
        self.assertFalse(Tarefa.objects.filter(titulo="Sem dia").exists())

    def test_dia_fora_da_semana_nao_cria(self):
        resposta = self.client.post(
            reverse("financas:rotina"),
            {"titulo": "Errada", "dias_semana": ["9"]},
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("dias_semana", resposta.context["form"].errors)
        self.assertFalse(Tarefa.objects.filter(titulo="Errada").exists())

    def test_edicao_pre_seleciona_os_dias(self):
        tarefa = self.criar_tarefa("Academia", dias="135")
        resposta = self.client.get(
            reverse("financas:editar_tarefa", args=[tarefa.pk])
        )
        self.assertEqual(
            resposta.context["form"].initial["dias_semana"], ["1", "3", "5"]
        )
        corpo = resposta.content.decode()
        self.assertRegex(corpo, r'value="1"[^>]*checked')
        self.assertNotRegex(corpo, r'value="2"[^>]*checked')

    def test_editar_altera_os_dias(self):
        tarefa = self.criar_tarefa("Academia", dias="0123456")
        resposta = self.client.post(
            reverse("financas:editar_tarefa", args=[tarefa.pk]),
            {"titulo": "Academia", "dias_semana": ["6", "5"]},
        )
        self.assertRedirects(resposta, reverse("financas:rotina"))
        tarefa.refresh_from_db()
        self.assertEqual(tarefa.dias_semana, "56")


class ListaDeHojeTests(BaseDias):
    def test_lista_do_dia_separa_as_tarefas_de_outros_dias(self):
        hoje = str(self.hoje.weekday())
        amanha = str((self.hoje.weekday() + 1) % 7)
        self.criar_tarefa("Vale hoje", dias=hoje)
        self.criar_tarefa("Não vale hoje", dias=amanha)

        resposta = self.client.get(self.url_rotina())
        self.assertEqual(
            [tarefa.titulo for tarefa in resposta.context["tarefas"]],
            ["Vale hoje"],
        )
        self.assertEqual(
            [
                tarefa.titulo
                for tarefa in resposta.context["outras_tarefas"]
            ],
            ["Não vale hoje"],
        )
        self.assertEqual(resposta.context["total"], 1)
        self.assertContains(resposta, "Vale hoje")
        self.assertContains(resposta, "Outro dia (1)")
        self.assertContains(resposta, "Não vale hoje")

    def test_resumo_conta_so_as_de_hoje(self):
        hoje = str(self.hoje.weekday())
        amanha = str((self.hoje.weekday() + 1) % 7)
        tarefa = self.criar_tarefa("Vale hoje", dias=hoje)
        ConclusaoTarefa.objects.create(tarefa=tarefa, data=self.hoje)
        self.criar_tarefa("Não vale hoje", dias=amanha)

        resposta = self.client.get(self.url_rotina())
        self.assertContains(
            resposta, "1 de 1</strong> concluída", html=False
        )

    def test_mensagem_quando_nao_ha_tarefa_para_hoje(self):
        amanha = str((self.hoje.weekday() + 1) % 7)
        self.criar_tarefa("Só amanhã", dias=amanha)
        resposta = self.client.get(self.url_rotina())
        self.assertEqual(resposta.context["total"], 0)
        self.assertTrue(resposta.context["tem_tarefas"])
        self.assertContains(resposta, "Nenhuma tarefa para hoje")

    def test_sem_tarefa_cadastrada_mantem_mensagem_de_vazio(self):
        resposta = self.client.get(self.url_rotina())
        self.assertFalse(resposta.context["tem_tarefas"])
        self.assertContains(resposta, "Nenhuma tarefa ainda")

    def test_lista_do_outro_perfil_tambem_separa_os_dias(self):
        hoje = str(self.hoje.weekday())
        amanha = str((self.hoje.weekday() + 1) % 7)
        self.criar_tarefa("Dela hoje", dias=hoje, dono=self.esposa)
        self.criar_tarefa("Dela amanhã", dias=amanha, dono=self.esposa)

        resposta = self.client.get(self.url_rotina(perfil=self.esposa))
        self.assertEqual(
            [tarefa.titulo for tarefa in resposta.context["tarefas"]],
            ["Dela hoje"],
        )
        self.assertEqual(
            [
                tarefa.titulo
                for tarefa in resposta.context["outras_tarefas"]
            ],
            ["Dela amanhã"],
        )
        self.assertContains(resposta, "Dela hoje")
        self.assertContains(resposta, "Dela amanhã")

    def test_outros_dias_mostra_os_dias_e_o_link_de_editar(self):
        amanha = (self.hoje.weekday() + 1) % 7
        tarefa = self.criar_tarefa("Só amanhã", dias=str(amanha))
        resposta = self.client.get(self.url_rotina())
        self.assertContains(resposta, tarefa.dias_rotulo)
        self.assertContains(
            resposta,
            reverse("financas:editar_tarefa", args=[tarefa.pk]),
        )

    def test_outros_dias_nao_aparece_quando_todas_as_tarefas_sao_de_hoje(self):
        self.criar_tarefa("Hoje", dias=str(self.hoje.weekday()))
        resposta = self.client.get(self.url_rotina())
        self.assertNotContains(resposta, "Outros dias")
        self.assertNotContains(resposta, "Outro dia")

    def test_outros_dias_do_perfil_do_outro_tem_editar(self):
        amanha = (self.hoje.weekday() + 1) % 7
        tarefa = self.criar_tarefa(
            "Dela amanhã", dias=str(amanha), dono=self.esposa
        )
        resposta = self.client.get(self.url_rotina(perfil=self.esposa))
        self.assertContains(resposta, "Dela amanhã")
        self.assertContains(
            resposta,
            reverse("financas:editar_tarefa", args=[tarefa.pk]),
        )


class CalendarioDosDiasTests(BaseDias):
    def test_dia_fora_da_tarefa_fica_sem_tarefa_e_sem_link(self):
        segunda = self.dia_com(SEGUNDA)
        sabado = self.dia_com(SABADO)
        self.criar_tarefa(
            "Dias úteis",
            dias=DIAS_UTEIS,
            criada_em=self.mes_passado - timedelta(days=1),
        )

        resposta = self.client.get(self.url_rotina(mes=self.mes_passado))
        dia_segunda = self.dia_do_contexto(resposta, segunda)
        dia_sabado = self.dia_do_contexto(resposta, sabado)

        self.assertEqual(dia_segunda.total, 1)
        self.assertIsNotNone(dia_segunda.nivel)
        self.assertTrue(dia_segunda.link)
        self.assertEqual(dia_sabado.total, 0)
        self.assertIsNone(dia_sabado.nivel)
        self.assertEqual(dia_sabado.link, "")

    def test_domingo_tambem_fica_sem_tarefa(self):
        domingo = self.dia_com(DOMINGO)
        self.criar_tarefa(
            "Dias úteis",
            dias=DIAS_UTEIS,
            criada_em=self.mes_passado - timedelta(days=1),
        )
        resposta = self.client.get(self.url_rotina(mes=self.mes_passado))
        dia = self.dia_do_contexto(resposta, domingo)
        self.assertEqual(dia.total, 0)
        self.assertIsNone(dia.nivel)

    def test_detalhe_do_sabado_nao_lista_a_tarefa(self):
        sabado = self.dia_com(SABADO)
        self.criar_tarefa(
            "Dias úteis",
            dias=DIAS_UTEIS,
            criada_em=self.mes_passado - timedelta(days=1),
        )
        resposta = self.client.get(self.url_rotina(dia=sabado))
        self.assertEqual(resposta.context["dia_selecionado"], sabado)
        self.assertEqual(resposta.context["total"], 0)
        self.assertEqual(resposta.context["tarefas"], [])

    def test_detalhe_da_segunda_lista_a_tarefa(self):
        segunda = self.dia_com(SEGUNDA)
        self.criar_tarefa(
            "Dias úteis",
            dias=DIAS_UTEIS,
            criada_em=self.mes_passado - timedelta(days=1),
        )
        resposta = self.client.get(self.url_rotina(dia=segunda))
        self.assertEqual(resposta.context["dia_selecionado"], segunda)
        self.assertEqual(
            [tarefa.titulo for tarefa in resposta.context["tarefas"]],
            ["Dias úteis"],
        )

    def test_tarefa_de_todos_os_dias_aparece_no_fim_de_semana(self):
        sabado = self.dia_com(SABADO)
        self.criar_tarefa(
            "Todos os dias",
            dias="0123456",
            criada_em=self.mes_passado - timedelta(days=1),
        )
        resposta = self.client.get(self.url_rotina(mes=self.mes_passado))
        dia = self.dia_do_contexto(resposta, sabado)
        self.assertEqual(dia.total, 1)
        self.assertIsNotNone(dia.nivel)

    def test_calendario_do_outro_perfil_respeita_os_dias_dele(self):
        segunda = self.dia_com(SEGUNDA)
        sabado = self.dia_com(SABADO)
        self.criar_tarefa(
            "Dela nos dias úteis",
            dias=DIAS_UTEIS,
            criada_em=self.mes_passado - timedelta(days=1),
            dono=self.esposa,
        )
        resposta = self.client.get(
            self.url_rotina(perfil=self.esposa, mes=self.mes_passado)
        )
        self.assertEqual(self.dia_do_contexto(resposta, segunda).total, 1)
        self.assertEqual(self.dia_do_contexto(resposta, sabado).total, 0)
