"""Tela Mês da F3 (2026-11-28): ordem da equação, um "+" e grupos por urgência."""

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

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
    def test_ordem_entradas_previstos_livre(self):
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
        GastoFixo.objects.create(
            descricao="Gasolina",
            natureza=NaturezaGasto.VARIAVEL,
            valor=Decimal("500.00"),
            categoria=self.despesa,
            conta=self.conta,
        )

        corpo = self.abrir().content.decode()
        posicoes = [
            corpo.index(rotulo)
            for rotulo in [
                "Entradas",
                "Gastos previstos",
                "Livre no mês",
            ]
        ]

        self.assertEqual(posicoes, sorted(posicoes))
        self.assertIn("Aluguel", corpo)
        self.assertIn("Gasolina", corpo)
        self.assertIn("Variável", corpo)


class ParcelasTests(BaseMes):
    def cadastrar(self, mes="2027-12", **alteracoes):
        dados = {
            "parcelado-descricao": "Geladeira",
            "parcelado-valor": "72,45",
            "parcelado-dia_vencimento": 31,
            "parcelado-quantidade": 4,
            "parcelado-categoria": self.despesa.pk,
        }
        return self.client.post(reverse("financas:previstos") + f"?mes={mes}",
                                dados | alteracoes)

    def test_pago_e_reabertura_afetam_so_a_parcela_atual(self):
        self.cadastrar(mes=timezone.localdate().strftime("%Y-%m"))
        parcela = Previsto.objects.order_by("vencimento").first()
        for acao, aberto in [("ignorar_previsto", 0), ("reabrir_previsto", Decimal("72.45"))]:
            self.client.post(reverse("financas:" + acao, args=[parcela.pk]))
            inicio = self.client.get(reverse("financas:inicio")).context
            self.assertEqual(inicio["previsto_aberto"], aberto)
            self.assertEqual(inicio["compromissos_planejados"], Decimal("72.45"))
            self.assertEqual(inicio["saldo"], 100)
            self.assertEqual(Previsto.objects.exclude(pk=parcela.pk).filter(
                status=Previsto.Status.ABERTO
            ).count(), 3)

    def test_gasto_unico_por_padrao(self):
        resposta = self.abrir(novo="parcelado")
        self.assertEqual(resposta.context["form_parcelado"]["quantidade"].value(), 1)
        self.cadastrar(**{"parcelado-quantidade": 1})
        self.assertContains(self.abrir(mes="2027-12"), "Geladeira · 1/1")
        self.assertNotContains(self.abrir(mes="2028-01"), "Geladeira")

    def test_parcelas_por_mes(self):
        resposta = self.cadastrar()
        self.assertRedirects(resposta, reverse("financas:previstos") + "?mes=2027-12")
        parcelas = list(Previsto.objects.order_by("vencimento"))
        self.assertEqual([p.vencimento.isoformat() for p in parcelas],
                         ["2027-12-31", "2028-01-31", "2028-02-29", "2028-03-31"])
        self.assertContains(self.abrir(mes="2028-02"), "Geladeira · 3/4")
        self.assertEqual(self.abrir(mes="2028-02").context["total_aberto"], Decimal("72.45"))
        self.assertNotContains(self.abrir(mes="2028-04"), "Geladeira")
        self.assertFalse(Movimento.objects.exists())

    def test_rejeita_dados_invalidos_sem_criar_parcelas(self):
        for campo, valor in [("quantidade", 0), ("dia_vencimento", 32),
                             ("categoria", self.receita.pk), ("valor", "0")]:
            with self.subTest(campo=campo):
                resposta = self.cadastrar(**{"parcelado-" + campo: valor})
                self.assertIn(campo, resposta.context["form_parcelado"].errors)
                self.assertFalse(Previsto.objects.exists())


