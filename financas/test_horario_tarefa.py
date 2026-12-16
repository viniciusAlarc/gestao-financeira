"""Horário opcional nas tarefas da rotina (2026-12-08).

O horário é opcional, ordena tarefas com horário primeiro (cronológico) e as
sem horário no final por ordem de criação, e destaca na lista de hoje quando o
horário local já passou sem conclusão. Dado inventado; nenhum banco real é aberto.
"""

from datetime import datetime, time, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import ConclusaoTarefa, Tarefa

SENHA = "senha-de-teste-horario"


class BaseHorario(TestCase):
    def setUp(self):
        Usuario = get_user_model()
        self.vinicius = Usuario.objects.create_user(
            username="vinicius", password=SENHA, first_name="Vinícius"
        )
        self.client.login(username="vinicius", password=SENHA)
        self.hoje = timezone.localdate()

    @property
    def mes_passado(self):
        return (self.hoje.replace(day=1) - timedelta(days=1)).replace(day=1)

    def _momento(self, dia, hora=time(10, 0)):
        return timezone.make_aware(
            datetime.combine(dia, hora), timezone.get_current_timezone()
        )

    def criar_tarefa(self, titulo, horario=None, dias="0123456", criada_em=None):
        tarefa = Tarefa.objects.create(
            dono=self.vinicius,
            titulo=titulo,
            horario=horario,
            dias_semana=dias,
        )
        if criada_em is not None:
            Tarefa.objects.filter(pk=tarefa.pk).update(
                criada_em=self._momento(criada_em)
            )
            tarefa.refresh_from_db()
        return tarefa

    def url_rotina(self, dia=None):
        url = reverse("financas:rotina")
        if dia is not None:
            return f"{url}?dia={dia:%Y-%m-%d}"
        return url


