"""Testes do cliente e do importador do Efí (integração Efí, Fase 1).

Payload inventado: nenhum dado real do dono entra aqui (regra 2 do `AGENTS.md`).
O formato segue a documentação oficial conferida em 2026-11-28:
`GET /v2/pix`, `GET /v2/gn/pix/enviados`, `GET /v2/gn/saldo/` e
`POST /oauth/token`. Nenhum teste faz chamada de rede: o cliente recebe uma
sessão falsa e o comando recebe um cliente dublê.
"""

import json
import os
import tempfile
from datetime import date
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

import requests
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase

from .efi_api import ErroConfiguracaoEfi, ErroEfi, EfiCliente
from .importacao_efi import CATEGORIA_PADRAO, data_de_corte, importar_pix
from .models import Categoria, Conta, Movimento, TipoValor

E2E_RECEBIDO = "E182361232022110114206014506ed00"
E2E_ENVIADO = "E09089356202210251208APIcdbe38b4"
RTR_DEVOLUCAO = "D09089556202210191757eeb3cf6972c"


class BaseImportacaoEfi(TestCase):
    def setUp(self):
        self.conta = Conta.objects.create(
            nome="Efí",
            tipo=Conta.Tipo.CORRENTE,
            saldo_inicial=Decimal("0.00"),
        )
        # O `.env` de quem roda a suíte pode ter EFI_DATA_CORTE (o dia do
        # corte); sem limpar, os dados inventados, datados de 26/11, seriam
        # pulados e o teste dependeria da máquina.
        ambiente = patch.dict(os.environ, {"EFI_DATA_CORTE": ""})
        ambiente.start()
        self.addCleanup(ambiente.stop)

    def recebido(self, **extra):
        dados = {
            "endToEndId": E2E_RECEBIDO,
            "txid": "465669b3847d4a30ae14848c5d4d1683",
            "valor": "100.00",
            "chave": "5f84a4c5-c5cb-4599-9f13-7eb4d419dacc",
            "horario": "2026-11-26T14:20:41.425Z",
            "infoPagador": "Fulano de Tal",
        }
        dados.update(extra)
        return dados

    def enviado(self, **extra):
        dados = {
            "endToEndId": E2E_ENVIADO,
            "idEnvio": "1",
            "valor": "0.01",
            "status": "REALIZADO",
            "infoPagador": "Segue o pagamento da conta",
            "horario": {
                "solicitacao": "2026-11-26T09:05:32.000Z",
                "liquidacao": "2026-11-26T09:05:31.000Z",
            },
            "favorecido": {
                "identificacao": {"nome": "Beltrano de Tal"},
                "contaBanco": {"nome": "Beltrano de Tal"},
            },
        }
        dados.update(extra)
        return dados

    def devolucao(self, **extra):
        dados = {
            "id": "fc9a4386fefdh964b5dbc6c91a8722d5",
            "rtrId": RTR_DEVOLUCAO,
            "valor": "30.00",
            "horario": {
                "solicitacao": "2026-11-27T11:00:00.000Z",
                "liquidacao": "2026-11-27T11:00:01.000Z",
            },
            "status": "DEVOLVIDO",
        }
        dados.update(extra)
        return dados


