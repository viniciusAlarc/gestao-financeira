"""Testes do endpoint somente leitura do Muse (`/api/muse/financial-summary/`)."""

import os
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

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
    Movimento,
    PlanoDestinacao,
    Previsto,
    TipoValor,
)


class MuseFinancialSummaryTests(TestCase):
    def setUp(self):
        self.url = reverse("financas:muse_financial_summary")
        self.token = "token-teste-muse-somente-leitura"
        self.headers = {"HTTP_AUTHORIZATION": f"Bearer {self.token}"}
        ambiente = patch.dict(os.environ, {"MUSE_TOKEN": self.token})
        ambiente.start()
        self.addCleanup(ambiente.stop)

        self.usuario = get_user_model().objects.create_user("teste")
        self.conta_ativa = Conta.objects.create(
            nome="Conta Principal", saldo_inicial=Decimal("1000.00"), ativa=True
        )
        self.conta_inativa = Conta.objects.create(
            nome="Conta Antiga", saldo_inicial=Decimal("5000.00"), ativa=False
        )
        self.cat_moradia = Categoria.objects.create(
            nome="Moradia", tipo=TipoValor.DESPESA, entra_no_gasto=True
        )
        self.cat_mercado = Categoria.objects.create(
            nome="Mercado", tipo=TipoValor.DESPESA, entra_no_gasto=True
        )
        self.cat_invest = Categoria.objects.create(
            nome="Investimento", tipo=TipoValor.DESPESA, entra_no_gasto=False
        )
        self.cat_salario = Categoria.objects.create(
            nome="Salário", tipo=TipoValor.RECEITA
        )

    def test_sem_header_retorna_401(self):
        resposta = self.client.get(self.url)
        self.assertEqual(resposta.status_code, 401)
        self.assertEqual(resposta.json(), {"erro": "não autorizado"})

    def test_token_errado_retorna_401(self):
        resposta = self.client.get(
            self.url, HTTP_AUTHORIZATION="Bearer token-errado"
        )
        self.assertEqual(resposta.status_code, 401)

    def test_header_sem_bearer_retorna_401(self):
        resposta = self.client.get(self.url, HTTP_AUTHORIZATION=self.token)
        self.assertEqual(resposta.status_code, 401)

    def test_muse_token_vazio_no_ambiente_retorna_401(self):
        with patch.dict(os.environ, {"MUSE_TOKEN": ""}):
            resposta = self.client.get(self.url, **self.headers)
        self.assertEqual(resposta.status_code, 401)

    def test_post_bloqueado_retorna_405(self):
        resposta = self.client.post(self.url, **self.headers)
        self.assertEqual(resposta.status_code, 405)

    def test_resumo_completo_bate_com_regras_da_tela_inicio(self):
        hoje = timezone.localdate()
        mes = hoje.replace(day=1)

        # Receita e despesas do mês corrente
        Movimento.objects.create(
            conta=self.conta_ativa,
            categoria=self.cat_salario,
            tipo=TipoValor.RECEITA,
            valor=Decimal("4000.00"),
            data=hoje,
            descricao="Salário",
            criado_por=self.usuario,
        )
        Movimento.objects.create(
            conta=self.conta_ativa,
            categoria=self.cat_mercado,
            tipo=TipoValor.DESPESA,
            valor=Decimal("300.00"),
            data=hoje,
            descricao="Supermercado",
            criado_por=self.usuario,
        )
        Movimento.objects.create(
            conta=self.conta_ativa,
            categoria=self.cat_moradia,
            tipo=TipoValor.DESPESA,
            valor=Decimal("1200.00"),
            data=hoje,
            descricao="Aluguel",
            criado_por=self.usuario,
        )
        # Categoria fora do gasto (entra no saldo, não entra em expenses.paid)
        Movimento.objects.create(
            conta=self.conta_ativa,
            categoria=self.cat_invest,
            tipo=TipoValor.DESPESA,
            valor=Decimal("500.00"),
            data=hoje,
            descricao="Reserva",
            criado_por=self.usuario,
        )
        # Movimento cancelado não entra em nada
        Movimento.objects.create(
            conta=self.conta_ativa,
            categoria=self.cat_mercado,
            tipo=TipoValor.DESPESA,
            valor=Decimal("999.00"),
            data=hoje,
            cancelado=True,
            cancelado_por=self.usuario,
            cancelado_em=timezone.now(),
            criado_por=self.usuario,
        )

        # Entrada fixa e gastos fixos no mês (um aberto vencendo hoje, um pago)
        Previsto.objects.create(
            competencia=mes,
            descricao="Salário",
            valor=Decimal("5000.00"),
            vencimento=hoje,
            tipo=TipoValor.RECEITA,
            categoria=self.cat_salario,
            conta=self.conta_ativa,
            status=Previsto.Status.ABERTO,
        )
        Previsto.objects.create(
            competencia=mes,
            descricao="Internet",
            valor=Decimal("120.00"),
            vencimento=hoje,
            tipo=TipoValor.DESPESA,
            categoria=self.cat_moradia,
            conta=self.conta_ativa,
            status=Previsto.Status.ABERTO,
        )
        Previsto.objects.create(
            competencia=mes,
            descricao="Aluguel",
            valor=Decimal("1200.00"),
            vencimento=hoje,
            tipo=TipoValor.DESPESA,
            categoria=self.cat_moradia,
            conta=self.conta_ativa,
            status=Previsto.Status.IGNORADO,
        )

        # Destinação (gasto variável) para Mercado: 800 planejados, 300 gastos -> 500 restantes
        dest = Destinacao.objects.create(
            categoria=self.cat_mercado, valor=Decimal("800.00"), ativa=True
        )
        PlanoDestinacao.objects.create(
            destinacao=dest, competencia=mes, valor=Decimal("800.00"), ativo=True
        )

        resposta = self.client.get(self.url, **self.headers)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta["Cache-Control"], "no-store")

        dados = resposta.json()
        self.assertEqual(dados["timezone"], "America/Sao_Paulo")
        self.assertEqual(dados["currency"], "BRL")
        self.assertEqual(dados["period"]["start"], mes.isoformat())

        # Saldo = 1000 + 4000 - 300 - 1200 - 500 = 3000.00 (conta inativa ignorada)
        self.assertEqual(dados["balances"], {"total": "3000.00"})

        # Planejado: entradas 5000, fixos 1320 (120 + 1200), variáveis 800, livre 2880
        self.assertEqual(
            dados["planned_month"],
            {
                "income": "5000.00",
                "fixed_expenses": "1320.00",
                "variable_expenses": "800.00",
                "free": "2880.00",
            },
        )

        # Gasto realizado: 1200 + 300 = 1500 (Investimento fora do gasto); falta pagar: 120 (1 item)
        self.assertEqual(
            dados["expenses"],
            {"paid": "1500.00", "pending": "120.00", "pending_count": 1},
        )

        # Só despesas abertas em pending_payments
        self.assertEqual(
            dados["pending_payments"],
            [
                {
                    "description": "Internet",
                    "category": "Moradia",
                    "due_date": hoje.isoformat(),
                    "amount": "120.00",
                    "status": "due_today",
                }
            ],
        )

        # Categorias ordenadas por valor decrescente; Mercado traz planned e remaining
        self.assertEqual(
            dados["expenses_by_category"],
            [
                {
                    "category": "Moradia",
                    "amount": "1200.00",
                    "percent": "80.0",
                },
                {
                    "category": "Mercado",
                    "amount": "300.00",
                    "percent": "20.0",
                    "planned": "800.00",
                    "remaining": "500.00",
                },
            ],
        )

    def test_status_dos_pendentes_overdue_due_today_e_pending(self):
        hoje = timezone.localdate()
        mes = hoje.replace(day=1)

        Previsto.objects.create(
            competencia=mes,
            descricao="Atrasada",
            valor=Decimal("50.00"),
            vencimento=hoje - timedelta(days=2),
            tipo=TipoValor.DESPESA,
            categoria=self.cat_moradia,
            conta=self.conta_ativa,
            status=Previsto.Status.ABERTO,
        )
        Previsto.objects.create(
            competencia=mes,
            descricao="Hoje",
            valor=Decimal("60.00"),
            vencimento=hoje,
            tipo=TipoValor.DESPESA,
            categoria=self.cat_moradia,
            conta=self.conta_ativa,
            status=Previsto.Status.ABERTO,
        )
        Previsto.objects.create(
            competencia=mes,
            descricao="Futura",
            valor=Decimal("70.00"),
            vencimento=hoje + timedelta(days=3),
            tipo=TipoValor.DESPESA,
            categoria=self.cat_moradia,
            conta=self.conta_ativa,
            status=Previsto.Status.ABERTO,
        )

        resposta = self.client.get(f"{self.url}?section=pending", **self.headers)
        self.assertEqual(resposta.status_code, 200)
        dados = resposta.json()
        self.assertNotIn("expenses_by_category", dados)
        self.assertNotIn("balances", dados)
        self.assertEqual(
            [(p["description"], p["status"]) for p in dados["pending_payments"]],
            [("Atrasada", "overdue"), ("Hoje", "due_today"), ("Futura", "pending")],
        )

    def test_section_categories_retorna_compacto(self):
        hoje = timezone.localdate()
        Movimento.objects.create(
            conta=self.conta_ativa,
            categoria=self.cat_mercado,
            tipo=TipoValor.DESPESA,
            valor=Decimal("250.00"),
            data=hoje,
            criado_por=self.usuario,
        )

        resposta = self.client.get(
            f"{self.url}?section=categories", **self.headers
        )
        self.assertEqual(resposta.status_code, 200)
        dados = resposta.json()
        self.assertNotIn("pending_payments", dados)
        self.assertNotIn("balances", dados)
        self.assertEqual(dados["expenses"], {"paid": "250.00"})
        self.assertEqual(len(dados["expenses_by_category"]), 1)

    def test_section_invalida_retorna_400(self):
        resposta = self.client.get(
            f"{self.url}?section=qualquer", **self.headers
        )
        self.assertEqual(resposta.status_code, 400)

    def test_month_passado_filtra_sem_criar_previstos_retroativos(self):
        GastoFixo.objects.create(
            descricao="Energia",
            valor=Decimal("200.00"),
            dia_vencimento=10,
            categoria=self.cat_moradia,
            conta=self.conta_ativa,
            ativo=True,
        )
        EntradaFixa.objects.create(
            descricao="Salário",
            valor=Decimal("3000.00"),
            dia_recebimento=5,
            categoria=self.cat_salario,
            conta=self.conta_ativa,
            ativo=True,
        )
        Movimento.objects.create(
            conta=self.conta_ativa,
            categoria=self.cat_mercado,
            tipo=TipoValor.DESPESA,
            valor=Decimal("180.00"),
            data=date(2025, 10, 15),
            criado_por=self.usuario,
        )

        resposta = self.client.get(
            f"{self.url}?month=2025-10", **self.headers
        )
        self.assertEqual(resposta.status_code, 200)
        dados = resposta.json()
        self.assertEqual(
            dados["period"], {"start": "2025-10-01", "end": "2025-10-31"}
        )
        self.assertEqual(dados["expenses"]["paid"], "180.00")
        self.assertFalse(
            Previsto.objects.filter(competencia=date(2025, 10, 1)).exists()
        )

    def test_month_invalido_retorna_400(self):
        resposta = self.client.get(
            f"{self.url}?month=2026-13", **self.headers
        )
        self.assertEqual(resposta.status_code, 400)