class FormularioHorarioTests(BaseHorario):
    def test_criar_tarefa_sem_horario(self):
        resposta = self.client.post(
            reverse("financas:rotina"),
            {"titulo": "Tomar água", "dias_semana": ["0", "1", "2"]},
        )
        self.assertRedirects(resposta, reverse("financas:rotina"))
        tarefa = Tarefa.objects.get(titulo="Tomar água")
        self.assertIsNone(tarefa.horario)

    def test_criar_tarefa_com_horario_e_exibir_na_lista(self):
        resposta = self.client.post(
            reverse("financas:rotina"),
            {
                "titulo": "Tomar café",
                "horario": "08:30",
                "dias_semana": ["0", "1", "2", "3", "4", "5", "6"],
            },
        )
        self.assertRedirects(resposta, reverse("financas:rotina"))
        tarefa = Tarefa.objects.get(titulo="Tomar café")
        self.assertEqual(tarefa.horario, time(8, 30))

        pagina = self.client.get(reverse("financas:rotina"))
        self.assertContains(pagina, "08:30")

    def test_horario_invalido_nao_cria_tarefa(self):
        resposta = self.client.post(
            reverse("financas:rotina"),
            {
                "titulo": "Errada",
                "horario": "25:99",
                "dias_semana": ["0", "1"],
            },
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("horario", resposta.context["form"].errors)
        self.assertFalse(Tarefa.objects.filter(titulo="Errada").exists())

    def test_editar_pre_preenche_formato_hh_mm_e_permite_alterar_ou_limpar(self):
        tarefa = self.criar_tarefa("Meditar", horario=time(8, 30))

        get_resp = self.client.get(
            reverse("financas:editar_tarefa", args=[tarefa.pk])
        )
        self.assertContains(get_resp, 'value="08:30"')
        self.assertNotContains(get_resp, 'value="08:30:00"')

        # Alterar horário
        post_alterar = self.client.post(
            reverse("financas:editar_tarefa", args=[tarefa.pk]),
            {
                "titulo": "Meditar",
                "horario": "19:15",
                "dias_semana": ["0", "1", "2", "3", "4", "5", "6"],
            },
        )
        self.assertRedirects(post_alterar, reverse("financas:rotina"))
        tarefa.refresh_from_db()
        self.assertEqual(tarefa.horario, time(19, 15))

        # Remover horário (deixar opcional em branco)
        post_limpar = self.client.post(
            reverse("financas:editar_tarefa", args=[tarefa.pk]),
            {
                "titulo": "Meditar",
                "horario": "",
                "dias_semana": ["0", "1", "2", "3", "4", "5", "6"],
            },
        )
        self.assertRedirects(post_limpar, reverse("financas:rotina"))
        tarefa.refresh_from_db()
        self.assertIsNone(tarefa.horario)


class OrdenacaoHorarioTests(BaseHorario):
    def test_lista_de_hoje_ordena_por_horario_primeiro_e_sem_horario_no_fim(self):
        self.criar_tarefa("Sem hora 1", horario=None)
        self.criar_tarefa("Noite", horario=time(19, 0))
        self.criar_tarefa("Sem hora 2", horario=None)
        self.criar_tarefa("Manhã cedo", horario=time(7, 0))
        self.criar_tarefa("Manhã", horario=time(8, 30))

        resposta = self.client.get(self.url_rotina())
        titulos = [t.titulo for t in resposta.context["tarefas"]]
        self.assertEqual(
            titulos,
            ["Manhã cedo", "Manhã", "Noite", "Sem hora 1", "Sem hora 2"],
        )

    def test_outros_dias_ordena_e_exibe_horario(self):
        amanha = str((self.hoje.weekday() + 1) % 7)
        self.criar_tarefa("Outro sem hora", horario=None, dias=amanha)
        self.criar_tarefa("Outro tarde", horario=time(16, 0), dias=amanha)
        self.criar_tarefa("Outro manhã", horario=time(8, 30), dias=amanha)

        resposta = self.client.get(self.url_rotina())
        titulos = [t.titulo for t in resposta.context["outras_tarefas"]]
        self.assertEqual(
            titulos,
            ["Outro manhã", "Outro tarde", "Outro sem hora"],
        )
        self.assertContains(resposta, "08:30 ·")
        self.assertContains(resposta, "16:00 ·")

    def test_detalhe_do_dia_ordena_e_exibe_horario(self):
        ontem = self.hoje - timedelta(days=1)
        self.criar_tarefa("Ontem sem hora", horario=None, criada_em=ontem)
        self.criar_tarefa("Ontem noite", horario=time(20, 0), criada_em=ontem)
        self.criar_tarefa("Ontem manhã", horario=time(7, 30), criada_em=ontem)

        resposta = self.client.get(self.url_rotina(dia=ontem))
        self.assertEqual(resposta.context["dia_selecionado"], ontem)
        self.assertEqual(
            [tarefa.titulo for tarefa in resposta.context["tarefas"]],
            ["Ontem manhã", "Ontem noite", "Ontem sem hora"],
        )
        self.assertContains(resposta, "07:30")
        self.assertContains(resposta, "20:00")
        # Em dia anterior não exibe o destaque de atraso do dia atual.
        self.assertNotContains(resposta, "tarefa-atrasada")


class DestaqueAtrasoTests(BaseHorario):
    def test_destaca_apenas_tarefas_com_horario_passado_em_aberto(self):
        atrasada = self.criar_tarefa("Acordar", horario=time(8, 0))
        concluida = self.criar_tarefa("Tomar remédio", horario=time(8, 30))
        ConclusaoTarefa.objects.create(tarefa=concluida, data=self.hoje)
        futura = self.criar_tarefa("Ler livro", horario=time(14, 0))
        sem_hora = self.criar_tarefa("Organizar mesa", horario=None)

        agora_falso = self._momento(self.hoje, time(10, 0))
        with patch("financas.views.timezone.localtime", return_value=agora_falso):
            resposta = self.client.get(self.url_rotina())

        por_titulo = {t.titulo: t for t in resposta.context["tarefas"]}
        self.assertTrue(por_titulo[atrasada.titulo].atrasada_hoje)
        self.assertFalse(por_titulo[concluida.titulo].atrasada_hoje)
        self.assertFalse(por_titulo[futura.titulo].atrasada_hoje)
        self.assertFalse(por_titulo[sem_hora.titulo].atrasada_hoje)

        corpo = resposta.content.decode()
        self.assertIn("tarefa-atrasada", corpo)
        self.assertEqual(corpo.count("Atrasada"), 1)
