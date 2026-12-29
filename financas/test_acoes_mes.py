"""Ações por item na tela Mês e Cadastros: editar, desativar e excluir (2026-12-29)."""

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .gastos_fixos import criar_parcelas, garantir_previstos_do_mes, invalidar_cache_previstos
from .models import (
    Categoria,
    Conta,
    EntradaFixa,
    GastoFixo,
    Movimento,
    NaturezaGasto,
    Previsto,
    TipoValor,
)

HEADERS_HTMX_MES = {
    "HTTP_HX_REQUEST": "true",
    "HTTP_HX_TARGET": "painel-mes",
}


class BaseAcoesMes(TestCase):
    def setUp(self):
        invalidar_cache_previstos()
        self.usuario = get_user_model().objects.create_user(
            username="vinicius", password="senha-de-teste"
        )
        self.conta = Conta.objects.create(
            nome="Carteira",
            tipo=Conta.Tipo.CARTEIRA,
            saldo_inicial=Decimal("500.00"),
            padrao=True,
        )
        self.despesa = Categoria.objects.create(
            nome="Moradia", tipo=TipoValor.DESPESA
        )
        self.despesa_outra = Categoria.objects.create(
            nome="Lazer", tipo=TipoValor.DESPESA
        )
        self.receita = Categoria.objects.create(
            nome="Salário", tipo=TipoValor.RECEITA
        )
        self.client.login(username="vinicius", password="senha-de-teste")

    def tearDown(self):
        invalidar_cache_previstos()
        super().tearDown()


