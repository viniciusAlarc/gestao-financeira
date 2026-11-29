"""Testes do coletor do Efí (Fase 2): janela, coleta, envio e saída do script.

Nenhum teste faz rede: o cliente e a sessão HTTP são dublês. O script mora em
`scripts/efi_coletor.py`, fora do pacote `financas`, e é carregado pelo caminho.
"""

import importlib.util
import os
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import requests
from django.test import SimpleTestCase

from .efi_api import ErroEfi

CAMINHO_DO_SCRIPT = (
    Path(__file__).resolve().parent.parent / "scripts" / "efi_coletor.py"
)
_especificacao = importlib.util.spec_from_file_location(
    "efi_coletor", CAMINHO_DO_SCRIPT
)
coletor = importlib.util.module_from_spec(_especificacao)
_especificacao.loader.exec_module(coletor)


class ClienteFalso:
    def __init__(self):
        self.chamadas_recebidos = []
        self.chamadas_enviados = []

    def pix_recebidos(self, inicio, fim):
        self.chamadas_recebidos.append((inicio, fim))
        return [{"tipo": "recebido", "dia": inicio}]

    def pix_enviados(self, inicio, fim):
        self.chamadas_enviados.append((inicio, fim))
        return [{"tipo": "enviado", "dia": inicio}]


class RespostaFalsa:
    def __init__(self, corpo, status=200):
        self._corpo = corpo
        self.status_code = status

    def json(self):
        if isinstance(self._corpo, Exception):
            raise self._corpo
        return self._corpo


class SessaoFalsa:
    def __init__(self, resposta):
        self.resposta = resposta
        self.chamadas = []

    def post(self, url, **kwargs):
        self.chamadas.append({"url": url, **kwargs})
        return self.resposta


class JanelaTests(SimpleTestCase):
    def test_sete_dias_terminando_hoje(self):
        dias = coletor.janela(date(2026, 11, 29))

        self.assertEqual(len(dias), 7)
        self.assertEqual(dias[0], date(2026, 11, 23))
        self.assertEqual(dias[-1], date(2026, 11, 29))

    def test_um_dia(self):
        self.assertEqual(coletor.janela(date(2026, 11, 29), 1), [date(2026, 11, 29)])


class ColetarTests(SimpleTestCase):
    def test_consulta_dia_a_dia_e_junta_na_ordem(self):
        cliente = ClienteFalso()

        recebidos, enviados = coletor.coletar(
            cliente, 3, hoje=date(2026, 11, 29)
        )

        esperado = [
            (date(2026, 11, 27), date(2026, 11, 27)),
            (date(2026, 11, 28), date(2026, 11, 28)),
            (date(2026, 11, 29), date(2026, 11, 29)),
        ]
        self.assertEqual(cliente.chamadas_recebidos, esperado)
        self.assertEqual(cliente.chamadas_enviados, esperado)
        self.assertEqual([item["dia"] for item in recebidos], [d[0] for d in esperado])
        self.assertEqual([item["dia"] for item in enviados], [d[0] for d in esperado])


class EnviarTests(SimpleTestCase):
    def test_posta_o_payload_com_token(self):
        sessao = SessaoFalsa(RespostaFalsa({"ok": True, "criados": 1}))

        resumo = coletor.enviar(
            "https://app.exemplo/", "tok", [{"a": 1}], [], sessao=sessao
        )

        pedido = sessao.chamadas[0]
        self.assertEqual(pedido["url"], "https://app.exemplo/tarefas/importar-efi/")
        self.assertEqual(pedido["json"], {"recebidos": [{"a": 1}], "enviados": []})
        self.assertEqual(pedido["headers"], {"X-Import-Token": "tok"})
        self.assertEqual(pedido["timeout"], coletor.SEGUNDOS_DE_TIMEOUT)
        self.assertEqual(resumo, {"ok": True, "criados": 1})

    def test_erro_http_levanta_com_status_e_mensagem(self):
        sessao = SessaoFalsa(
            RespostaFalsa({"erro": "EFI_CONTA não configurada"}, status=500)
        )

        with self.assertRaises(ErroEfi) as erro:
            coletor.enviar("https://app.exemplo", "tok", [], [], sessao=sessao)

        self.assertEqual(erro.exception.status, 500)
        self.assertIn("EFI_CONTA", str(erro.exception))

    def test_resposta_sem_json_valido_levanta(self):
        sessao = SessaoFalsa(RespostaFalsa(ValueError("sem json")))

        with self.assertRaises(ErroEfi):
            coletor.enviar("https://app.exemplo", "tok", [], [], sessao=sessao)

    def test_falha_de_rede_levanta_erro_limpo(self):
        class SessaoForaDoAr:
            def post(self, url, **kwargs):
                raise requests.ConnectionError("fora do ar")

        with self.assertRaises(ErroEfi) as erro:
            coletor.enviar(
                "https://app.exemplo", "tok", [], [], sessao=SessaoForaDoAr()
            )

        self.assertIn("falha de rede", str(erro.exception))