class ImportacaoRecebidosTests(BaseImportacaoEfi):
    def test_pix_recebido_vira_receita_com_os_campos_da_api(self):
        relatorio = importar_pix([self.recebido()], [], self.conta)

        self.assertEqual(relatorio.criados, [E2E_RECEBIDO])
        movimento = Movimento.objects.get()
        self.assertEqual(movimento.data, date(2026, 11, 26))
        self.assertEqual(movimento.valor, Decimal("100.00"))
        self.assertEqual(movimento.tipo, TipoValor.RECEITA)
        self.assertEqual(movimento.conta, self.conta)
        self.assertEqual(movimento.origem, Movimento.Origem.EFI)
        self.assertEqual(movimento.id_externo, E2E_RECEBIDO)
        self.assertEqual(movimento.descricao, "Fulano de Tal")
        self.assertEqual(movimento.categoria.nome, CATEGORIA_PADRAO)
        self.assertEqual(movimento.categoria.tipo, TipoValor.RECEITA)
        self.assertEqual(movimento.criado_por.username, "Efí")

    def test_horario_utc_e_convertido_para_o_dia_de_sao_paulo(self):
        # 02:30 UTC do dia 26 é 23:30 do dia 25 em São Paulo.
        importar_pix(
            [self.recebido(horario="2026-11-26T02:30:00.000Z")], [], self.conta
        )

        self.assertEqual(Movimento.objects.get().data, date(2026, 11, 25))

    def test_valor_numerico_tambem_e_aceito(self):
        importar_pix([self.recebido(valor=10.5)], [], self.conta)

        self.assertEqual(Movimento.objects.get().valor, Decimal("10.50"))

    def test_valor_negativo_e_convertido_para_positivo(self):
        importar_pix([self.recebido(valor="-25.90")], [], self.conta)

        self.assertEqual(Movimento.objects.get().valor, Decimal("25.90"))

    def test_valor_invalido_ou_zerado_e_erro(self):
        for valor in ("abc", "0.00", None):
            with self.subTest(valor=valor):
                relatorio = importar_pix([self.recebido(valor=valor)], [], self.conta)

                self.assertEqual(relatorio.criados, [])
                self.assertEqual(len(relatorio.erros), 1)
                self.assertIn("valor inválido", relatorio.erros[0].motivo)
        self.assertEqual(Movimento.objects.count(), 0)

    def test_pix_sem_end_to_end_id_e_recusado_e_reportado(self):
        relatorio = importar_pix([self.recebido(endToEndId="")], [], self.conta)

        self.assertEqual(relatorio.erros[0].id_pix, "")
        self.assertIn("endToEndId", relatorio.erros[0].motivo)
        self.assertEqual(Movimento.objects.count(), 0)

    def test_horario_ausente_ou_invalido_e_erro(self):
        for horario in (None, "ontem"):
            with self.subTest(horario=horario):
                relatorio = importar_pix([self.recebido(horario=horario)], [], self.conta)

                self.assertIn("horario", relatorio.erros[0].motivo)
        self.assertEqual(Movimento.objects.count(), 0)

    def test_item_que_nao_e_objeto_e_erro(self):
        relatorio = importar_pix(["texto"], [], self.conta)

        self.assertIn("não é um objeto JSON", relatorio.erros[0].motivo)

    def test_descricao_trunca_em_120(self):
        importar_pix([self.recebido(infoPagador="x" * 200)], [], self.conta)

        self.assertEqual(len(Movimento.objects.get().descricao), 120)

    def test_pix_recebido_sem_pagador_usa_descricao_padrao(self):
        importar_pix([self.recebido(infoPagador="")], [], self.conta)

        self.assertEqual(Movimento.objects.get().descricao, "Pix recebido")

    def test_pix_recebido_usa_a_categoria_pix_recebidos_quando_existe(self):
        pix = Categoria.objects.create(
            nome="Pix recebidos", tipo=TipoValor.RECEITA, entra_no_gasto=True
        )

        importar_pix([self.recebido()], [], self.conta)

        self.assertEqual(Movimento.objects.get().categoria, pix)

    def test_devolucao_liquidada_vira_despesa_com_o_rtr_id(self):
        relatorio = importar_pix(
            [self.recebido(devolucoes=[self.devolucao()])], [], self.conta
        )

        self.assertEqual(len(relatorio.criados), 2)
        devolucao = Movimento.objects.get(id_externo=RTR_DEVOLUCAO)
        self.assertEqual(devolucao.data, date(2026, 11, 27))
        self.assertEqual(devolucao.valor, Decimal("30.00"))
        self.assertEqual(devolucao.tipo, TipoValor.DESPESA)
        self.assertEqual(devolucao.descricao, "Devolução de Pix")

    def test_devolucao_em_processamento_e_pulada(self):
        relatorio = importar_pix(
            [self.recebido(devolucoes=[self.devolucao(status="EM_PROCESSAMENTO")])],
            [],
            self.conta,
        )

        self.assertEqual(relatorio.pulados[0].id_pix, RTR_DEVOLUCAO)
        self.assertIn("EM_PROCESSAMENTO", relatorio.pulados[0].motivo)
        self.assertEqual(Movimento.objects.count(), 1)  # só o recebido

    def test_devolucao_nao_realizada_e_pulada(self):
        relatorio = importar_pix(
            [self.recebido(devolucoes=[self.devolucao(status="NAO_REALIZADO")])],
            [],
            self.conta,
        )

        self.assertEqual(relatorio.pulados[0].id_pix, RTR_DEVOLUCAO)
        self.assertEqual(Movimento.objects.count(), 1)

    def test_devolucao_com_status_desconhecido_e_erro(self):
        relatorio = importar_pix(
            [self.recebido(devolucoes=[self.devolucao(status="DEVOLVIDO_PARCIAL")])],
            [],
            self.conta,
        )

        self.assertIn("status de devolução inesperado", relatorio.erros[0].motivo)

    def test_devolucao_sem_rtr_id_nem_id_e_erro(self):
        relatorio = importar_pix(
            [self.recebido(devolucoes=[self.devolucao(rtrId="", id="")])],
            [],
            self.conta,
        )

        self.assertIn("sem rtrId nem id", relatorio.erros[0].motivo)

    def test_devolucao_liquidada_sem_liquidacao_e_erro(self):
        relatorio = importar_pix(
            [
                self.recebido(
                    devolucoes=[
                        self.devolucao(horario={"solicitacao": "2026-11-27T11:00:00Z"})
                    ]
                )
            ],
            [],
            self.conta,
        )

        self.assertIn("horario.liquidacao", relatorio.erros[0].motivo)

    def test_devolucoes_que_nao_sao_lista_e_erro(self):
        relatorio = importar_pix(
            [self.recebido(devolucoes={"rtrId": RTR_DEVOLUCAO})], [], self.conta
        )

        self.assertIn("não é uma lista", relatorio.erros[0].motivo)

    def test_pix_antes_do_corte_e_pulado(self):
        relatorio = importar_pix(
            [self.recebido()], [], self.conta, data_corte=date(2026, 11, 27)
        )

        self.assertEqual(relatorio.criados, [])
        self.assertIn("anterior ao corte", relatorio.pulados[0].motivo)
        self.assertEqual(Movimento.objects.count(), 0)

    def test_devolucao_depois_do_corte_de_pix_antes_do_corte_e_importada(self):
        relatorio = importar_pix(
            [self.recebido(devolucoes=[self.devolucao()])],
            [],
            self.conta,
            data_corte=date(2026, 11, 27),
        )

        # O Pix de 26/11 fica fora do saldo inicial; a devolução de 27/11 entra.
        self.assertEqual(relatorio.criados, [RTR_DEVOLUCAO])
        devolucao = Movimento.objects.get()
        self.assertEqual(devolucao.id_externo, RTR_DEVOLUCAO)
        self.assertEqual(devolucao.tipo, TipoValor.DESPESA)


