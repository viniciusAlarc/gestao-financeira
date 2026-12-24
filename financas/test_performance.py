"""Testes de performance, HTMX parcial no Mês, navegação instantânea e Service Worker."""

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .gastos_fixos import garantir_previstos_do_mes, invalidar_cache_previstos
from .models import (
    Categoria,
    Conta,
    EntradaFixa,
    GastoFixo,
    Movimento,
    NaturezaGasto,
    Previsto,
    Tarefa,
    TipoValor,
)

HEADERS_HTMX_MES = {
    "HTTP_HX_REQUEST": "true",
    "HTTP_HX_TARGET": "painel-mes",
}

HEADERS_HTMX_ROTINA = {
    "HTTP_HX_REQUEST": "true",
    "HTTP_HX_TARGET": "painel-rotina",
}

HEADERS_HTMX_LANCAMENTOS = {
    "HTTP_HX_REQUEST": "true",
    "HTTP_HX_TARGET": "painel-lancamentos",
}

HEADERS_HTMX_LANCAMENTOS_MAIS = {
    "HTTP_HX_REQUEST": "true",
    "HTTP_HX_TARGET": "lancamentos-mais",
}


class BasePerformanceTests(TestCase):
    def setUp(self):
        invalidar_cache_previstos()
        Usuario = get_user_model()
        self.usuario = Usuario.objects.create_user(
            username="vinicius", password="senha-de-teste", first_name="Vinícius"
        )
        self.esposa = Usuario.objects.create_user(
            username="esposa", password="senha-de-teste", first_name="Kethlen"
        )
        self.conta = Conta.objects.create(
            nome="Conta principal",
            tipo=Conta.Tipo.CORRENTE,
            saldo_inicial=Decimal("1000.00"),
            padrao=True,
        )
        self.cat_despesa = Categoria.objects.create(
            nome="Mercado", tipo=TipoValor.DESPESA
        )
        self.cat_receita = Categoria.objects.create(
            nome="Salário", tipo=TipoValor.RECEITA
        )
        self.client.login(username="vinicius", password="senha-de-teste")

    def tearDown(self):
        invalidar_cache_previstos()
        super().tearDown()


class PainelMesHtmxTests(BasePerformanceTests):
    """Tela Mês atualiza por parcial HTMX sem reload nem redirect 302."""

    def test_get_htmx_painel_mes_devolve_so_fragmento_com_vary(self):
        resposta = self.client.get(
            reverse("financas:previstos"), **HEADERS_HTMX_MES
        )
        self.assertEqual(resposta.status_code, 200)
        corpo = resposta.content.decode()
        self.assertIn('id="painel-mes"', corpo)
        self.assertNotIn("<!DOCTYPE html>", corpo)
        vary = resposta.headers.get("Vary", "")
        self.assertIn("HX-Request", vary)
        self.assertIn("HX-Target", vary)

    def test_check_fixo_via_htmx_responde_200_sem_redirect(self):
        hoje = timezone.localdate()
        previsto = Previsto.objects.create(
            descricao="Internet",
            valor=Decimal("120.00"),
            vencimento=hoje,
            competencia=hoje.replace(day=1),
            categoria=self.cat_despesa,
            conta=self.conta,
        )
        url_pagar = reverse("financas:ignorar_previsto", args=[previsto.pk])
        resposta = self.client.post(url_pagar, **HEADERS_HTMX_MES)

        self.assertEqual(resposta.status_code, 200)
        previsto.refresh_from_db()
        self.assertEqual(previsto.status, Previsto.Status.IGNORADO)
        corpo = resposta.content.decode()
        self.assertIn('id="painel-mes"', corpo)
        self.assertNotIn("<!DOCTYPE html>", corpo)
        self.assertIn(f'id="pago-{previsto.pk}" checked', corpo)

        # Reabrir via HTMX também devolve 200 sem redirect
        url_reabrir = reverse("financas:reabrir_previsto", args=[previsto.pk])
        resposta = self.client.post(url_reabrir, **HEADERS_HTMX_MES)
        self.assertEqual(resposta.status_code, 200)
        previsto.refresh_from_db()
        self.assertEqual(previsto.status, Previsto.Status.ABERTO)

    def test_check_variavel_via_htmx_valida_e_atualiza_valor_pago(self):
        hoje = timezone.localdate()
        previsto = Previsto.objects.create(
            descricao="Gasolina",
            natureza=NaturezaGasto.VARIAVEL,
            valor=Decimal("300.00"),
            competencia=hoje.replace(day=1),
            categoria=self.cat_despesa,
            conta=self.conta,
        )
        url_pagar = reverse("financas:ignorar_previsto", args=[previsto.pk])

        # Valor inválido mostra alerta dentro do painel sem redirect
        invalida = self.client.post(
            url_pagar, {"valor_pago": "0,00"}, **HEADERS_HTMX_MES
        )
        self.assertEqual(invalida.status_code, 200)
        self.assertIn('role="alert"', invalida.content.decode())
        previsto.refresh_from_db()
        self.assertEqual(previsto.status, Previsto.Status.ABERTO)

        # Valor válido marca como pago e reflete o valor real
        valida = self.client.post(
            url_pagar, {"valor_pago": "250,00"}, **HEADERS_HTMX_MES
        )
        self.assertEqual(valida.status_code, 200)
        previsto.refresh_from_db()
        self.assertEqual(previsto.status, Previsto.Status.IGNORADO)
        self.assertEqual(previsto.valor_pago, Decimal("250.00"))
        self.assertIn("R$ 250,00", valida.content.decode())


