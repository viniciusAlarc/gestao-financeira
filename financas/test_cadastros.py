"""Tela de cadastros da F3 (2026-11-28)."""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Categoria, Conta, EntradaFixa, GastoFixo, TipoValor


class BaseCadastros(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user(
            username="teste", password="senha-de-teste"
        )
        self.conta = Conta.objects.create(
            nome="Carteira",
            tipo=Conta.Tipo.CARTEIRA,
            saldo_inicial=Decimal("100.00"),
            padrao=True,
        )
        self.despesa = Categoria.objects.create(
            nome="Moradia", tipo=TipoValor.DESPESA
        )
        self.receita = Categoria.objects.create(
            nome="Salário", tipo=TipoValor.RECEITA
        )
        self.client.login(username="teste", password="senha-de-teste")

    def criar_gasto(self):
        return GastoFixo.objects.create(
            descricao="Aluguel",
            valor=Decimal("1000.00"),
            dia_vencimento=5,
            categoria=self.despesa,
            conta=self.conta,
        )


class CadastrosTests(BaseCadastros):
    def test_exige_login(self):
        self.client.logout()
        resposta = self.client.get(reverse("financas:cadastros"))
        self.assertRedirects(
            resposta,
            f"{reverse('financas:login')}?next={reverse('financas:cadastros')}",
        )

    def test_lista_gastos_e_entradas_com_edicao(self):
        gasto = self.criar_gasto()
        entrada = EntradaFixa.objects.create(
            descricao="Salário",
            valor=Decimal("5000.00"),
            dia_recebimento=5,
            categoria=self.receita,
            conta=self.conta,
        )

        resposta = self.client.get(reverse("financas:cadastros"))

        self.assertContains(resposta, "Aluguel")
        self.assertContains(resposta, "Salário")
        self.assertContains(
            resposta,
            f'href="{reverse("financas:editar_gasto_fixo", args=[gasto.pk])}"',
        )
        self.assertContains(
            resposta,
            f'href="{reverse("financas:editar_entrada_fixa", args=[entrada.pk])}"',
        )

    def test_mes_leva_para_a_tela_de_cadastros(self):
        resposta = self.client.get(reverse("financas:previstos"))
        self.assertContains(
            resposta, f'href="{reverse("financas:cadastros")}"'
        )

    def test_desativar_na_tela_de_cadastros_volta_para_ela(self):
        gasto = self.criar_gasto()

        resposta = self.client.post(
            reverse("financas:desativar_gasto_fixo", args=[gasto.pk]),
            {"voltar": "cadastros"},
        )

        self.assertRedirects(resposta, reverse("financas:cadastros"))
        gasto.refresh_from_db()
        self.assertFalse(gasto.ativo)

    def test_desativar_fora_da_tela_volta_para_o_mes(self):
        gasto = self.criar_gasto()

        resposta = self.client.post(
            reverse("financas:desativar_gasto_fixo", args=[gasto.pk])
        )

        self.assertRedirects(resposta, reverse("financas:previstos"))
        gasto.refresh_from_db()
        self.assertFalse(gasto.ativo)