class DataDeCorteTests(SimpleTestCase):
    def test_le_a_data_do_texto(self):
        self.assertEqual(data_de_corte("2026-11-29"), date(2026, 11, 29))

    def test_vazio_vira_none(self):
        self.assertIsNone(data_de_corte(""))

    def test_invalida_levanta_value_error(self):
        with self.assertRaises(ValueError):
            data_de_corte("29/11/2026")


class ImportacaoEnviadosTests(BaseImportacaoEfi):
    def test_pix_enviado_realizado_vira_despesa_com_o_nome_do_favorecido(self):
        relatorio = importar_pix([], [self.enviado()], self.conta)

        self.assertEqual(relatorio.criados, [E2E_ENVIADO])
        movimento = Movimento.objects.get()
        self.assertEqual(movimento.data, date(2026, 11, 26))
        self.assertEqual(movimento.valor, Decimal("0.01"))
        self.assertEqual(movimento.tipo, TipoValor.DESPESA)
        self.assertEqual(movimento.origem, Movimento.Origem.EFI)
        self.assertEqual(movimento.id_externo, E2E_ENVIADO)
        self.assertEqual(movimento.descricao, "Beltrano de Tal")
        self.assertEqual(movimento.categoria.tipo, TipoValor.DESPESA)

    def test_status_nao_realizado_fica_fora_e_aparece_no_relatorio(self):
        relatorio = importar_pix([], [self.enviado(status="NAO_REALIZADO")], self.conta)

        self.assertEqual(Movimento.objects.count(), 0)
        self.assertEqual(relatorio.pulados[0].id_pix, E2E_ENVIADO)
        self.assertIn("NAO_REALIZADO", relatorio.pulados[0].motivo)

    def test_status_em_processamento_fica_fora(self):
        relatorio = importar_pix([], [self.enviado(status="EM_PROCESSAMENTO")], self.conta)

        self.assertEqual(Movimento.objects.count(), 0)
        self.assertIn("EM_PROCESSAMENTO", relatorio.pulados[0].motivo)

    def test_status_desconhecido_e_erro(self):
        relatorio = importar_pix([], [self.enviado(status="CANCELADO")], self.conta)

        self.assertIn("status inesperado", relatorio.erros[0].motivo)

    def test_liquidacao_ausente_e_erro(self):
        relatorio = importar_pix(
            [], [self.enviado(horario={"solicitacao": "2026-11-26T09:05:32Z"})], self.conta
        )

        self.assertIn("horario.liquidacao", relatorio.erros[0].motivo)

    def test_nome_do_favorecido_cai_para_conta_banco(self):
        importar_pix(
            [],
            [
                self.enviado(
                    favorecido={
                        "identificacao": {"nome": ""},
                        "contaBanco": {"nome": "Sicrano ME"},
                    }
                )
            ],
            self.conta,
        )

        self.assertEqual(Movimento.objects.get().descricao, "Sicrano ME")

    def test_pix_enviado_sem_end_to_end_id_e_recusado(self):
        relatorio = importar_pix([], [self.enviado(endToEndId="")], self.conta)

        self.assertIn("endToEndId", relatorio.erros[0].motivo)
        self.assertEqual(Movimento.objects.count(), 0)

    def test_pix_enviado_sem_favorecido_usa_descricao_padrao(self):
        importar_pix([], [self.enviado(favorecido={})], self.conta)

        self.assertEqual(Movimento.objects.get().descricao, "Pix enviado")

    def test_pix_enviado_nao_usa_a_categoria_de_recebido(self):
        Categoria.objects.create(
            nome="Pix recebidos", tipo=TipoValor.RECEITA, entra_no_gasto=True
        )

        importar_pix([], [self.enviado()], self.conta)

        self.assertNotEqual(
            Movimento.objects.get().categoria.nome, "Pix recebidos"
        )

    def test_pix_enviado_antes_do_corte_e_pulado(self):
        relatorio = importar_pix(
            [], [self.enviado()], self.conta, data_corte=date(2026, 11, 27)
        )

        self.assertEqual(relatorio.criados, [])
        self.assertIn("anterior ao corte", relatorio.pulados[0].motivo)
        self.assertEqual(Movimento.objects.count(), 0)