class ExcluirGastoFixoTests(BaseAcoesMes):
    def test_excluir_gasto_fixo_apaga_cadastro_e_previstos_via_htmx(self):
        hoje = timezone.localdate()
        gasto = GastoFixo.objects.create(
            descricao="Academia errada",
            valor=Decimal("120.00"),
            dia_vencimento=10,
            categoria=self.despesa,
            conta=self.conta,
        )
        garantir_previstos_do_mes(hoje)

        resposta = self.client.post(
            reverse("financas:excluir_gasto_fixo", args=[gasto.pk]),
            {"mes": hoje.strftime("%Y-%m")},
            **HEADERS_HTMX_MES,
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(GastoFixo.objects.filter(pk=gasto.pk).exists())
        self.assertFalse(Previsto.objects.filter(fixo_id=gasto.pk).exists())
        corpo = resposta.content.decode()
        self.assertIn('id="painel-mes"', corpo)
        self.assertIn("Gasto fixo excluído: Academia errada.", corpo)

    def test_excluir_gasto_variavel_com_historico_pago_apaga_tudo(self):
        gasto = GastoFixo.objects.create(
            descricao="Gasolina",
            natureza=NaturezaGasto.VARIAVEL,
            valor=Decimal("300.00"),
            categoria=self.despesa,
            conta=self.conta,
        )
        Previsto.objects.create(
            fixo=gasto,
            competencia=date(2026, 11, 1),
            descricao=gasto.descricao,
            natureza=NaturezaGasto.VARIAVEL,
            valor=gasto.valor,
            valor_pago=Decimal("280.00"),
            status=Previsto.Status.IGNORADO,
            categoria=self.despesa,
            conta=self.conta,
        )
        Previsto.objects.create(
            fixo=gasto,
            competencia=date(2026, 12, 1),
            descricao=gasto.descricao,
            natureza=NaturezaGasto.VARIAVEL,
            valor=gasto.valor,
            status=Previsto.Status.ABERTO,
            categoria=self.despesa,
            conta=self.conta,
        )

        resposta = self.client.post(
            reverse("financas:excluir_gasto_fixo", args=[gasto.pk]),
            {"voltar": "cadastros"},
        )

        self.assertRedirects(resposta, reverse("financas:cadastros"))
        self.assertFalse(GastoFixo.objects.filter(pk=gasto.pk).exists())
        self.assertFalse(Previsto.objects.filter(fixo_id=gasto.pk).exists())

    def test_excluir_gasto_fixo_bloqueado_quando_ha_movimento_vinculado(self):
        gasto = GastoFixo.objects.create(
            descricao="Aluguel antigo",
            valor=Decimal("1500.00"),
            dia_vencimento=5,
            categoria=self.despesa,
            conta=self.conta,
        )
        movimento = Movimento.objects.create(
            data=date(2026, 11, 5),
            valor=Decimal("1500.00"),
            tipo=TipoValor.DESPESA,
            conta=self.conta,
            categoria=self.despesa,
            criado_por=self.usuario,
        )
        Previsto.objects.create(
            fixo=gasto,
            competencia=date(2026, 11, 1),
            descricao=gasto.descricao,
            valor=gasto.valor,
            vencimento=date(2026, 11, 5),
            status=Previsto.Status.PAGO,
            movimento=movimento,
            categoria=self.despesa,
            conta=self.conta,
        )

        resposta = self.client.post(
            reverse("financas:excluir_gasto_fixo", args=[gasto.pk]),
            **HEADERS_HTMX_MES,
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertTrue(GastoFixo.objects.filter(pk=gasto.pk).exists())
        self.assertIn("vinculado a lançamento", resposta.content.decode())

    def test_excluir_exige_post_e_login(self):
        gasto = GastoFixo.objects.create(
            descricao="Teste",
            valor=Decimal("50.00"),
            dia_vencimento=5,
            categoria=self.despesa,
            conta=self.conta,
        )
        url = reverse("financas:excluir_gasto_fixo", args=[gasto.pk])
        self.assertEqual(self.client.get(url).status_code, 405)

        self.client.logout()
        resposta = self.client.post(url)
        self.assertRedirects(resposta, f"{reverse('financas:login')}?next={url}")
        self.assertTrue(GastoFixo.objects.filter(pk=gasto.pk).exists())


class EntradaFixaAcoesTests(BaseAcoesMes):
    def test_desativar_entrada_fixa_remove_aberto_e_preserva_historico(self):
        hoje = timezone.localdate()
        entrada = EntradaFixa.objects.create(
            descricao="Freelance",
            valor=Decimal("2000.00"),
            dia_recebimento=10,
            categoria=self.receita,
            conta=self.conta,
        )
        mes_anterior = date(
            hoje.year - 1 if hoje.month == 1 else hoje.year,
            12 if hoje.month == 1 else hoje.month - 1,
            1,
        )
        Previsto.objects.create(
            entrada_fixa=entrada,
            competencia=mes_anterior,
            descricao=entrada.descricao,
            valor=entrada.valor,
            vencimento=mes_anterior.replace(day=10),
            tipo=TipoValor.RECEITA,
            status=Previsto.Status.IGNORADO,
            categoria=self.receita,
            conta=self.conta,
        )
        garantir_previstos_do_mes(hoje)

        resposta = self.client.post(
            reverse("financas:desativar_entrada_fixa", args=[entrada.pk]),
            {"mes": hoje.strftime("%Y-%m")},
            **HEADERS_HTMX_MES,
        )

        self.assertEqual(resposta.status_code, 200)
        entrada.refresh_from_db()
        self.assertFalse(entrada.ativo)
        self.assertFalse(
            Previsto.objects.filter(
                entrada_fixa=entrada, competencia=hoje.replace(day=1)
            ).exists()
        )
        self.assertTrue(
            Previsto.objects.filter(
                entrada_fixa=entrada, competencia=mes_anterior
            ).exists()
        )

    def test_excluir_entrada_fixa_apaga_cadastro_e_previstos(self):
        hoje = timezone.localdate()
        entrada = EntradaFixa.objects.create(
            descricao="Salário errado",
            valor=Decimal("4000.00"),
            dia_recebimento=5,
            categoria=self.receita,
            conta=self.conta,
        )
        garantir_previstos_do_mes(hoje)

        resposta = self.client.post(
            reverse("financas:excluir_entrada_fixa", args=[entrada.pk]),
            {"voltar": "cadastros"},
        )

        self.assertRedirects(resposta, reverse("financas:cadastros"))
        self.assertFalse(EntradaFixa.objects.filter(pk=entrada.pk).exists())
        self.assertFalse(Previsto.objects.filter(entrada_fixa_id=entrada.pk).exists())


class ParcelaEdicaoExclusaoTests(BaseAcoesMes):
    def setUp(self):
        super().setUp()
        criar_parcelas(
            date(2027, 3, 1),
            self.conta,
            {
                "descricao": "Celular",
                "valor": Decimal("250.00"),
                "dia_vencimento": 15,
                "quantidade": 3,
                "categoria": self.despesa,
            },
        )
        self.parcelas = list(Previsto.objects.order_by("vencimento"))

    def test_editar_parcela_altera_so_essa_parcela(self):
        p1 = self.parcelas[0]
        resposta = self.client.post(
            reverse("financas:editar_previsto", args=[p1.pk]),
            {
                "descricao": "Celular corrigido · 1/3",
                "valor": "299,90",
                "vencimento": "2027-03-20",
                "categoria": self.despesa_outra.pk,
            },
        )

        self.assertRedirects(
            resposta, reverse("financas:previstos") + "?mes=2027-03"
        )
        p1.refresh_from_db()
        self.assertEqual(p1.descricao, "Celular corrigido · 1/3")
        self.assertEqual(p1.valor, Decimal("299.90"))
        self.assertEqual(p1.vencimento, date(2027, 3, 20))
        self.assertEqual(p1.categoria, self.despesa_outra)

        # Demais parcelas permanecem intactas
        p2 = Previsto.objects.get(pk=self.parcelas[1].pk)
        self.assertEqual(p2.descricao, "Celular · 2/3")
        self.assertEqual(p2.valor, Decimal("250.00"))

    def test_excluir_parcela_apaga_so_essa_via_htmx(self):
        p1 = self.parcelas[0]
        resposta = self.client.post(
            reverse("financas:excluir_previsto", args=[p1.pk]),
            {"mes": "2027-03"},
            **HEADERS_HTMX_MES,
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(Previsto.objects.filter(pk=p1.pk).exists())
        self.assertEqual(Previsto.objects.count(), 2)
        self.assertIn("Gasto excluído: Celular · 1/3.", resposta.content.decode())

    def test_editar_previsto_de_fixo_redireciona_para_cadastro(self):
        fixo = GastoFixo.objects.create(
            descricao="Internet",
            valor=Decimal("100.00"),
            dia_vencimento=10,
            categoria=self.despesa,
            conta=self.conta,
        )
        garantir_previstos_do_mes()
        previsto = Previsto.objects.get(fixo=fixo)

        resposta = self.client.get(
            reverse("financas:editar_previsto", args=[previsto.pk])
        )
        self.assertRedirects(
            resposta, reverse("financas:editar_gasto_fixo", args=[fixo.pk])
        )

        # Tentar excluir pela rota de parcela é recusado
        recusa = self.client.post(
            reverse("financas:excluir_previsto", args=[previsto.pk]),
            **HEADERS_HTMX_MES,
        )
        self.assertEqual(recusa.status_code, 200)
        self.assertTrue(Previsto.objects.filter(pk=previsto.pk).exists())


class MetadadosFolhaAcoesMesTests(BaseAcoesMes):
    def test_tela_mes_renderiza_folha_botao_e_contagem_de_meses_pagos(self):
        hoje = timezone.localdate()
        gasto = GastoFixo.objects.create(
            descricao="Aluguel",
            valor=Decimal("1800.00"),
            dia_vencimento=5,
            categoria=self.despesa,
            conta=self.conta,
        )
        Previsto.objects.create(
            fixo=gasto,
            competencia=date(2025, 10, 1),
            descricao=gasto.descricao,
            valor=gasto.valor,
            vencimento=date(2025, 10, 5),
            status=Previsto.Status.IGNORADO,
            categoria=self.despesa,
            conta=self.conta,
        )
        Previsto.objects.create(
            fixo=gasto,
            competencia=date(2025, 11, 1),
            descricao=gasto.descricao,
            valor=gasto.valor,
            vencimento=date(2025, 11, 5),
            status=Previsto.Status.IGNORADO,
            categoria=self.despesa,
            conta=self.conta,
        )
        garantir_previstos_do_mes(hoje)

        corpo = self.client.get(reverse("financas:previstos")).content.decode()
        self.assertIn('id="mes-acoes-dialog"', corpo)
        self.assertIn("data-acoes-item", corpo)
        self.assertIn("data-abrir-acoes-item", corpo)
        self.assertIn('data-item-meses-pagos="2"', corpo)
        self.assertIn(
            f'data-item-excluir-url="{reverse("financas:excluir_gasto_fixo", args=[gasto.pk])}"',
            corpo,
        )
        self.assertIn(
            f'data-item-desativar-url="{reverse("financas:desativar_gasto_fixo", args=[gasto.pk])}"',
            corpo,
        )
