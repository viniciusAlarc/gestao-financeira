"""Botão "Atualizar agora": roda o `importar_pluggy` direto do app (2026-12-08).

Nenhum teste faz rede: o `call_command` é dublê.
"""

import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management.base import CommandError
from django.test import TestCase
from django.urls import reverse

from .models import Conta


class AtualizarPluggyTests(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user("teste", password="x")
        Conta.objects.create(nome="Itaú", saldo_inicial=0)
        self.client.force_login(self.usuario)
        self.url = reverse("financas:atualizar_pluggy")
        ambiente = patch.dict(
            os.environ, {"IMPORT_CONTA": "Itaú", "PLUGGY_CONEXOES": ""}
        )
        ambiente.start()
        self.addCleanup(ambiente.stop)

    def test_exige_login(self):
        self.client.logout()

        resposta = self.client.post(self.url)

        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta.url.startswith(reverse("financas:login")))

    def test_sem_conta_configurada_avisa_e_nao_chama_comando(self):
        with patch.dict(os.environ, {"IMPORT_CONTA": ""}):
            with patch("financas.views.call_command") as chamada:
                resposta = self.client.post(self.url, follow=True)

        chamada.assert_not_called()
        self.assertContains(resposta, "IMPORT_CONTA")

    def test_chama_importar_pluggy_e_avisa_sucesso(self):
        with patch("financas.views.call_command") as chamada:
            resposta = self.client.post(self.url, follow=True)

        chamada.assert_called_once()
        self.assertEqual(chamada.call_args.args[0], "importar_pluggy")
        self.assertEqual(chamada.call_args.kwargs["conta"], "Itaú")
        self.assertIn("desde", chamada.call_args.kwargs)
        self.assertContains(resposta, "Extrato atualizado pela Pluggy.")

    def test_erro_na_importacao_avisa(self):
        with patch(
            "financas.views.call_command",
            side_effect=CommandError("falha na Pluggy"),
        ):
            resposta = self.client.post(self.url, follow=True)

        self.assertContains(resposta, "falha na Pluggy")

    def test_multiplas_conexoes_atualiza_todas_e_avisa(self):
        ambiente = {
            "PLUGGY_CONEXOES": "vinicius,kethlen",
            "PLUGGY_VINICIUS_CLIENT_ID": "cid-v",
            "PLUGGY_VINICIUS_CLIENT_SECRET": "sec-v",
            "PLUGGY_VINICIUS_ITEM_ID": "item-v",
            "PLUGGY_VINICIUS_CONTA": "Itaú",
            "PLUGGY_KETHLEN_CLIENT_ID": "cid-k",
            "PLUGGY_KETHLEN_CLIENT_SECRET": "sec-k",
            "PLUGGY_KETHLEN_ITEM_ID": "item-k",
            "PLUGGY_KETHLEN_CONTA": "Conta Kethlen",
        }
        with patch.dict(os.environ, ambiente):
            with patch("financas.views.call_command") as chamada:
                resposta = self.client.post(self.url, follow=True)

        self.assertEqual(chamada.call_count, 2)
        self.assertEqual(chamada.call_args_list[0].kwargs["conexao"], "vinicius")
        self.assertEqual(chamada.call_args_list[1].kwargs["conexao"], "kethlen")
        self.assertContains(
            resposta, "Extratos atualizados pela Pluggy (vinicius, kethlen)."
        )

    def test_multiplas_conexoes_falha_parcial_mostra_sucesso_e_erro(self):
        ambiente = {
            "PLUGGY_CONEXOES": "vinicius,kethlen",
            "PLUGGY_VINICIUS_CLIENT_ID": "cid-v",
            "PLUGGY_VINICIUS_CLIENT_SECRET": "sec-v",
            "PLUGGY_VINICIUS_ITEM_ID": "item-v",
            "PLUGGY_VINICIUS_CONTA": "Itaú",
            "PLUGGY_KETHLEN_CLIENT_ID": "cid-k",
            "PLUGGY_KETHLEN_CLIENT_SECRET": "sec-k",
            "PLUGGY_KETHLEN_ITEM_ID": "item-k",
            "PLUGGY_KETHLEN_CONTA": "Conta Kethlen",
        }

        def simular(*args, **kwargs):
            if kwargs.get("conexao") == "kethlen":
                raise CommandError("consentimento expirado")

        with patch.dict(os.environ, ambiente):
            with patch("financas.views.call_command", side_effect=simular):
                resposta = self.client.post(self.url, follow=True)

        self.assertContains(resposta, "Extrato atualizado para: vinicius.")
        self.assertContains(resposta, "kethlen")
        self.assertContains(resposta, "consentimento expirado")