class CategoriaTests(BaseImportacaoEfi):
    def test_regra_por_descricao_vale_quando_a_categoria_existe(self):
        Categoria.objects.create(
            nome="Alimentação", tipo=TipoValor.DESPESA, entra_no_gasto=True
        )

        importar_pix(
            [],
            [
                self.enviado(
                    favorecido={
                        "identificacao": {"nome": "iFood"},
                        "contaBanco": {"nome": "iFood"},
                    }
                )
            ],
            self.conta,
        )

        self.assertEqual(Movimento.objects.get().categoria.nome, "Alimentação")

    def test_regra_sem_categoria_cadastrada_cai_no_nao_categorizado(self):
        importar_pix(
            [],
            [
                self.enviado(
                    favorecido={
                        "identificacao": {"nome": "iFood"},
                        "contaBanco": {"nome": "iFood"},
                    }
                )
            ],
            self.conta,
        )

        self.assertEqual(Movimento.objects.get().categoria.nome, CATEGORIA_PADRAO)


class IdempotenciaTests(BaseImportacaoEfi):
    def test_importar_duas_vezes_deixa_um_movimento_por_id(self):
        importar_pix([self.recebido()], [self.enviado()], self.conta)
        segundo = importar_pix([self.recebido()], [self.enviado()], self.conta)

        self.assertEqual(Movimento.objects.count(), 2)
        self.assertEqual(len(segundo.pulados), 2)
        self.assertIn("já importado", segundo.pulados[0].motivo)

    def test_duplicata_dentro_do_proprio_payload_e_pulada(self):
        relatorio = importar_pix(
            [self.recebido(), self.recebido()], [], self.conta
        )

        self.assertEqual(relatorio.criados, [E2E_RECEBIDO])
        self.assertIn("duplicata", relatorio.pulados[0].motivo)

    def test_mesmo_id_externo_em_outra_conta_e_importado(self):
        outra = Conta.objects.create(nome="Outra", saldo_inicial=Decimal("0.00"))

        importar_pix([self.recebido()], [], self.conta)
        importar_pix([self.recebido()], [], outra)

        self.assertEqual(Movimento.objects.filter(id_externo=E2E_RECEBIDO).count(), 2)


class DryRunTests(BaseImportacaoEfi):
    def test_dry_run_nao_grava_movimento_categoria_nem_usuario(self):
        relatorio = importar_pix(
            [self.recebido()], [self.enviado()], self.conta, dry_run=True
        )

        self.assertEqual(relatorio.criados, [E2E_RECEBIDO, E2E_ENVIADO])
        self.assertEqual(Movimento.objects.count(), 0)
        self.assertEqual(Categoria.objects.count(), 0)
        self.assertEqual(get_user_model().objects.count(), 0)

    def test_dry_run_reporta_o_que_seria_pulado(self):
        importar_pix([self.recebido()], [], self.conta)

        relatorio = importar_pix([self.recebido()], [], self.conta, dry_run=True)

        self.assertEqual(relatorio.criados, [])
        self.assertIn("já importado", relatorio.pulados[0].motivo)


class UsuarioTecnicoTests(BaseImportacaoEfi):
    def test_cria_usuario_efi_sem_senha_utilizavel_e_sem_privilégio(self):
        importar_pix([self.recebido()], [], self.conta)

        usuario = Movimento.objects.get().criado_por
        self.assertEqual(usuario.username, "Efí")
        self.assertFalse(usuario.has_usable_password())
        self.assertFalse(usuario.is_superuser)

    def test_usuario_informado_assina_o_movimento_sem_criar_o_tecnico(self):
        pessoa = get_user_model().objects.create_user("pessoa", password="x")

        importar_pix([self.recebido()], [], self.conta, usuario=pessoa)

        self.assertEqual(Movimento.objects.get().criado_por, pessoa)
        self.assertFalse(
            get_user_model().objects.filter(username="Efí").exists()
        )


