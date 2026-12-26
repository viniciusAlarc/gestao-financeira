"""Início da F2 da reestruturação de UX (2026-11-28).

A tela deixa de mostrar cinco blocos com nove números e passa a ter um herói
(saldo), um número de decisão (livre no mês com a conta por extenso), duas
linhas de apoio e a prévia de "para onde foi". O teste confere o contexto e o
HTML entregue, com dado inventado.
"""

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Categoria, Conta, GastoFixo, Movimento, NaturezaGasto, Previsto, TipoValor


class BaseInicio(TestCase):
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
        self.categoria = Categoria.objects.create(
            nome="Mercado", tipo=TipoValor.DESPESA, entra_no_gasto=True
        )
        self.client.login(username="teste", password="senha-de-teste")

    def abrir(self):
        return self.client.get(reverse("financas:inicio"))

    def lancar(self, categoria, valor, data=None):
        return Movimento.objects.create(
            data=data or timezone.localdate(),
            valor=Decimal(valor),
            tipo=TipoValor.DESPESA,
            conta=self.conta,
            categoria=categoria,
            criado_por=self.usuario,
        )

    def criar_previsto(
        self, descricao, valor, dia, tipo=TipoValor.DESPESA, categoria=None
    ):
        mes = timezone.localdate().replace(day=1)
        return Previsto.objects.create(
            descricao=descricao,
            valor=Decimal(valor),
            vencimento=mes + timedelta(days=dia - 1),
            tipo=tipo,
            categoria=categoria or self.categoria,
            conta=self.conta,
        )


class SaldoContasAtivasTests(BaseInicio):
    """Decisão do dono em 2026-11-29: o saldo do Início soma só contas ativas."""

    def test_saldo_detalhado_e_origem_do_lancamento(self):
        outra = Conta.objects.create(nome="Banco teste", saldo_inicial=10)
        movimento = self.lancar(self.categoria, "25")
        movimento.conta = outra
        movimento.save()
        resposta = self.abrir()
        self.assertContains(resposta, "Carteira · R$ 100,00")
        self.assertContains(resposta, "Banco teste · -R$ 15,00")
        self.assertEqual(resposta.context["saldo"], 85)
        self.assertContains(self.client.get(reverse("financas:lancamentos")),
                            "Lançado por teste · Banco teste")

    def test_saldo_ignora_conta_desativada(self):
        antiga = Conta.objects.create(
            nome="Antiga",
            tipo=Conta.Tipo.CORRENTE,
            saldo_inicial=Decimal("500.00"),
            ativa=False,
        )
        Movimento.objects.create(
            data=timezone.localdate(),
            valor=Decimal("50.00"),
            tipo=TipoValor.DESPESA,
            conta=antiga,
            categoria=self.categoria,
            criado_por=self.usuario,
        )

        resposta = self.abrir()

        self.assertEqual(resposta.context["saldo"], Decimal("100.00"))

    def test_saldo_soma_conta_ativa(self):
        self.lancar(self.categoria, "20.00")

        self.assertEqual(self.abrir().context["saldo"], Decimal("80.00"))

    def test_saldo_sem_botao_atualizar_agora(self):
        """Pedido do dono em 2026-12-16: a Pluggy atualiza sozinha; o botão saiu do Início."""
        resposta = self.abrir()

        self.assertNotContains(resposta, "Atualizar agora")
        self.assertNotContains(resposta, reverse("financas:atualizar_pluggy"))


class ContaDoLivreTests(BaseInicio):
    def test_livre_mostra_entradas_menos_fixos_menos_variaveis(self):
        receita = Categoria.objects.create(
            nome="Salário", tipo=TipoValor.RECEITA
        )
        self.criar_previsto(
            "Salário",
            "5000.00",
            5,
            tipo=TipoValor.RECEITA,
            categoria=receita,
        )
        self.criar_previsto("Aluguel", "1000.00", 5)
        GastoFixo.objects.create(
            descricao="Gasolina",
            natureza=NaturezaGasto.VARIAVEL,
            valor=Decimal("500.00"),
            categoria=self.categoria,
            conta=self.conta,
        )

        resposta = self.abrir()

        self.assertEqual(resposta.context["livre"], Decimal("3500.00"))
        self.assertEqual(resposta.context["previsto_aberto"], Decimal("1500.00"))
        self.assertEqual(resposta.context["qtd_aberta"], 2)
        corpo = resposta.content.decode()
        self.assertIn("Livre no mês", corpo)
        self.assertIn("R$ 3.500,00", corpo)
        self.assertInHTML("<div><dt>Entradas</dt><dd>R$ 5.000,00</dd></div>", corpo)
        self.assertInHTML("<div><dt>− gastos fixos</dt><dd>R$ 1.000,00</dd></div>", corpo)
        self.assertInHTML("<div><dt>− gastos variáveis</dt><dd>R$ 500,00</dd></div>", corpo)