class OrcamentoDeQueriesTests(BasePerformanceTests):
    """Garante baixo número de queries nas telas críticas do dia a dia."""

    def setUp(self):
        super().setUp()
        hoje = timezone.localdate()
        GastoFixo.objects.create(
            descricao="Aluguel",
            valor=Decimal("1500.00"),
            dia_vencimento=5,
            categoria=self.cat_despesa,
            conta=self.conta,
        )
        GastoFixo.objects.create(
            descricao="Combustível",
            natureza=NaturezaGasto.VARIAVEL,
            valor=Decimal("400.00"),
            categoria=self.cat_despesa,
            conta=self.conta,
        )
        EntradaFixa.objects.create(
            descricao="Salário",
            valor=Decimal("5000.00"),
            dia_recebimento=5,
            categoria=self.cat_receita,
            conta=self.conta,
        )
        Movimento.objects.create(
            data=hoje,
            valor=Decimal("85.00"),
            tipo=TipoValor.DESPESA,
            conta=self.conta,
            categoria=self.cat_despesa,
            criado_por=self.usuario,
        )
        self.tarefa = Tarefa.objects.create(
            dono=self.usuario, titulo="Beber água"
        )
        with self.captureOnCommitCallbacks(execute=True):
            garantir_previstos_do_mes(hoje)

    def test_inicio_usa_no_maximo_7_queries(self):
        # 2 auth (session + user) + 5 negócio (Conta, Movimento agregado, top_categorias, Previsto agregado, proximas_contas)
        with self.assertNumQueries(7):
            resposta = self.client.get(reverse("financas:inicio"))
        self.assertEqual(resposta.status_code, 200)

    def test_previstos_completo_usa_no_maximo_6_queries(self):
        # 2 auth + 4 negócio (Conta, Categorias ativas 1x, GastoFixo total_fixos, Previstos do mês 1x)
        with self.assertNumQueries(6):
            resposta = self.client.get(reverse("financas:previstos"))
        self.assertEqual(resposta.status_code, 200)

    def test_previstos_htmx_parcial_usa_no_maximo_5_queries(self):
        # 2 auth + 3 negócio (Conta, tipos de Categoria, Previstos do mês)
        with self.assertNumQueries(5):
            resposta = self.client.get(
                reverse("financas:previstos"), **HEADERS_HTMX_MES
            )
        self.assertEqual(resposta.status_code, 200)

    def test_lancamentos_usa_no_maximo_5_queries(self):
        # 2 auth + 3 negócio (Conta padrão, Categorias ativas 1x, Movimentos do mês)
        with self.assertNumQueries(5):
            resposta = self.client.get(reverse("financas:lancamentos"))
        self.assertEqual(resposta.status_code, 200)

    def test_rotina_usa_no_maximo_5_queries(self):
        # 2 auth + 3 negócio (perfis_reais 1x, Tarefas 1x sem subquery Exists, Conclusoes do mês 1x)
        with self.assertNumQueries(5):
            resposta = self.client.get(reverse("financas:rotina"))
        self.assertEqual(resposta.status_code, 200)
        vary = resposta.headers.get("Vary", "")
        self.assertIn("HX-Request", vary)
        self.assertIn("HX-Target", vary)

    def test_seletor_perfil_da_rotina_usa_htmx(self):
        corpo = self.client.get(reverse("financas:rotina")).content.decode()
        self.assertIn('hx-target="#painel-rotina"', corpo)
        self.assertIn(
            f'hx-get="{reverse("financas:rotina")}?perfil={self.esposa.pk}"',
            corpo,
        )