# --- cliente HTTP ---------------------------------------------------------


class RespostaFalsa:
    def __init__(self, corpo, status=200):
        self._corpo = corpo
        self.status_code = status

    def json(self):
        if isinstance(self._corpo, Exception):
            raise self._corpo
        return self._corpo


class SessaoFalsa:
    """Dublê mínimo de `requests.Session`: guarda as chamadas e devolve respostas."""

    def __init__(self, respostas):
        self.respostas = list(respostas)
        self.chamadas = []

    def request(self, metodo, url, **kwargs):
        self.chamadas.append({"metodo": metodo, "url": url, **kwargs})
        resposta = self.respostas.pop(0)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta


TOKEN = {"access_token": "tok-123", "token_type": "Bearer", "expires_in": 3600}
PAGINA_UNICA = {"parametros": {"paginacao": {"quantidadeDePaginas": 1}}}


class ClienteTests(SimpleTestCase):
    def setUp(self):
        arquivo = tempfile.NamedTemporaryFile(suffix=".pem", delete=False)
        arquivo.write(b"certificado falso")
        arquivo.close()
        self.certificado = arquivo.name
        self.addCleanup(os.unlink, self.certificado)

    def _cliente(self, respostas, **extra):
        sessao = SessaoFalsa(respostas)
        opcoes = {
            "client_id": "id",
            "client_secret": "segredo",
            "certificado": self.certificado,
            "ambiente": "homologacao",
            "sessao": sessao,
        }
        opcoes.update(extra)
        return EfiCliente(**opcoes), sessao

    def test_token_usa_basic_auth_corpo_e_certificado(self):
        cliente, sessao = self._cliente(
            [RespostaFalsa(TOKEN), RespostaFalsa({"saldo": "10.00"})]
        )

        cliente.saldo()

        pedido_token, pedido_saldo = sessao.chamadas
        self.assertEqual(pedido_token["metodo"], "POST")
        self.assertEqual(
            pedido_token["url"], "https://pix-h.api.efipay.com.br/oauth/token"
        )
        self.assertEqual(pedido_token["json"], {"grant_type": "client_credentials"})
        self.assertEqual(pedido_token["auth"], ("id", "segredo"))
        self.assertEqual(pedido_token["cert"], self.certificado)
        self.assertEqual(pedido_saldo["headers"]["Authorization"], "Bearer tok-123")
        self.assertEqual(pedido_saldo["cert"], self.certificado)

    def test_token_e_reaproveitado_entre_chamadas(self):
        cliente, sessao = self._cliente(
            [
                RespostaFalsa(TOKEN),
                RespostaFalsa({"saldo": "10.00"}),
                RespostaFalsa({"saldo": "20.00"}),
            ]
        )

        cliente.saldo()
        cliente.saldo()

        pedidos_de_token = [
            chamada
            for chamada in sessao.chamadas
            if chamada["url"].endswith("/oauth/token")
        ]
        self.assertEqual(len(pedidos_de_token), 1)

    def test_producao_usa_a_url_de_producao(self):
        cliente, _ = self._cliente([], ambiente="producao")

        self.assertEqual(cliente.url_base, "https://pix.api.efipay.com.br")

    def test_ambiente_desconhecido_e_erro_de_configuracao(self):
        with self.assertRaises(ErroConfiguracaoEfi):
            self._cliente([], ambiente="teste")

    def test_sem_credencial_e_erro_de_configuracao(self):
        cliente, _ = self._cliente([], client_id="", client_secret="")

        with self.assertRaises(ErroConfiguracaoEfi):
            cliente.token()

    def test_certificado_ausente_e_erro(self):
        cliente, _ = self._cliente([], certificado="")

        with self.assertRaises(ErroConfiguracaoEfi) as erro:
            cliente.saldo()
        self.assertIn("EFI_CERTIFICADO", str(erro.exception))

    def test_certificado_p12_e_recusado_com_orientacao(self):
        cliente, _ = self._cliente([], certificado="/tmp/certificado.p12")

        with self.assertRaises(ErroConfiguracaoEfi) as erro:
            cliente.saldo()
        self.assertIn("openssl", str(erro.exception))

    def test_certificado_inexistente_e_erro(self):
        cliente, _ = self._cliente([], certificado="/tmp/nao-existe.pem")

        with self.assertRaises(ErroConfiguracaoEfi):
            cliente.saldo()

    def test_pix_recebidos_pede_o_dia_local_inteiro_em_utc(self):
        cliente, sessao = self._cliente(
            [
                RespostaFalsa(TOKEN),
                RespostaFalsa({**PAGINA_UNICA, "pix": [{"endToEndId": E2E_RECEBIDO}]}),
            ]
        )

        itens = cliente.pix_recebidos(date(2026, 11, 26), date(2026, 11, 26))

        self.assertEqual(itens, [{"endToEndId": E2E_RECEBIDO}])
        pedido = sessao.chamadas[1]
        self.assertEqual(pedido["url"], "https://pix-h.api.efipay.com.br/v2/pix")
        self.assertEqual(
            pedido["params"],
            {"inicio": "2026-11-26T03:00:00Z", "fim": "2026-11-27T02:59:59Z"},
        )

    def test_resposta_com_mais_de_uma_pagina_e_recusada(self):
        cliente, _ = self._cliente(
            [
                RespostaFalsa(TOKEN),
                RespostaFalsa(
                    {
                        "parametros": {"paginacao": {"quantidadeDePaginas": 2}},
                        "pix": [{"endToEndId": E2E_RECEBIDO}],
                    }
                ),
            ]
        )

        with self.assertRaises(ErroEfi) as erro:
            cliente.pix_recebidos(date(2026, 11, 26), date(2026, 11, 26))
        self.assertIn("2 páginas", str(erro.exception))

    def test_pix_enviados_aceita_lista_crua(self):
        cliente, _ = self._cliente(
            [RespostaFalsa(TOKEN), RespostaFalsa([{"endToEndId": E2E_ENVIADO}])]
        )

        itens = cliente.pix_enviados(date(2026, 11, 26), date(2026, 11, 26))

        self.assertEqual(itens, [{"endToEndId": E2E_ENVIADO}])

    def test_pix_enviados_aceita_envelope_pix(self):
        cliente, _ = self._cliente(
            [
                RespostaFalsa(TOKEN),
                RespostaFalsa({**PAGINA_UNICA, "pix": [{"endToEndId": E2E_ENVIADO}]}),
            ]
        )

        itens = cliente.pix_enviados(date(2026, 11, 26), date(2026, 11, 26))

        self.assertEqual(itens, [{"endToEndId": E2E_ENVIADO}])

    def test_saldo_vira_decimal_e_pode_ser_negativo(self):
        cliente, _ = self._cliente(
            [RespostaFalsa(TOKEN), RespostaFalsa({"saldo": "100.00"})]
        )
        self.assertEqual(cliente.saldo(), Decimal("100.00"))

        cliente, _ = self._cliente(
            [RespostaFalsa(TOKEN), RespostaFalsa({"saldo": "-10.50"})]
        )
        self.assertEqual(cliente.saldo(), Decimal("-10.50"))

    def test_saldo_invalido_e_erro(self):
        cliente, _ = self._cliente(
            [RespostaFalsa(TOKEN), RespostaFalsa({"saldo": "abc"})]
        )

        with self.assertRaises(ErroEfi):
            cliente.saldo()

    def test_erro_http_traz_status_e_mensagem_da_api(self):
        cliente, _ = self._cliente(
            [
                RespostaFalsa(TOKEN),
                RespostaFalsa({"mensagem": "chave inválida"}, status=401),
            ]
        )

        with self.assertRaises(ErroEfi) as erro:
            cliente.saldo()
        self.assertEqual(erro.exception.status, 401)
        self.assertIn("chave inválida", str(erro.exception))

    def test_falha_de_rede_vira_erro_sem_derrubar(self):
        cliente, _ = self._cliente([requests.ConnectionError("fora do ar")])

        with self.assertRaises(ErroEfi) as erro:
            cliente.token()
        self.assertIn("falha de rede", str(erro.exception))

    def test_resposta_sem_json_valido_e_erro(self):
        cliente, _ = self._cliente(
            [RespostaFalsa(TOKEN), RespostaFalsa(ValueError("sem json"))]
        )

        with self.assertRaises(ErroEfi) as erro:
            cliente.saldo()
        self.assertIn("não é JSON válido", str(erro.exception))