class PreviaCategoriasTests(BaseInicio):
    def test_previa_traz_as_cinco_maiores_com_percentual(self):
        dados = [
            ("Mercado", "300.00"),
            ("Moradia", "200.00"),
            ("Transporte", "100.00"),
            ("Saúde", "50.00"),
            ("Pets", "25.00"),
            ("Lazer", "10.00"),
        ]
        for nome, valor in dados:
            categoria = (
                self.categoria
                if nome == "Mercado"
                else Categoria.objects.create(
                    nome=nome, tipo=TipoValor.DESPESA, entra_no_gasto=True
                )
            )
            self.lancar(categoria, valor)

        resposta = self.abrir()

        top = resposta.context["top_categorias"]
        self.assertEqual(len(top), 5)
        self.assertEqual(
            [item["categoria__nome"] for item in top],
            ["Mercado", "Moradia", "Transporte", "Saúde", "Pets"],
        )
        self.assertEqual(top[0]["total"], Decimal("300.00"))
        self.assertEqual(top[0]["percentual"], Decimal("43.8"))
        corpo = resposta.content.decode()
        self.assertIn("Mercado", corpo)
        self.assertIn("43,8%", corpo)
        self.assertIn('style="width: 43.8%"', corpo)
        self.assertIn("Ver o relatório completo", corpo)


class ProximasContasTests(BaseInicio):
    def test_lista_cinco_abertas_em_ordem_de_vencimento(self):
        for dia in range(1, 7):
            self.criar_previsto(f"Conta {dia}", f"{dia}00.00", dia)

        resposta = self.abrir()

        proximas = resposta.context["proximas_contas"]
        self.assertEqual(len(proximas), 5)
        self.assertEqual(resposta.context["qtd_aberta"], 6)
        self.assertEqual(
            [conta.vencimento.day for conta in proximas], [1, 2, 3, 4, 5]
        )
        self.assertEqual(
            resposta.context["previsto_aberto"], Decimal("2100.00")
        )
        corpo = resposta.content.decode()
        self.assertIn("Conta 1", corpo)
        for conta in proximas:
            verbo = "Venceu" if conta.vencimento < resposta.context["hoje"] else "Vence"
            self.assertIn(f"{verbo} {conta.vencimento:%d/%m}", corpo)


class EstadoVazioTests(BaseInicio):
    def test_sem_dados_mostra_primeiros_passos(self):
        resposta = self.abrir()

        self.assertFalse(resposta.context["tem_dados"])
        corpo = resposta.content.decode()
        self.assertIn("Primeiros passos", corpo)
        self.assertIn(f'href="{reverse("financas:contas")}"', corpo)
        self.assertIn(f'href="{reverse("financas:categorias")}"', corpo)
        self.assertIn(f'href="{reverse("financas:previstos")}"', corpo)
        self.assertIn(f'href="{reverse("financas:lancamentos")}"', corpo)

    def test_primeiros_passos_some_com_um_lancamento(self):
        self.lancar(self.categoria, "30.00")

        resposta = self.abrir()

        self.assertTrue(resposta.context["tem_dados"])
        self.assertNotIn("Primeiros passos", resposta.content.decode())

    def test_bloco_separado_de_gasto_variavel_nao_existe(self):
        GastoFixo.objects.create(
            descricao="Gasolina",
            natureza=NaturezaGasto.VARIAVEL,
            valor=Decimal("500.00"),
            categoria=self.categoria,
            conta=self.conta,
        )

        corpo = self.abrir().content.decode()

        self.assertNotIn('aria-label="Gasto variável"', corpo)
        self.assertIn("gastos variáveis", corpo)
        self.assertIn("Sem data · Variável", corpo)
