"""Destinações: planejado mensal de uma categoria (decisão de 2026-11-26).

Dado inventado; nenhum banco real é aberto. A destinação não tem vencimento nem
check: o gasto é a soma dos movimentos da categoria no mês, sem os pagamentos de
compromisso feitos pelo check (`previsto__isnull=True`).
"""

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .destinacoes import (
    atualizar_plano_do_mes,
    garantir_planos_do_mes,
    gastos_por_categoria,
)
from .forms import DestinacaoForm
from .models import (
    Categoria,
    Conta,
    Destinacao,
    EntradaFixa,
    GastoFixo,
    Movimento,
    PlanoDestinacao,
    Previsto,
    TipoValor,
)


class BaseDestinacoes(TestCase):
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
            nome="Gasolina", tipo=TipoValor.DESPESA
        )
        self.outra_despesa = Categoria.objects.create(
            nome="Mercado", tipo=TipoValor.DESPESA
        )
        self.receita = Categoria.objects.create(
            nome="Salário", tipo=TipoValor.RECEITA
        )
        self.client.login(username="teste", password="senha-de-teste")
        self.url = reverse("financas:previstos")
        self.mes = timezone.localdate().replace(day=1)
        self.mes_passado = (self.mes - timedelta(days=1)).replace(day=1)

    def criar_destinacao(self, **extra):
        padrao = {
            "categoria": self.despesa,
            "valor": Decimal("400.00"),
            "ativa": True,
        }
        padrao.update(extra)
        return Destinacao.objects.create(**padrao)

    def criar_movimento(self, valor, **extra):
        padrao = {
            "data": timezone.localdate(),
            "valor": Decimal(valor),
            "tipo": TipoValor.DESPESA,
            "conta": self.conta,
            "categoria": self.despesa,
            "criado_por": self.usuario,
        }
        padrao.update(extra)
        return Movimento.objects.create(**padrao)

    def criar_gasto_fixo(self, **extra):
        padrao = {
            "descricao": "Gasolina",
            "valor": Decimal("400.00"),
            "dia_vencimento": 5,
            "categoria": self.despesa,
            "conta": self.conta,
            "ativo": True,
        }
        padrao.update(extra)
        return GastoFixo.objects.create(**padrao)