class ComandoImportarEfiTests(BaseImportacaoEfi):
    """O comando é testado com o cliente trocado por um dublê; nenhuma rede."""

    def setUp(self):
        super().setUp()
        self.saida = StringIO()
        self.erros = StringIO()

    def _rodar(self, recebidos=None, enviados=None, **extra):
        opcoes = {
            "conta": self.conta.nome,
            "desde": "2026-11-25",
            "ate": "2026-11-27",
            "stdout": self.saida,
            "stderr": self.erros,
        }
        opcoes.update(extra)
        with patch(
            "financas.management.commands.importar_efi.EfiCliente"
        ) as classe:
            classe.return_value.pix_recebidos.return_value = (
                [self.recebido()] if recebidos is None else recebidos
            )
            classe.return_value.pix_enviados.return_value = (
                [] if enviados is None else enviados
            )
            classe.return_value.saldo.return_value = Decimal("150.00")
            call_command("importar_efi", **opcoes)
            self.classe_cliente = classe

    def test_importa_e_consulta_dia_a_dia(self):
        self._rodar()

        self.assertEqual(Movimento.objects.count(), 1)
        self.assertIn("Conta: Efí", self.saida.getvalue())
        self.assertIn("Criados: 1", self.saida.getvalue())
        chamadas = self.classe_cliente.return_value.pix_recebidos.call_args_list
        self.assertEqual(
            [chamada.args for chamada in chamadas],
            [
                (date(2026, 11, 25), date(2026, 11, 25)),
                (date(2026, 11, 26), date(2026, 11, 26)),
                (date(2026, 11, 27), date(2026, 11, 27)),
            ],
        )

    def test_sem_datas_usa_os_ultimos_sete_dias(self):
        with patch(
            "financas.management.commands.importar_efi.timezone.localdate",
            return_value=date(2026, 11, 28),
        ):
            self._rodar(desde=None, ate=None)

        chamadas = self.classe_cliente.return_value.pix_recebidos.call_args_list
        self.assertEqual(len(chamadas), 7)
        self.assertEqual(chamadas[0].args, (date(2026, 11, 22), date(2026, 11, 22)))
        self.assertEqual(chamadas[-1].args, (date(2026, 11, 28), date(2026, 11, 28)))

    def test_dry_run_nao_grava_e_avisa(self):
        self._rodar(dry_run=True)

        self.assertEqual(Movimento.objects.count(), 0)
        self.assertIn("Simulação", self.saida.getvalue())
        self.assertIn("Seriam criados: 1", self.saida.getvalue())

    def test_conferir_saldo_compara_com_o_app(self):
        self._rodar(conferir_saldo=True, dry_run=True)

        saida = self.saida.getvalue()
        self.assertIn("Saldo no Efí: 150.00", saida)
        self.assertIn("Saldo no app: 0.00", saida)
        self.assertIn("Diferença: 150.00", saida)
        self.classe_cliente.return_value.saldo.assert_called_once_with()

    def test_conta_inexistente_termina_com_erro(self):
        with self.assertRaises(CommandError) as erro:
            self._rodar(conta="Não existe")

        self.assertIn("Conta não encontrada", str(erro.exception))

    def test_corte_do_env_e_respeitado(self):
        paginas = [[self.recebido()], [], []]
        with patch(
            "financas.management.commands.importar_efi.EfiCliente"
        ) as classe:
            classe.return_value.pix_recebidos.side_effect = paginas
            classe.return_value.pix_enviados.return_value = []
            with patch.dict(os.environ, {"EFI_DATA_CORTE": "2026-11-27"}):
                call_command(
                    "importar_efi",
                    conta=self.conta.nome,
                    desde="2026-11-25",
                    ate="2026-11-27",
                    stdout=self.saida,
                    stderr=self.erros,
                )

        self.assertEqual(Movimento.objects.count(), 0)
        self.assertIn("Corte: 27/11/2026", self.saida.getvalue())
        self.assertIn("Pulados: 1", self.saida.getvalue())

    def test_corte_invalido_termina_com_erro(self):
        with patch.dict(os.environ, {"EFI_DATA_CORTE": "27/11/2026"}):
            with self.assertRaises(CommandError) as erro:
                self._rodar()

        self.assertIn("EFI_DATA_CORTE", str(erro.exception))

    def test_desde_depois_de_ate_termina_com_erro(self):
        with self.assertRaises(CommandError):
            self._rodar(desde="2026-11-28")

    def test_data_invalida_termina_com_erro(self):
        with self.assertRaises(CommandError) as erro:
            self._rodar(desde="25/11/2026")

        self.assertIn("--desde inválida", str(erro.exception))

    def test_erro_da_efi_termina_com_erro_sem_derrubar_o_comando(self):
        with patch(
            "financas.management.commands.importar_efi.EfiCliente"
        ) as classe:
            classe.return_value.pix_recebidos.side_effect = ErroEfi("fora do ar")
            with self.assertRaises(CommandError) as erro:
                call_command(
                    "importar_efi",
                    conta=self.conta.nome,
                    desde="2026-11-25",
                    ate="2026-11-27",
                    stdout=self.saida,
                    stderr=self.erros,
                )

        self.assertIn("Efí: fora do ar", str(erro.exception))

    def test_pix_invalido_termina_com_erro_depois_de_importar_o_resto(self):
        paginas = [
            [self.recebido(), self.recebido(endToEndId="", valor="5.00")],
            [],
            [],
        ]
        with patch(
            "financas.management.commands.importar_efi.EfiCliente"
        ) as classe:
            classe.return_value.pix_recebidos.side_effect = paginas
            classe.return_value.pix_enviados.return_value = []
            with self.assertRaises(CommandError) as erro:
                call_command(
                    "importar_efi",
                    conta=self.conta.nome,
                    desde="2026-11-25",
                    ate="2026-11-27",
                    stdout=self.saida,
                    stderr=self.erros,
                )

        self.assertEqual(Movimento.objects.count(), 1)
        self.assertIn("1 Pix recusado", str(erro.exception))
        self.assertIn("endToEndId", self.erros.getvalue())


