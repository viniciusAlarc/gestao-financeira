"""Tela Mês da F3 (2026-11-28): ordem da equação, um "+" e grupos por urgência."""

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (
    Categoria,
    Conta,
    Destinacao,
    EntradaFixa,
    GastoFixo,
    Previsto,
    TipoValor,
)


class BaseMes(TestCase):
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

    def abrir(self, **params):
        return self.client.get(reverse("financas:previstos"), params)

    def criar_previsto(
        self, descricao, valor, vencimento, tipo=TipoValor.DESPESA, status=None
    ):
        return Previsto.objects.create(
            descricao=descricao,
            valor=Decimal(valor),
            vencimento=vencimento,
            tipo=tipo,
            categoria=self.receita if tipo == TipoValor.RECEITA else self.despesa,
            conta=self.conta,
            competencia=timezone.localdate().replace(day=1),
            status=status or Previsto.Status.ABERTO,
        )


class OrdemDoMesTests(BaseMes):
    def test_ordem_entradas_fixos_variaveis_livre(self):
        EntradaFixa.objects.create(
            descricao="Salário",
            valor=Decimal("5000.00"),
            dia_recebimento=5,
            categoria=self.receita,
            conta=self.conta,
        )
        GastoFixo.objects.create(
            descricao="Aluguel",
            valor=Decimal("1000.00"),
            dia_vencimento=5,
            categoria=self.despesa,
            conta=self.conta,
        )
        Destinacao.objects.create(
            categoria=self.despesa, valor=Decimal("500.00")
        )

        corpo = self.abrir().content.decode()
        posicoes = [
            corpo.index(rotulo)
            for rotulo in [
                "Entradas",
                "Gastos fixos",
                "Gastos variáveis",
                "Livre no mês",
            ]
        ]

        self.assertEqual(posicoes, sorted(posicoes))


class UmAdicionarTests(BaseMes):
    def test_um_botao_com_quatro_escolhas(self):
        corpo = self.abrir().content.decode()

        self.assertEqual(corpo.count('class="adicionar-menu"'), 1)
        for opcao in ("Entrada", "Gasto fixo", "Gasto variável", "Gasto fixo avulso"):
            self.assertIn(opcao, corpo)
        self.assertNotIn('class="form-novo"', corpo)

    def test_cada_escolha_abre_o_formulario_certo(self):
        casos = {
            "fixo": 'name="fixo-descricao"',
            "variavel": 'name="destinacao-valor"',
            "entrada": 'name="entrada-descricao"',
            "avulso": 'name="descricao"',
        }
        for novo, campo in casos.items():
            with self.subTest(novo=novo):
                corpo = self.abrir(novo=novo).content.decode()
                self.assertIn('form-novo" open', corpo)
                self.assertIn(campo, corpo)


class GruposDeUrgenciaTests(BaseMes):
    def test_agrupa_atrasadas_semana_mais_tarde_e_pagas(self):
        hoje = timezone.localdate()
        self.criar_previsto("Atrasada", "100.00", hoje - timedelta(days=2))
        self.criar_previsto("Hoje", "200.00", hoje)
        self.criar_previsto("Semana", "300.00", hoje + timedelta(days=3))
        self.criar_previsto("Depois", "400.00", hoje + timedelta(days=10))
        self.criar_previsto(
            "Paga",
            "500.00",
            hoje - timedelta(days=1),
            status=Previsto.Status.IGNORADO,
        )

        resposta = self.abrir()
        grupos = {grupo["chave"]: grupo for grupo in resposta.context["grupos_despesa"]}

        self.assertEqual(
            [item.descricao for item in grupos["atrasadas"]["itens"]],
            ["Atrasada"],
        )
        self.assertEqual(
            [item.descricao for item in grupos["semana"]["itens"]],
            ["Hoje", "Semana"],
        )
        self.assertEqual(
            [item.descricao for item in grupos["mais_tarde"]["itens"]],
            ["Depois"],
        )
        self.assertEqual(
            [item.descricao for item in grupos["pagas"]["itens"]],
            ["Paga"],
        )
        corpo = resposta.content.decode()
        for titulo in ("Atrasadas", "Esta semana", "Mais tarde", "Pagas"):
            self.assertIn(titulo, corpo)


class LivreDoMesTests(BaseMes):
    def test_livre_fecha_com_a_home(self):
        EntradaFixa.objects.create(
            descricao="Salário",
            valor=Decimal("5000.00"),
            dia_recebimento=5,
            categoria=self.receita,
            conta=self.conta,
        )
        GastoFixo.objects.create(
            descricao="Aluguel",
            valor=Decimal("1000.00"),
            dia_vencimento=5,
            categoria=self.despesa,
            conta=self.conta,
        )
        Destinacao.objects.create(
            categoria=self.despesa, valor=Decimal("500.00")
        )

        mes = self.abrir()
        home = self.client.get(reverse("financas:inicio"))

        self.assertEqual(mes.context["livre"], Decimal("3500.00"))
        self.assertEqual(home.context["livre"], Decimal("3500.00"))
        corpo = mes.content.decode()
        self.assertIn("R$ 5.000,00 no mês", corpo)
        self.assertIn("R$ 1.000,00 no mês", corpo)
        self.assertIn("R$ 500,00 planejado", corpo)
        self.assertIn("Livre no mês <span>R$ 3.500,00</span>", corpo)
