"""Categorizar e descrever um lançamento importado (2026-11-29).

A API do Efí não manda o pagador no Pix recebido, então o dono organiza a
categoria e a descrição; valor, data e conta continuam sendo do banco.
"""

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Categoria, Conta, Movimento, TipoValor


class CategorizarMovimentoTests(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user("teste", password="x")
        self.client.force_login(self.usuario)
        self.conta = Conta.objects.create(nome="Efí", saldo_inicial=0)
        self.receita = Categoria.objects.create(
            nome="Transferência", tipo=TipoValor.RECEITA
        )
        self.despesa = Categoria.objects.create(
            nome="Mercado", tipo=TipoValor.DESPESA
        )
        self.nao_categorizado = Categoria.objects.create(
            nome="Não categorizado", tipo=TipoValor.RECEITA
        )
        self.movimento = Movimento.objects.create(
            data=date(2026, 11, 29),
            valor=Decimal("121.33"),
            tipo=TipoValor.RECEITA,
            conta=self.conta,
            categoria=self.nao_categorizado,
            origem=Movimento.Origem.EFI,
            criado_por=self.usuario,
            id_externo="E1",
        )
        self.url = reverse(
            "financas:categorizar_movimento", args=[self.movimento.pk]
        )

    def test_atualiza_categoria_e_descricao_sem_mexer_no_banco(self):
        resposta = self.client.post(
            self.url,
            {
                "categoria": self.receita.pk,
                "descricao": "Transferência da conta antiga",
            },
            follow=True,
        )

        self.movimento.refresh_from_db()
        self.assertEqual(self.movimento.categoria, self.receita)
        self.assertEqual(
            self.movimento.descricao, "Transferência da conta antiga"
        )
        self.assertEqual(self.movimento.valor, Decimal("121.33"))
        self.assertEqual(self.movimento.data, date(2026, 11, 29))
        self.assertEqual(self.movimento.conta, self.conta)
        self.assertContains(resposta, "Categoria e descrição atualizadas")

    def test_nao_aceita_categoria_de_outro_tipo(self):
        self.client.post(
            self.url,
            {"categoria": self.despesa.pk, "descricao": ""},
            follow=True,
        )

        self.movimento.refresh_from_db()
        self.assertEqual(self.movimento.categoria, self.nao_categorizado)

    def test_manual_nao_entra(self):
        manual = Movimento.objects.create(
            data=date(2026, 11, 29),
            valor=Decimal("10.00"),
            tipo=TipoValor.RECEITA,
            conta=self.conta,
            categoria=self.nao_categorizado,
            origem=Movimento.Origem.MANUAL,
            criado_por=self.usuario,
        )

        self.client.post(
            reverse("financas:categorizar_movimento", args=[manual.pk]),
            {"categoria": self.receita.pk},
            follow=True,
        )

        manual.refresh_from_db()
        self.assertEqual(manual.categoria, self.nao_categorizado)

    def test_desfeito_nao_entra(self):
        self.movimento.cancelado = True
        self.movimento.cancelado_em = timezone.now()
        self.movimento.cancelado_por = self.usuario
        self.movimento.save()

        self.client.post(
            self.url, {"categoria": self.receita.pk}, follow=True
        )

        self.movimento.refresh_from_db()
        self.assertEqual(self.movimento.categoria, self.nao_categorizado)

    def test_detalhe_do_importado_mostra_o_formulario(self):
        resposta = self.client.get(
            reverse("financas:editar_movimento", args=[self.movimento.pk])
        )

        self.assertContains(resposta, "Ajuste a categoria e a descrição")
        self.assertContains(resposta, self.url)

    def test_exige_login(self):
        self.client.logout()

        resposta = self.client.post(self.url, {"categoria": self.receita.pk})

        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta.url.startswith(reverse("financas:login")))