class EndpointImportarEfiTests(BaseImportacaoEfi):
    """O endpoint do coletor (Fase 2), chamado como o GitHub Actions chamaria."""

    def setUp(self):
        super().setUp()
        self.url = "/tarefas/importar-efi/"
        self.ambiente = patch.dict(
            os.environ,
            {"IMPORT_TOKEN": "tok", "EFI_CONTA": self.conta.nome},
        )
        self.ambiente.start()
        self.addCleanup(self.ambiente.stop)

    def _post(self, corpo, token="tok"):
        return self.client.post(
            self.url,
            data=json.dumps(corpo),
            content_type="application/json",
            headers={"X-Import-Token": token},
        )

    def test_sem_token_ou_token_errado_responde_403(self):
        for token in ("", "outro"):
            with self.subTest(token=token):
                resposta = self._post(
                    {"recebidos": [], "enviados": []}, token=token
                )
                self.assertEqual(resposta.status_code, 403)

    def test_token_nao_configurado_no_app_responde_403(self):
        with patch.dict(os.environ, {"IMPORT_TOKEN": ""}):
            resposta = self._post({"recebidos": [], "enviados": []})

        self.assertEqual(resposta.status_code, 403)

    def test_importa_e_devolve_o_resumo(self):
        resposta = self._post(
            {"recebidos": [self.recebido()], "enviados": [self.enviado()]}
        )

        self.assertEqual(resposta.status_code, 200)
        corpo = resposta.json()
        self.assertTrue(corpo["ok"])
        self.assertEqual(corpo["criados"], 2)
        self.assertEqual(corpo["pulados"], 0)
        self.assertEqual(corpo["erros"], [])
        self.assertEqual(Movimento.objects.count(), 2)

    def test_segunda_chamada_nao_duplica(self):
        corpo = {"recebidos": [self.recebido()], "enviados": []}

        self._post(corpo)
        resposta = self._post(corpo)

        dados = resposta.json()
        self.assertEqual(dados["criados"], 0)
        self.assertEqual(dados["pulados"], 1)
        self.assertEqual(Movimento.objects.count(), 1)

    def test_pix_recusado_volta_com_ok_false_e_o_motivo(self):
        resposta = self._post(
            {"recebidos": [self.recebido(endToEndId="")], "enviados": []}
        )

        self.assertEqual(resposta.status_code, 200)
        corpo = resposta.json()
        self.assertFalse(corpo["ok"])
        self.assertIn("sem endToEndId", corpo["erros"][0]["motivo"])

    def test_corpo_que_nao_e_json_responde_400(self):
        resposta = self.client.post(
            self.url,
            data="{",
            content_type="application/json",
            headers={"X-Import-Token": "tok"},
        )

        self.assertEqual(resposta.status_code, 400)

    def test_corpo_que_nao_e_objeto_responde_400(self):
        resposta = self._post([1, 2])

        self.assertEqual(resposta.status_code, 400)

    def test_recebidos_e_enviados_precisam_ser_listas(self):
        resposta = self._post({"recebidos": {}, "enviados": []})

        self.assertEqual(resposta.status_code, 400)
        self.assertIn("listas", resposta.json()["erro"])

    def test_conta_nao_configurada_responde_500(self):
        with patch.dict(os.environ, {"EFI_CONTA": ""}):
            resposta = self._post({"recebidos": [], "enviados": []})

        self.assertEqual(resposta.status_code, 500)
        self.assertIn("EFI_CONTA", resposta.json()["erro"])

    def test_conta_inexistente_responde_500(self):
        with patch.dict(os.environ, {"EFI_CONTA": "Fantasma"}):
            resposta = self._post({"recebidos": [], "enviados": []})

        self.assertEqual(resposta.status_code, 500)

    def test_corte_do_env_e_respeitado(self):
        with patch.dict(os.environ, {"EFI_DATA_CORTE": "2026-11-27"}):
            resposta = self._post(
                {"recebidos": [self.recebido()], "enviados": []}
            )

        dados = resposta.json()
        self.assertEqual(dados["criados"], 0)
        self.assertEqual(dados["pulados"], 1)
        self.assertEqual(Movimento.objects.count(), 0)