class UmAdicionarTests(BaseMes):
    def test_um_botao_com_quatro_escolhas(self):
        corpo = self.abrir().content.decode()

        self.assertEqual(corpo.count('class="adicionar-menu"'), 1)
        self.assertNotIn("Gasto avulso", corpo)
        for opcao in ("Entrada", "Gasto fixo", "Gasto variável", "Gasto parcelado"):
            self.assertIn(opcao, corpo)
        self.assertNotIn('class="form-novo"', corpo)

    def test_cada_escolha_abre_o_formulario_certo(self):
        casos = {
            "fixo": 'name="fixo-descricao"',
            "parcelado": 'name="parcelado-quantidade"',
            "variavel": 'name="variavel-descricao"',
            "entrada": 'name="entrada-descricao"',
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
        GastoFixo.objects.create(
            descricao="Gasolina",
            natureza=NaturezaGasto.VARIAVEL,
            valor=Decimal("500.00"),
            categoria=self.despesa,
            conta=self.conta,
        )

        mes = self.abrir()
        home = self.client.get(reverse("financas:inicio"))

        self.assertEqual(mes.context["livre"], Decimal("3500.00"))
        self.assertEqual(home.context["livre"], Decimal("3500.00"))
        corpo = mes.content.decode()
        self.assertIn("R$ 5.000,00 no mês", corpo)
        self.assertIn("R$ 1.500,00 no mês", corpo)
        self.assertIn("Livre no mês <span>R$ 3.500,00</span>", corpo)


class GastoVariavelPrevistoTests(BaseMes):
    """Fluxo de gasto variável como previsto com check + valor pago (2026-12-15)."""

    def test_criar_gasto_variavel_sem_dia_gera_previsto_em_sem_data(self):
        url = reverse("financas:previstos")
        resposta = self.client.post(
            url,
            {
                "variavel-descricao": "Gasolina",
                "variavel-valor": "350,00",
                "variavel-dia_vencimento": "",
                "variavel-categoria": self.despesa.pk,
                "variavel-ativo": "on",
            },
        )

        self.assertRedirects(resposta, url)
        gasto = GastoFixo.objects.get(descricao="Gasolina")
        self.assertEqual(gasto.natureza, NaturezaGasto.VARIAVEL)
        self.assertIsNone(gasto.dia_vencimento)

        previsto = Previsto.objects.get(fixo=gasto)
        self.assertEqual(previsto.natureza, NaturezaGasto.VARIAVEL)
        self.assertIsNone(previsto.vencimento)
        self.assertEqual(previsto.valor, Decimal("350.00"))

        tela = self.abrir()
        grupos = {g["chave"]: g for g in tela.context["grupos_despesa"]}
        self.assertEqual(
            [item.descricao for item in grupos["sem_data"]["itens"]],
            ["Gasolina"],
        )
        self.assertEqual(tela.context["total_aberto"], Decimal("350.00"))

    def test_marcar_variavel_como_pago_exige_valor_e_grava_valor_pago_sem_movimento(self):
        gasto = GastoFixo.objects.create(
            descricao="Ração Estrelinha",
            natureza=NaturezaGasto.VARIAVEL,
            valor=Decimal("200.00"),
            categoria=self.despesa,
            conta=self.conta,
        )
        self.abrir()
        previsto = Previsto.objects.get(fixo=gasto)
        url_pagar = reverse("financas:ignorar_previsto", args=[previsto.pk])

        # Sem valor_pago: não marca e mantém aberto
        self.client.post(url_pagar, {})
        previsto.refresh_from_db()
        self.assertEqual(previsto.status, Previsto.Status.ABERTO)
        self.assertIsNone(previsto.valor_pago)

        # Com valor inválido: não marca
        self.client.post(url_pagar, {"valor_pago": "0,00"})
        previsto.refresh_from_db()
        self.assertEqual(previsto.status, Previsto.Status.ABERTO)

        # Com valor válido: grava valor_pago, marca como pago e não cria Movimento
        self.client.post(url_pagar, {"valor_pago": "245,90"})
        previsto.refresh_from_db()
        self.assertEqual(previsto.status, Previsto.Status.IGNORADO)
        self.assertEqual(previsto.valor, Decimal("200.00"))
        self.assertEqual(previsto.valor_pago, Decimal("245.90"))
        self.assertEqual(previsto.valor_efetivo, Decimal("245.90"))
        self.assertEqual(Movimento.objects.count(), 0)

        # Sai do Falta pagar e atualiza o Livre no mês com o valor real
        tela = self.abrir()
        self.assertEqual(tela.context["total_aberto"], Decimal("0.00"))
        self.assertEqual(tela.context["variaveis_planejados_mes"], Decimal("245.90"))
        corpo = tela.content.decode()
        self.assertIn("R$ 245,90", corpo)
        self.assertIn("estimado R$ 200,00", corpo)

    def test_reabrir_variavel_limpa_valor_pago_e_restaura_estimado(self):
        gasto = GastoFixo.objects.create(
            descricao="Limpeza casa",
            natureza=NaturezaGasto.VARIAVEL,
            valor=Decimal("180.00"),
            categoria=self.despesa,
            conta=self.conta,
        )
        self.abrir()
        previsto = Previsto.objects.get(fixo=gasto)
        self.client.post(
            reverse("financas:ignorar_previsto", args=[previsto.pk]),
            {"valor_pago": "210,00"},
        )

        self.client.post(reverse("financas:reabrir_previsto", args=[previsto.pk]))
        previsto.refresh_from_db()
        self.assertEqual(previsto.status, Previsto.Status.ABERTO)
        self.assertIsNone(previsto.valor_pago)
        self.assertEqual(previsto.valor_efetivo, Decimal("180.00"))

        tela = self.abrir()
        self.assertEqual(tela.context["total_aberto"], Decimal("180.00"))
        self.assertEqual(tela.context["variaveis_planejados_mes"], Decimal("180.00"))

    def test_cadastros_lista_e_edita_gasto_variavel(self):
        gasto = GastoFixo.objects.create(
            descricao="Gasolina",
            natureza=NaturezaGasto.VARIAVEL,
            valor=Decimal("300.00"),
            categoria=self.despesa,
            conta=self.conta,
        )
        self.abrir()

        resp_cad = self.client.get(reverse("financas:cadastros"))
        self.assertContains(resp_cad, "Gastos variáveis")
        self.assertContains(resp_cad, "Sem dia fixo")
        self.assertContains(resp_cad, "Gasolina")

        resp_edit = self.client.post(
            reverse("financas:editar_gasto_fixo", args=[gasto.pk]),
            {
                "fixo-descricao": "Gasolina Uno",
                "fixo-valor": "380,00",
                "fixo-dia_vencimento": "",
                "fixo-categoria": self.despesa.pk,
                "fixo-ativo": "on",
            },
        )
        self.assertRedirects(resp_edit, reverse("financas:previstos"))
        previsto = Previsto.objects.get(fixo=gasto)
        self.assertEqual(previsto.descricao, "Gasolina Uno")
        self.assertEqual(previsto.valor, Decimal("380.00"))
        self.assertIsNone(previsto.vencimento)

    def test_constraint_impede_valor_pago_em_previsto_aberto(self):
        with self.assertRaises(IntegrityError):
            Previsto.objects.create(
                descricao="Teste",
                natureza=NaturezaGasto.VARIAVEL,
                valor=Decimal("100.00"),
                valor_pago=Decimal("90.00"),
                tipo=TipoValor.DESPESA,
                categoria=self.despesa,
                conta=self.conta,
                status=Previsto.Status.ABERTO,
            )

    def test_campo_valor_inline_usa_fonte_1rem_para_evitar_zoom_no_celular(self):
        from pathlib import Path

        css = (
            Path(__file__).resolve().parent
            / "static"
            / "financas"
            / "mes.css"
        ).read_text(encoding="utf-8")
        bloco = css.split(".campo-valor-inline {", 1)[1].split("}", 1)[0]
        self.assertIn("font-size: 1rem;", bloco)
