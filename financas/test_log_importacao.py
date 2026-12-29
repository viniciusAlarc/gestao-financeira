"""A resposta da rotina de importação vai para um log do GitHub (plano 07, Fase 0).

Ela não pode levar nome, número ou id de conta, nome de conexão nem id de transação.
Nenhum teste faz rede, e todos os dados são inventados.
"""

import os
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from .models import Conta, Movimento
from .pluggy_api import ErroPluggy

SENSIVEIS = (
    "Conta Fulano",
    "Banco Exemplo",
    "98765-4",
    "conta-pluggy-1",
    "conta-pluggy-2",
    "transacao-1",
    "Groceries",
    "fulano",
    "beltrano",
)


class RespostaDaRotinaTests(TestCase):
    def setUp(self):
        self.url = reverse("financas:importar_pluggy_tarefa")
        Conta.objects.create(nome="Conta Fulano", saldo_inicial=0)
        ambiente = {"IMPORT_TOKEN": "token-certo", "PLUGGY_CONEXOES": "fulano"}
        for nome in ("FULANO", "BELTRANO"):
            ambiente[f"PLUGGY_{nome}_CLIENT_ID"] = "cid"
            ambiente[f"PLUGGY_{nome}_CLIENT_SECRET"] = "sec"
            ambiente[f"PLUGGY_{nome}_ITEM_ID"] = "item"
            ambiente[f"PLUGGY_{nome}_CONTA"] = "Conta Fulano"
        self._ligar(patch.dict(os.environ, ambiente))
        self.cliente = self._ligar(
            patch("financas.management.commands.importar_pluggy.PluggyCliente")
        ).return_value
        self.cliente.contas.return_value = [self._conta("conta-pluggy-1")]
        self.cliente.transacoes.return_value = [
            {
                "id": "transacao-1",
                "date": "2026-12-20T00:00:00.000Z",
                "type": "DEBIT",
                "status": "POSTED",
                "amount": -10.5,
                "description": "Mercado",
                "category": "Groceries",
            }
        ]

    def _ligar(self, remendo):
        valor = remendo.start()
        self.addCleanup(remendo.stop)
        return valor

    def _conta(self, id_conta):
        return {
            "id": id_conta,
            "type": "BANK",
            "name": "Banco Exemplo",
            "number": "98765-4",
        }

    def _chamar(self):
        return self.client.post(self.url, HTTP_X_IMPORT_TOKEN="token-certo")

    def _conferir_limpa(self, resposta):
        texto = resposta.content.decode()
        for sensivel in SENSIVEIS:
            self.assertNotIn(sensivel, texto)

    def test_sucesso_importa_e_responde_so_quantidades(self):
        resposta = self._chamar()

        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(Movimento.objects.count(), 1)
        self.assertEqual(
            resposta.json(), {"ok": True, "atualizadas": 1, "falhas": 0}
        )

    def test_repeticao_com_transacao_pulada_continua_limpa(self):
        self._chamar()
        resposta = self._chamar()

        self.assertEqual(resposta.status_code, 200)
        self._conferir_limpa(resposta)

    def test_erro_que_lista_contas_fica_so_no_log_do_servidor(self):
        self.cliente.contas.return_value = [
            self._conta("conta-pluggy-1"),
            self._conta("conta-pluggy-2"),
        ]
        with self.assertLogs("financas.views", level="ERROR") as registro:
            resposta = self._chamar()

        self.assertEqual(resposta.status_code, 500)
        self._conferir_limpa(resposta)
        self.assertIn("conta-pluggy-2", "\n".join(registro.output))

    def test_falha_parcial_responde_500_com_quantidades(self):
        self.cliente.transacoes.side_effect = [[], ErroPluggy("recusado", status=401)]
        with patch.dict(os.environ, {"PLUGGY_CONEXOES": "fulano,beltrano"}):
            with self.assertLogs("financas.views", level="ERROR"):
                resposta = self._chamar()

        self.assertEqual(resposta.status_code, 500)
        self._conferir_limpa(resposta)
        self.assertEqual(resposta.json()["atualizadas"], 1)
        self.assertEqual(resposta.json()["falhas"], 1)

    def test_modo_de_uma_conta_tambem_responde_limpo(self):
        self.cliente.transacoes.side_effect = ErroPluggy("Banco Exemplo 98765-4")
        with patch.dict(
            os.environ, {"PLUGGY_CONEXOES": "", "IMPORT_CONTA": "Conta Fulano"}
        ):
            with self.assertLogs("financas.views", level="ERROR"):
                resposta = self._chamar()

        self.assertEqual(resposta.status_code, 500)
        self._conferir_limpa(resposta)

    def test_configuracao_incompleta_nao_mostra_o_nome_da_conexao(self):
        with patch.dict(os.environ, {"PLUGGY_FULANO_ITEM_ID": ""}):
            with self.assertLogs("financas.views", level="ERROR"):
                resposta = self._chamar()

        self.assertEqual(resposta.status_code, 500)
        self._conferir_limpa(resposta)
        self.assertNotIn("FULANO", resposta.content.decode())


class WorkflowTests(TestCase):
    def test_workflow_descarta_o_corpo_da_resposta(self):
        caminho = Path(settings.BASE_DIR) / ".github/workflows/importar-pluggy.yml"
        texto = caminho.read_text(encoding="utf-8")

        self.assertIn("--output /dev/null", texto)
        self.assertNotIn("--fail-with-body", texto)