class ModeloDestinacaoTests(BaseDestinacoes):
    def test_uma_destinacao_ativa_por_categoria(self):
        self.criar_destinacao()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.criar_destinacao()

    def test_duas_inativas_na_mesma_categoria_sao_permitidas(self):
        self.criar_destinacao(ativa=False)
        self.criar_destinacao(ativa=False)
        self.assertEqual(Destinacao.objects.count(), 2)

    def test_plano_e_unico_por_destinacao_e_mes(self):
        destinacao = self.criar_destinacao()
        PlanoDestinacao.objects.create(
            destinacao=destinacao, competencia=self.mes, valor=Decimal("400.00")
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            PlanoDestinacao.objects.create(
                destinacao=destinacao,
                competencia=self.mes,
                valor=Decimal("500.00"),
            )


class GeracaoDoPlanoTests(BaseDestinacoes):
    def test_gera_um_plano_por_destinacao_ativa_e_idempotente(self):
        self.criar_destinacao()
        self.criar_destinacao(
            categoria=self.outra_despesa, valor=Decimal("200.00")
        )
        self.criar_destinacao(ativa=False)

        garantir_planos_do_mes(self.mes)
        garantir_planos_do_mes(self.mes)

        self.assertEqual(PlanoDestinacao.objects.count(), 2)
        valores = sorted(
            PlanoDestinacao.objects.values_list("valor", flat=True)
        )
        self.assertEqual(valores, [Decimal("200.00"), Decimal("400.00")])

    def test_nao_gera_para_categoria_inativa_fora_do_gasto_ou_receita(self):
        inativa = Categoria.objects.create(
            nome="Antiga", tipo=TipoValor.DESPESA, ativa=False
        )
        fora_do_gasto = Categoria.objects.create(
            nome="Investimento", tipo=TipoValor.DESPESA, entra_no_gasto=False
        )
        self.criar_destinacao(categoria=inativa)
        self.criar_destinacao(categoria=fora_do_gasto)
        self.criar_destinacao(categoria=self.receita)

        garantir_planos_do_mes(self.mes)

        self.assertFalse(PlanoDestinacao.objects.exists())

    def test_editar_o_cadastro_atualiza_o_mes_corrente_e_nao_o_passado(self):
        destinacao = self.criar_destinacao()
        plano_passado = PlanoDestinacao.objects.create(
            destinacao=destinacao,
            competencia=self.mes_passado,
            valor=Decimal("300.00"),
        )
        garantir_planos_do_mes(self.mes)

        destinacao.valor = Decimal("450.00")
        destinacao.save()
        atualizar_plano_do_mes(destinacao, self.mes)

        plano_atual = PlanoDestinacao.objects.get(
            destinacao=destinacao, competencia=self.mes
        )
        plano_passado.refresh_from_db()
        self.assertEqual(plano_atual.valor, Decimal("450.00"))
        self.assertEqual(plano_passado.valor, Decimal("300.00"))


class GastoDaDestinacaoTests(BaseDestinacoes):
    def test_soma_parciais_e_ignora_cancelado_outro_mes_categoria_e_receita(self):
        self.criar_destinacao()
        self.criar_movimento("150.00")
        self.criar_movimento("100.00")
        self.criar_movimento(
            "50.00",
            cancelado=True,
            cancelado_em=timezone.now(),
            cancelado_por=self.usuario,
        )
        self.criar_movimento(
            "30.00", data=self.mes_passado.replace(day=15)
        )
        self.criar_movimento("20.00", categoria=self.outra_despesa)
        self.criar_movimento(
            "10.00", tipo=TipoValor.RECEITA, categoria=self.receita
        )

        gastos = gastos_por_categoria(self.mes)

        self.assertEqual(gastos[self.despesa.pk], Decimal("250.00"))
        # A outra categoria tem o próprio total; não entra no da destinação.
        self.assertEqual(gastos[self.outra_despesa.pk], Decimal("20.00"))
        self.assertNotIn(self.receita.pk, gastos)

    def test_pagamento_de_compromisso_nao_entra_no_gasto_da_destinacao(self):
        self.criar_destinacao()
        pago = self.criar_movimento("150.00")
        Previsto.objects.create(
            descricao="Compromisso",
            valor=Decimal("150.00"),
            vencimento=self.mes.replace(day=28),
            categoria=self.despesa,
            conta=self.conta,
            status=Previsto.Status.PAGO,
            movimento=pago,
        )
        self.criar_movimento("100.00")

        gastos = gastos_por_categoria(self.mes)

        self.assertEqual(gastos[self.despesa.pk], Decimal("100.00"))


class FormularioDestinacaoTests(BaseDestinacoes):
    def test_recusa_categoria_de_receita(self):
        form = DestinacaoForm(
            data={
                "categoria": self.receita.pk,
                "valor": "100,00",
                "ativa": "on",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("categoria", form.errors)

    def test_recusa_categoria_fora_do_gasto(self):
        fora = Categoria.objects.create(
            nome="Investimento", tipo=TipoValor.DESPESA, entra_no_gasto=False
        )
        form = DestinacaoForm(
            data={"categoria": fora.pk, "valor": "100,00", "ativa": "on"}
        )
        self.assertFalse(form.is_valid())
        self.assertIn("categoria", form.errors)

    def test_recusa_segunda_destinacao_ativa_na_categoria(self):
        self.criar_destinacao()
        form = DestinacaoForm(
            data={
                "categoria": self.despesa.pk,
                "valor": "500,00",
                "ativa": "on",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("categoria", form.errors)


class TelaDestinacoesTests(BaseDestinacoes):
    def test_criar_pela_tela_gera_o_plano_do_mes(self):
        resposta = self.client.post(
            self.url,
            {
                "destinacao-categoria": self.despesa.pk,
                "destinacao-valor": "400,00",
                "destinacao-ativa": "on",
            },
        )

        self.assertRedirects(resposta, self.url)
        destinacao = Destinacao.objects.get()
        self.assertEqual(destinacao.categoria, self.despesa)
        self.assertEqual(destinacao.valor, Decimal("400.00"))
        plano = PlanoDestinacao.objects.get()
        self.assertEqual(plano.destinacao, destinacao)
        self.assertEqual(plano.competencia, self.mes)
        self.assertEqual(plano.valor, Decimal("400.00"))
        self.assertTrue(plano.ativo)

    def test_tela_mostra_planejado_gasto_e_resta(self):
        self.criar_destinacao()
        garantir_planos_do_mes(self.mes)
        self.criar_movimento("150.00")

        resposta = self.client.get(self.url)

        item = resposta.context["destinacoes"][0]
        self.assertEqual(item["plano"].valor, Decimal("400.00"))
        self.assertEqual(item["gasto"], Decimal("150.00"))
        self.assertEqual(item["resta"], Decimal("250.00"))
        self.assertEqual(resposta.context["total_destinacoes"], Decimal("400.00"))
        self.assertEqual(
            resposta.context["total_gasto_destinacoes"], Decimal("150.00")
        )
        self.assertEqual(
            resposta.context["total_resta_destinacoes"], Decimal("250.00")
        )
        self.assertContains(resposta, "Gasolina")
        self.assertContains(resposta, "R$ 400,00")
        self.assertContains(resposta, "R$ 150,00")
        self.assertContains(resposta, "R$ 250,00")

    def test_remover_e_devolver_do_mes_nao_apaga_o_plano(self):
        destinacao = self.criar_destinacao()
        garantir_planos_do_mes(self.mes)
        url = reverse(
            "financas:alternar_destinacao_do_mes", args=[destinacao.pk]
        )
        dados = {"mes": f"{self.mes:%Y-%m}"}

        self.client.post(url, dados)
        plano = PlanoDestinacao.objects.get()
        self.assertFalse(plano.ativo)

        resposta = self.client.get(self.url)
        self.assertEqual(resposta.context["total_destinacoes"], Decimal("0.00"))
        # a geração não recria o plano removido
        self.assertEqual(PlanoDestinacao.objects.count(), 1)

        self.client.post(url, dados)
        plano.refresh_from_db()
        self.assertTrue(plano.ativo)
        self.assertEqual(plano.valor, Decimal("400.00"))

    def test_editar_atualiza_o_plano_do_mes_e_nao_o_passado(self):
        destinacao = self.criar_destinacao()
        garantir_planos_do_mes(self.mes)
        passado = PlanoDestinacao.objects.create(
            destinacao=destinacao,
            competencia=self.mes_passado,
            valor=Decimal("300.00"),
        )
        url = reverse("financas:editar_destinacao", args=[destinacao.pk])

        resposta = self.client.post(
            url,
            {
                "destinacao-categoria": self.despesa.pk,
                "destinacao-valor": "450,00",
                "destinacao-ativa": "on",
            },
        )

        self.assertRedirects(resposta, self.url)
        atual = PlanoDestinacao.objects.get(
            destinacao=destinacao, competencia=self.mes
        )
        passado.refresh_from_db()
        self.assertEqual(atual.valor, Decimal("450.00"))
        self.assertEqual(passado.valor, Decimal("300.00"))


class DesativacaoGastoFixoTests(BaseDestinacoes):
    def test_desativar_gasto_fixo_apaga_o_previsto_aberto_do_mes(self):
        gasto = self.criar_gasto_fixo()
        atual = Previsto.objects.create(
            descricao="Gasolina",
            valor=Decimal("400.00"),
            vencimento=self.mes.replace(day=5),
            competencia=self.mes,
            categoria=self.despesa,
            conta=self.conta,
            fixo=gasto,
        )
        passado = Previsto.objects.create(
            descricao="Gasolina",
            valor=Decimal("400.00"),
            vencimento=self.mes_passado.replace(day=5),
            competencia=self.mes_passado,
            categoria=self.despesa,
            conta=self.conta,
            fixo=gasto,
            status=Previsto.Status.IGNORADO,
        )

        resposta = self.client.post(
            reverse("financas:desativar_gasto_fixo", args=[gasto.pk])
        )

        self.assertRedirects(resposta, self.url)
        gasto.refresh_from_db()
        self.assertFalse(gasto.ativo)
        self.assertFalse(Previsto.objects.filter(pk=atual.pk).exists())
        self.assertTrue(Previsto.objects.filter(pk=passado.pk).exists())


class InicioComDestinacoesTests(BaseDestinacoes):
    def test_livre_desconta_compromissos_e_destinacoes(self):
        EntradaFixa.objects.create(
            descricao="Salário",
            valor=Decimal("5000.00"),
            dia_recebimento=5,
            categoria=self.receita,
            conta=self.conta,
        )
        GastoFixo.objects.create(
            descricao="Aluguel",
            valor=Decimal("1800.00"),
            dia_vencimento=10,
            categoria=self.outra_despesa,
            conta=self.conta,
        )
        self.criar_destinacao()
        self.criar_movimento("100.00")

        resposta = self.client.get(reverse("financas:inicio"))

        self.assertEqual(
            resposta.context["entradas_planejadas"], Decimal("5000.00")
        )
        self.assertEqual(
            resposta.context["compromissos_planejados"], Decimal("1800.00")
        )
        self.assertEqual(
            resposta.context["destinacoes_planejadas"], Decimal("400.00")
        )
        self.assertEqual(
            resposta.context["destinacoes_gasto"], Decimal("100.00")
        )
        self.assertEqual(
            resposta.context["destinacoes_resta"], Decimal("300.00")
        )
        self.assertEqual(resposta.context["livre"], Decimal("2800.00"))


class LoginDasAcoesNovasTests(BaseDestinacoes):
    def test_todas_as_acoes_novas_exigem_login(self):
        destinacao = self.criar_destinacao()
        gasto = self.criar_gasto_fixo()
        self.client.logout()
        acoes = [
            (
                "post",
                reverse("financas:desativar_gasto_fixo", args=[gasto.pk]),
            ),
            (
                "get",
                reverse("financas:editar_destinacao", args=[destinacao.pk]),
            ),
            (
                "post",
                reverse(
                    "financas:alternar_destinacao_do_mes",
                    args=[destinacao.pk],
                ),
            ),
        ]
        for metodo, url in acoes:
            with self.subTest(url=url):
                resposta = getattr(self.client, metodo)(url)
                self.assertEqual(resposta.status_code, 302)
                self.assertIn(reverse("financas:login"), resposta.url)
