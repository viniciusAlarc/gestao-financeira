import os
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.utils import timezone

from .models import ConclusaoTarefa, Tarefa


class RotinaMuseTests(TestCase):
    url = "/api/muse/routine/"

    def setUp(self):
        self.hoje = timezone.localdate()
        self.dono = get_user_model().objects.create_user("perfil")
        outro = get_user_model().objects.create_user("outro")
        self.a = Tarefa.objects.create(dono=self.dono, titulo="Ler")
        self.b = Tarefa.objects.create(dono=self.dono, titulo="Andar")
        self.outra = Tarefa.objects.create(dono=outro, titulo="Outra")
        ambiente = patch.dict(os.environ, MUSE_ROUTINE_TOKEN="teste-rotina",
                              MUSE_ROUTINE_USER_ID=str(self.dono.pk), MUSE_TOKEN="teste-leitura")
        ambiente.start()
        self.addCleanup(ambiente.stop)
        self.client = Client(enforce_csrf_checks=True, HTTP_AUTHORIZATION="Bearer teste-rotina")

    def concluir(self, ids, dia=None):
        return self.client.post(self.url, {"task_ids": ids, "date": str(dia or self.hoje)},
                                content_type="application/json")

    def test_consulta_e_conclusao_repetida(self):
        ids = [self.a.pk, self.b.pk]
        resposta = self.client.get(self.url)
        self.assertIn("no-store", resposta["Cache-Control"])
        self.assertEqual([t["id"] for t in resposta.json()["tasks"]], ids)
        for _ in range(2):
            self.assertEqual(self.concluir(ids).json()["completed_ids"], ids)
        self.assertEqual(ConclusaoTarefa.objects.count(), 2)
        self.assertTrue(all(t["completed"] for t in self.client.get(self.url).json()["tasks"]))

    def test_lote_com_outro_perfil_nao_grava_nada(self):
        self.assertEqual(self.concluir([self.a.pk, self.outra.pk]).status_code, 404)
        self.assertFalse(ConclusaoTarefa.objects.exists())

    def test_futuro_e_dias_da_semana(self):
        amanha = self.hoje + timedelta(days=1)
        self.a.dias_semana = str(amanha.weekday())
        self.a.save()
        self.assertEqual(self.concluir([self.a.pk]).status_code, 404)
        self.assertEqual(self.concluir([self.a.pk], amanha).status_code, 400)
        tarefas = self.client.get(self.url, {"date": str(amanha)}).json()["tasks"]
        self.assertEqual(len(tarefas), 2)
        self.assertFalse(ConclusaoTarefa.objects.exists())

    def test_entradas_invalidas(self):
        self.assertEqual(self.client.get(self.url, {"date": "inválida"}).status_code, 400)
        self.assertEqual(self.concluir([self.a.pk], self.hoje - timedelta(days=1)).status_code, 400)
        for ids in ([], [True], ["1"], None):
            self.assertEqual(self.concluir(ids).status_code, 400)
        self.assertEqual(self.client.post(self.url, {}, content_type="application/json").status_code, 400)
        self.assertEqual(self.client.delete(self.url).status_code, 405)
        self.assertFalse(ConclusaoTarefa.objects.exists())

    def test_acesso_separado(self):
        for header in ("", "Bearer teste-leitura"):
            cliente = Client(HTTP_AUTHORIZATION=header)
            cliente.force_login(self.dono)
            self.assertEqual(cliente.get(self.url).status_code, 401)
            self.assertEqual(cliente.post(self.url).status_code, 401)
        with patch.dict(os.environ, MUSE_TOKEN="teste-rotina"):
            self.assertEqual(self.concluir([self.a.pk]).status_code, 401)
        with patch.dict(os.environ, MUSE_ROUTINE_USER_ID=""):
            self.assertEqual(self.client.get(self.url).status_code, 401)
        self.dono.is_active = False
        self.dono.save()
        self.assertEqual(self.concluir([self.a.pk]).status_code, 401)