class ServiceWorkerEAtivosTests(BasePerformanceTests):
    """Service Worker serve da raiz e cacheia só estáticos; navegação tem SWR e UI otimista."""

    def test_service_worker_responde_javascript_sem_cachear_html(self):
        resposta = self.client.get(reverse("financas:service_worker"))
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("application/javascript", resposta["Content-Type"])
        self.assertEqual(resposta["Cache-Control"], "no-cache")
        corpo = resposta.content.decode()
        self.assertIn("/static/financas/", corpo)
        self.assertIn("financas-estaticos-", corpo)

    def test_navegacao_tem_main_id_swr_prefetch_e_ui_otimista(self):
        corpo = self.client.get(reverse("financas:inicio")).content.decode()
        self.assertIn('<main id="conteudo-principal"', corpo)

        estaticos = Path(settings.BASE_DIR) / "financas" / "static" / "financas"
        js = (estaticos / "navegacao.js").read_text(encoding="utf-8")
        self.assertIn("cachePaginas", js)
        self.assertIn("pointerdown", js)
        self.assertIn('serviceWorker.register("/sw.js")', js)
        self.assertIn("salvando", js)

        css = (estaticos / "navegacao.css").read_text(encoding="utf-8")
        self.assertIn("touch-action: manipulation;", css)
        self.assertIn("@keyframes pagina-entrar", css)
        self.assertIn(".previsto.salvando", css)
        self.assertIn("prefers-reduced-motion: reduce", css)

        lancamentos_css = (estaticos / "lancamentos.css").read_text(
            encoding="utf-8"
        )
        self.assertIn("content-visibility: auto;", lancamentos_css)
        self.assertNotIn("window.htmx.process(main)", js)

    def test_sqlite_tem_conn_max_age_e_pragmas_ativos(self):
        self.assertEqual(settings.DATABASES["default"]["CONN_MAX_AGE"], 60)
        with connection.cursor() as cursor:
            cursor.execute("PRAGMA temp_store;")
            temp_store = cursor.fetchone()[0]
            cursor.execute("PRAGMA cache_size;")
            cache_size = cursor.fetchone()[0]
        self.assertEqual(temp_store, 2)  # 2 = MEMORY
        self.assertEqual(cache_size, -16000)


