"""Botão "Atualizar agora": dispara o workflow do Efí (2026-11-29).

O app no PythonAnywhere não fala com o Efí (sem mTLS), então o botão pede ao
GitHub para rodar o coletor. Nenhum teste faz rede: o `requests.post` é dublê.
"""

import os
from unittest.mock import patch

import requests
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Conta

URL_DO_WORKFLOW = (
    "https://api.github.com/repos/viniciusAlarc/gestao-financeira/"
    "actions/workflows/importar-efi.yml/dispatches"
)


class AtualizarEfiTests(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user("teste", password="x")
        Conta.objects.create(nome="Efí", saldo_inicial=0)
        self.client.force_login(self.usuario)
        self.url = reverse("financas:atualizar_efi")
        # O `.env` de quem roda a suíte pode ter estas variáveis; o teste fixa
        # os padrões para não depender da máquina.
        ambiente = patch.dict(
            os.environ,
            {
                "GITHUB_TOKEN": "tok",
                "GITHUB_REPO": "",
                "GITHUB_WORKFLOW": "",
                "GITHUB_REF": "",
            },
        )
        ambiente.start()
        self.addCleanup(ambiente.stop)

    def test_exige_login(self):
        self.client.logout()

        resposta = self.client.post(self.url)

        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta.url.startswith(reverse("financas:login")))

    def test_sem_token_avisa_e_nao_chama_o_github(self):
        with patch.dict(os.environ, {"GITHUB_TOKEN": ""}):
            with patch("financas.views.requests.post") as post:
                resposta = self.client.post(self.url, follow=True)

        post.assert_not_called()
        self.assertContains(resposta, "GITHUB_TOKEN")

    def test_dispara_o_workflow_com_o_token(self):
        with patch("financas.views.requests.post") as post:
            post.return_value.status_code = 204
            resposta = self.client.post(self.url, follow=True)

        post.assert_called_once()
        chamada = post.call_args
        self.assertEqual(chamada.args[0], URL_DO_WORKFLOW)
        self.assertEqual(chamada.kwargs["json"], {"ref": "main"})
        self.assertEqual(
            chamada.kwargs["headers"]["Authorization"], "Bearer tok"
        )
        self.assertContains(resposta, "Atualização iniciada")

    def test_erro_do_github_avisa(self):
        with patch("financas.views.requests.post") as post:
            post.return_value.status_code = 401
            resposta = self.client.post(self.url, follow=True)

        self.assertContains(resposta, "HTTP 401")

    def test_falha_de_rede_avisa(self):
        with patch(
            "financas.views.requests.post", side_effect=requests.ConnectionError
        ):
            resposta = self.client.post(self.url, follow=True)

        self.assertContains(resposta, "GitHub agora")
