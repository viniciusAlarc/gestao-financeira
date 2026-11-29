"""Tela de Contas da F5 (2026-11-28)."""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Categoria, Conta, TipoValor


class BaseContas(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user(
            username="teste", password="senha-de-teste"
        )
        self.categoria = Categoria.objects.create(
            nome="Mercado", tipo=TipoValor.DESPESA
        )
        self.client.login(username="teste", password="senha-de-teste")

    def dados(self, **extra):
        dados = {
            "nome": "Carteira",
            "tipo": Conta.Tipo.CARTEIRA,
            "saldo_inicial": "1.234,56",
            "ativa": "on",
            "padrao": "on",
        }
        dados.update(extra)
        return dados


class ContasTests(BaseContas):
    def test_exige_login(self):
        self.client.logout()
        resposta = self.client.get(reverse("financas:contas"))
        self.assertRedirects(
            resposta,
            f"{reverse('financas:login')}?next={reverse('financas:contas')}",
        )

    def test_cria_conta_com_saldo_brasileiro_e_padrao(self):
        resposta = self.client.post(
            reverse("financas:contas"), self.dados()
        )

        self.assertRedirects(resposta, reverse("financas:contas"))
        conta = Conta.objects.get()
        self.assertEqual(conta.saldo_inicial, Decimal("1234.56"))
        self.assertTrue(conta.padrao)
        self.assertContains(
            self.client.get(reverse("financas:contas")), "Carteira"
        )

    def test_edita_conta(self):
        conta = Conta.objects.create(
            nome="Carteira",
            tipo=Conta.Tipo.CARTEIRA,
            saldo_inicial=Decimal("100.00"),
            padrao=True,
        )
        resposta = self.client.post(
            reverse("financas:editar_conta", args=[conta.pk]),
            self.dados(nome="Banco", tipo=Conta.Tipo.CORRENTE, saldo_inicial="50,00"),
        )

        self.assertRedirects(resposta, reverse("financas:contas"))
        conta.refresh_from_db()
        self.assertEqual(conta.nome, "Banco")
        self.assertEqual(conta.tipo, Conta.Tipo.CORRENTE)
        self.assertEqual(conta.saldo_inicial, Decimal("50.00"))

    def test_marcar_padrao_desmarca_a_outra(self):
        antiga = Conta.objects.create(nome="Carteira", padrao=True)
        nova = Conta.objects.create(nome="Banco")

        resposta = self.client.post(
            reverse("financas:marcar_conta_padrao", args=[nova.pk])
        )

        self.assertRedirects(resposta, reverse("financas:contas"))
        antiga.refresh_from_db()
        nova.refresh_from_db()
        self.assertFalse(antiga.padrao)
        self.assertTrue(nova.padrao)

    def test_conta_padrao_precisa_estar_ativa(self):
        resposta = self.client.post(
            reverse("financas:contas"), self.dados(ativa="")
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "A conta padrão precisa estar ativa")
        self.assertFalse(Conta.objects.exists())

    def test_avisos_apontam_para_contas_e_nao_para_o_admin(self):
        for nome in ("lancamentos", "previstos"):
            with self.subTest(tela=nome):
                corpo = self.client.get(
                    reverse(f"financas:{nome}")
                ).content.decode()
                self.assertIn(f'href="{reverse("financas:contas")}"', corpo)
                self.assertNotIn("admin", corpo)