class LancamentosPerformanceEPaginacaoTests(BasePerformanceTests):
    """Lançamentos pagina de 40 em 40 via HTMX e troca de mês sem reload."""

    def _criar_movimentos_no_mes(self, quantidade, dia=None):
        hoje = timezone.localdate()
        mes = hoje.replace(day=1)
        itens = [
            Movimento(
                data=dia or (mes + timedelta(days=i % 20)),
                valor=Decimal("10.00"),
                tipo=TipoValor.DESPESA,
                conta=self.conta,
                categoria=self.cat_despesa,
                descricao=f"Compra {i + 1}",
                criado_por=self.usuario,
            )
            for i in range(quantidade)
        ]
        Movimento.objects.bulk_create(itens)
        return mes

    def test_mes_com_mais_de_40_pagina_e_preserva_total_do_mes(self):
        mes = self._criar_movimentos_no_mes(55)

        resposta = self.client.get(reverse("financas:lancamentos"))

        self.assertEqual(resposta.status_code, 200)
        self.assertTrue(resposta.context["tem_mais"])
        self.assertEqual(resposta.context["proxima_pagina"], 2)
        self.assertEqual(
            resposta.context["total_despesas"], Decimal("550.00")
        )
        total_renderizados = sum(
            len(grupo["itens"]) for grupo in resposta.context["dias"]
        )
        self.assertEqual(total_renderizados, 40)
        corpo = resposta.content.decode()
        self.assertIn("Carregar mais", corpo)
        self.assertIn('id="lancamentos-mais"', corpo)
        self.assertIn(f"mes={mes:%Y-%m}&amp;pagina=2", corpo)

    def test_carregar_mais_via_htmx_usa_3_queries_e_nao_repete_cabecalho_do_dia(self):
        hoje = timezone.localdate()
        dia_unico = hoje.replace(day=1)
        self._criar_movimentos_no_mes(55, dia=dia_unico)

        with self.assertNumQueries(3):
            resposta = self.client.get(
                reverse("financas:lancamentos"),
                {
                    "mes": f"{dia_unico:%Y-%m}",
                    "pagina": "2",
                    "ultimo_dia": dia_unico.isoformat(),
                },
                **HEADERS_HTMX_LANCAMENTOS_MAIS,
            )

        self.assertEqual(resposta.status_code, 200)
        corpo = resposta.content.decode()
        self.assertNotIn("<!DOCTYPE html>", corpo)
        self.assertNotIn("Carregar mais", corpo)
        self.assertIn("dia-continuacao", corpo)
        self.assertNotIn("dia-cabecalho", corpo)
        total_renderizados = sum(
            len(grupo["itens"]) for grupo in resposta.context["dias"]
        )
        self.assertEqual(total_renderizados, 15)
        vary = resposta.headers.get("Vary", "")
        self.assertIn("HX-Request", vary)
        self.assertIn("HX-Target", vary)

    def test_troca_de_mes_via_htmx_devolve_parcial_com_cabecalho_oob_em_3_queries(self):
        mes = self._criar_movimentos_no_mes(5)

        with self.assertNumQueries(3):
            resposta = self.client.get(
                reverse("financas:lancamentos"),
                {"mes": f"{mes:%Y-%m}"},
                **HEADERS_HTMX_LANCAMENTOS,
            )

        self.assertEqual(resposta.status_code, 200)
        corpo = resposta.content.decode()
        self.assertNotIn("<!DOCTYPE html>", corpo)
        self.assertNotIn("formulario-rapido", corpo)
        self.assertIn('id="painel-lancamentos"', corpo)
        self.assertIn('id="cabecalho-lancamentos"', corpo)
        self.assertIn('hx-swap-oob="true"', corpo)
        vary = resposta.headers.get("Vary", "")
        self.assertIn("HX-Request", vary)
        self.assertIn("HX-Target", vary)

    def test_pagina_invalida_cai_na_primeira(self):
        self._criar_movimentos_no_mes(5)

        for valor in ("abc", "0", "-3"):
            resposta = self.client.get(
                reverse("financas:lancamentos"), {"pagina": valor}
            )
            self.assertEqual(resposta.status_code, 200)
            self.assertEqual(
                sum(len(g["itens"]) for g in resposta.context["dias"]), 5
            )
