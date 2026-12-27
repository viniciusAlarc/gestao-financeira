"""Duas integrações independentes com finanças compartilhadas."""

import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.utils import timezone

from .models import Categoria, Conta, Movimento, Tarefa


ROTAS = {
    "MUSE_TOKEN": "/api/muse/financial-summary/",
    "MUSE_ROUTINE_TOKEN": "/api/muse/routine/",
    "MUSE_CATEGORY_TOKEN": "/api/muse/categorization/",
    "MUSE_MANAGEMENT_TOKEN": "/api/muse/management/",
}


class MuseDuploTests(TestCase):
    def setUp(self):
        self.perfis = {}
        self.tokens = {}
        ambiente = {"IMPORT_TOKEN": "importacao-ficticia"}
        for sufixo in ("", "_2"):
            pessoa = get_user_model().objects.create_user("perfil" + sufixo)
            self.perfis[sufixo] = pessoa
            ambiente["MUSE_ROUTINE_USER_ID" + sufixo] = str(pessoa.pk)
            for chave in ROTAS:
                self.tokens[chave + sufixo] = "teste-" + chave + sufixo
        config = patch.dict(os.environ, ambiente | self.tokens)
        config.start()
        self.addCleanup(config.stop)

    def cliente(self, chave):
        return Client(HTTP_AUTHORIZATION="Bearer " + self.tokens[chave])

    def test_consultas_dos_dois_e_separacao_por_servico(self):
        for chave, rota in ROTAS.items():
            for nome in self.tokens:
                with self.subTest(rota=rota, nome=nome):
                    esperado = 200 if nome in (chave, chave + "_2") else 401
                    self.assertEqual(self.cliente(nome).get(rota).status_code, esperado)

    def test_perfil_padrao_para_leitura_e_escrita(self):
        rota = ROTAS["MUSE_ROUTINE_TOKEN"]
        for sufixo, perfil in self.perfis.items():
            cliente = self.cliente("MUSE_ROUTINE_TOKEN" + sufixo)
            self.assertEqual(cliente.get(rota).json()["profile_id"], perfil.pk)
            resposta = cliente.post(rota, {"action": "create", "title": "Ler",
                                           "weekdays": [1]}, content_type="application/json")
            self.assertEqual(resposta.status_code, 201)
            self.assertEqual(Tarefa.objects.get(pk=resposta.json()["id"]).dono, perfil)

    def test_sem_perfil_secundario_nao_usa_o_principal(self):
        rota = ROTAS["MUSE_ROUTINE_TOKEN"]
        for valor in ("", "999999", str(self.perfis[""].pk)):
            with patch.dict(os.environ, MUSE_ROUTINE_USER_ID_2=valor):
                self.assertEqual(self.cliente("MUSE_ROUTINE_TOKEN_2").get(rota).status_code, 401)
                self.assertEqual(self.cliente("MUSE_ROUTINE_TOKEN").get(rota).status_code, 200)

    def test_tokens_ausentes_ou_repetidos(self):
        for chave, rota in ROTAS.items():
            cliente = self.cliente(chave + "_2")
            for outra in ("IMPORT_TOKEN", chave, "MUSE_CATEGORY_TOKEN" if chave == "MUSE_TOKEN" else "MUSE_TOKEN"):
                with patch.dict(os.environ, {outra: self.tokens[chave + "_2"]}):
                    self.assertEqual(cliente.get(rota).status_code, 401)
            with patch.dict(os.environ, {chave + "_2": ""}):
                self.assertEqual(cliente.get(rota).status_code, 401)
                self.assertEqual(self.cliente(chave).get(rota).status_code, 200)

    def test_confirmacao_da_gestao_pertence_a_integracao(self):
        rota = ROTAS["MUSE_MANAGEMENT_TOKEN"]
        cliente = self.cliente("MUSE_MANAGEMENT_TOKEN_2")
        previa = cliente.post(rota, {"recurso": "categoria", "campos": {
            "nome": "Ônibus", "tipo": "despesa"}}, content_type="application/json")
        dados = {"confirmation": previa.json()["confirmation"]}
        principal = self.cliente("MUSE_MANAGEMENT_TOKEN")
        self.assertEqual(principal.post(rota, dados, content_type="application/json").status_code, 400)
        self.assertFalse(Categoria.objects.exists())
        self.assertEqual(cliente.post(rota, dados, content_type="application/json").status_code, 200)

    def test_confirmacao_de_exclusao_nao_cruza_conversas(self):
        rota = ROTAS["MUSE_ROUTINE_TOKEN"]
        pessoa = self.perfis[""]
        tarefa = Tarefa.objects.create(dono=pessoa, titulo="Ler")
        alvo = {"task_id": tarefa.pk, "profile_id": pessoa.pk}
        previa = self.cliente("MUSE_ROUTINE_TOKEN").post(
            rota, alvo | {"action": "prepare_delete"}, content_type="application/json"
        )
        resposta = self.cliente("MUSE_ROUTINE_TOKEN_2").post(
            rota, alvo | {"action": "delete", "confirmation": previa.json()["confirmation"]},
            content_type="application/json",
        )
        self.assertEqual(resposta.status_code, 400)
        self.assertTrue(Tarefa.objects.filter(pk=tarefa.pk).exists())

    def test_recategorizacao_de_lancamento_nos_dois_muses_sem_cruzar_confirmacao(self):
        rota = ROTAS["MUSE_MANAGEMENT_TOKEN"]
        conta = Conta.objects.create(nome="Casa", padrao=True)
        cat_a = Categoria.objects.create(nome="Transporte", tipo="despesa")
        cat_b = Categoria.objects.create(nome="Lazer", tipo="despesa")
        mov = Movimento.objects.create(
            conta=conta, categoria=cat_a, tipo="despesa", data=timezone.localdate(),
            valor="18.00", criado_por=self.perfis[""], descricao="Bilhete",
        )
        segundo = self.cliente("MUSE_MANAGEMENT_TOKEN_2")
        previa = segundo.post(
            rota, {"recurso": "lancamento", "id": mov.pk, "campos": {"categoria": cat_b.pk}},
            content_type="application/json",
        )
        self.assertEqual(previa.status_code, 200)
        dados = {"confirmation": previa.json()["confirmation"]}
        self.assertEqual(
            self.cliente("MUSE_MANAGEMENT_TOKEN").post(rota, dados, content_type="application/json").status_code,
            400,
        )
        mov.refresh_from_db()
        self.assertEqual(mov.categoria_id, cat_a.pk)
        self.assertEqual(segundo.post(rota, dados, content_type="application/json").status_code, 200)
        mov.refresh_from_db()
        self.assertEqual(mov.categoria_id, cat_b.pk)