class MainTests(SimpleTestCase):
    def setUp(self):
        self.saida = StringIO()
        self.erros = StringIO()

    def _rodar(self):
        with redirect_stdout(self.saida), redirect_stderr(self.erros):
            return coletor.main()

    def test_sem_token_sai_com_erro(self):
        with patch.dict(os.environ, {"IMPORT_TOKEN": ""}):
            resultado = self._rodar()

        self.assertEqual(resultado, 1)
        self.assertIn("IMPORT_TOKEN", self.erros.getvalue())

    def test_janela_invalida_sai_com_erro(self):
        for valor in ("abc", "0"):
            with self.subTest(valor=valor):
                with patch.dict(
                    os.environ, {"IMPORT_TOKEN": "tok", "EFI_JANELA_DIAS": valor}
                ):
                    self.assertEqual(self._rodar(), 1)

    def test_coleta_envia_e_sai_zero(self):
        ambiente = {
            "IMPORT_TOKEN": "tok",
            "APP_URL": "https://app.exemplo",
            "EFI_JANELA_DIAS": "3",
        }
        with patch.dict(os.environ, ambiente):
            with patch.object(coletor, "EfiCliente") as classe:
                with patch.object(
                    coletor, "coletar", return_value=([{"x": 1}], [])
                ) as coletar:
                    with patch.object(
                        coletor,
                        "enviar",
                        return_value={
                            "ok": True,
                            "criados": 1,
                            "pulados": 0,
                            "erros": [],
                        },
                    ) as enviar:
                        resultado = self._rodar()

        self.assertEqual(resultado, 0)
        coletar.assert_called_once_with(classe.return_value, 3)
        enviar.assert_called_once_with(
            "https://app.exemplo", "tok", [{"x": 1}], []
        )
        self.assertIn("Criados: 1", self.saida.getvalue())

    def test_resumo_com_erro_sai_um(self):
        ambiente = {"IMPORT_TOKEN": "tok", "APP_URL": "https://app.exemplo"}
        with patch.dict(os.environ, ambiente):
            with patch.object(coletor, "EfiCliente"):
                with patch.object(coletor, "coletar", return_value=([], [])):
                    with patch.object(
                        coletor,
                        "enviar",
                        return_value={
                            "ok": False,
                            "criados": 0,
                            "pulados": 0,
                            "erros": [{"id": "E1", "motivo": "valor inválido"}],
                        },
                    ):
                        resultado = self._rodar()

        self.assertEqual(resultado, 1)
        self.assertIn("Erros: 1", self.saida.getvalue())
        self.assertIn("--dry-run", self.erros.getvalue())
        # O log do runner é público: não leva id nem valor da transação.
        self.assertNotIn("E1", self.saida.getvalue() + self.erros.getvalue())
        self.assertNotIn("valor inválido", self.saida.getvalue() + self.erros.getvalue())

    def test_erro_da_efi_sai_um_sem_derrubar(self):
        ambiente = {"IMPORT_TOKEN": "tok", "APP_URL": "https://app.exemplo"}
        with patch.dict(os.environ, ambiente):
            with patch.object(coletor, "EfiCliente"):
                with patch.object(
                    coletor, "coletar", side_effect=ErroEfi("fora do ar")
                ):
                    resultado = self._rodar()

        self.assertEqual(resultado, 1)
        self.assertIn("fora do ar", self.erros.getvalue())
