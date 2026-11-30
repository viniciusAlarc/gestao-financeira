"""Lançamentos da F4 (2026-11-28): lista primeiro, formulário atrás do "+"."""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Categoria, Conta, Movimento, Previsto, TipoValor


class BaseLancamentos(TestCase):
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
            nome="Mercado", tipo=TipoValor.DESPESA
        )
        self.receita = Categoria.objects.create(
            nome="Salário", tipo=TipoValor.RECEITA
        )
        self.fora = Categoria.objects.create(
            nome="Investimento",
            tipo=TipoValor.DESPESA,
            entra_no_gasto=False,
        )
        self.client.login(username="teste", password="senha-de-teste")

    def lancar(
        self,
        categoria=None,
        valor="30.00",
        tipo=TipoValor.DESPESA,
        origem=Movimento.Origem.MANUAL,
        id_externo="",
    ):
        return Movimento.objects.create(
            data=timezone.localdate(),
            valor=Decimal(valor),
            tipo=tipo,
            conta=self.conta,
            categoria=categoria or self.despesa,
            criado_por=self.usuario,
            origem=origem,
            id_externo=id_externo or None,
        )

    def abrir(self, **params):
        return self.client.get(reverse("financas:lancamentos"), params)


class ListaPrimeiroTests(BaseLancamentos):
    def test_lista_vem_primeiro_e_o_formulario_so_abre_com_novo(self):
        resposta = self.abrir()
        self.assertFalse(resposta.context["mostrar_form"])
        self.assertContains(resposta, 'class="lancar-grade"')
        self.assertNotContains(resposta, "lancar-grade--novo")

        resposta = self.abrir(novo=1)
        self.assertTrue(resposta.context["mostrar_form"])
        self.assertContains(resposta, "lancar-grade--novo")
        self.assertContains(resposta, 'id="novo"')

    def test_formulario_tem_tres_campos_e_a_descricao_em_detalhes(self):
        corpo = self.abrir(novo=1).content.decode()

        self.assertIn('name="valor"', corpo)
        self.assertIn('name="categoria"', corpo)
        self.assertIn('name="data"', corpo)
        self.assertIn('class="form-detalhes"', corpo)
        self.assertIn('name="descricao"', corpo)
        self.assertLess(corpo.index('name="valor"'), corpo.index('name="categoria"'))
        self.assertLess(corpo.index('name="categoria"'), corpo.index('name="data"'))
        self.assertLess(
            corpo.index('name="data"'), corpo.index('class="form-detalhes"')
        )

    def test_estado_vazio_aponta_para_o_novo(self):
        corpo = self.abrir().content.decode()
        self.assertIn("Nenhum lançamento neste mês", corpo)
        self.assertIn("novo=1#novo", corpo)

    def test_sem_descricao_nao_repete_a_categoria_na_meta(self):
        self.lancar()

        corpo = self.abrir().content.decode()

        self.assertIn(
            '<span class="movimento-descricao">Mercado</span>', corpo
        )
        self.assertNotIn("Mercado · Lançado por", corpo)
        self.assertIn("Lançado por teste", corpo)

    def test_com_descricao_a_meta_mostra_a_categoria(self):
        movimento = self.lancar()
        movimento.descricao = "Compra do mês"
        movimento.save()

        corpo = self.abrir().content.decode()

        self.assertIn("Compra do mês", corpo)
        self.assertIn("Mercado · Lançado por teste", corpo)


class TotalDoGastoRealizadoTests(BaseLancamentos):
    def test_ignora_categoria_fora_do_gasto(self):
        self.lancar(self.despesa, "30.00")
        self.lancar(self.fora, "100.00")

        resposta = self.abrir()

        self.assertEqual(resposta.context["total_despesas"], Decimal("30.00"))
        corpo = resposta.content.decode()
        self.assertIn("Gasto realizado", corpo)
        self.assertIn("Não inclui categorias fora do gasto", corpo)
        self.assertIn("Investimento", corpo)


class LinhaELinkTests(BaseLancamentos):
    def test_linha_leva_para_edicao_sem_botoes_inline(self):
        movimento = self.lancar()

        corpo = self.abrir().content.decode()

        self.assertIn(
            f'href="{reverse("financas:editar_movimento", args=[movimento.pk])}"',
            corpo,
        )
        self.assertNotIn("movimento-acoes", corpo)


class DetalheDoLancamentoTests(BaseLancamentos):
    def test_importado_explica_e_nao_oferece_desfazer(self):
        movimento = self.lancar(
            origem=Movimento.Origem.INTER, id_externo="abc"
        )

        resposta = self.client.get(
            reverse("financas:editar_movimento", args=[movimento.pk])
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "importado do banco")
        self.assertNotContains(resposta, "Desfazer lançamento")

    def test_previsto_pago_oferece_desfazer(self):
        previsto = Previsto.objects.create(
            descricao="Aluguel",
            valor=Decimal("100.00"),
            vencimento=timezone.localdate(),
            categoria=self.despesa,
            conta=self.conta,
        )
        self.client.post(
            reverse("financas:pagar_previsto", args=[previsto.pk])
        )
        movimento = Movimento.objects.get(previsto=previsto)

        resposta = self.client.get(
            reverse("financas:editar_movimento", args=[movimento.pk])
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "gasto fixo pago")
        self.assertContains(resposta, "Desfazer lançamento")

    def test_edicao_de_manual_tem_desfazer(self):
        movimento = self.lancar()

        resposta = self.client.get(
            reverse("financas:editar_movimento", args=[movimento.pk])
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Desfazer lançamento")
