import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.utils import timezone

from .importacao_pluggy import CATEGORIA_PADRAO
from .models import Categoria, Conta, Movimento, TipoValor


class MuseCategoriasTests(TestCase):
    url = "/api/muse/categorization/"

    def setUp(self):
        ambiente = patch.dict(os.environ, MUSE_CATEGORY_TOKEN="teste-categoria")
        ambiente.start()
        self.addCleanup(ambiente.stop)
        self.client = Client(enforce_csrf_checks=True, HTTP_AUTHORIZATION="Bearer teste-categoria")
        self.padrao = Categoria.objects.create(nome=CATEGORIA_PADRAO, tipo=TipoValor.DESPESA)
        self.destino = Categoria.objects.create(nome="Transporte", tipo=TipoValor.DESPESA)
        self.inativa = Categoria.objects.create(nome="Antiga", tipo=TipoValor.DESPESA, ativa=False)
        self.receita = Categoria.objects.create(nome="Salário", tipo=TipoValor.RECEITA)
        self.mov = Movimento.objects.create(
            conta=Conta.objects.create(nome="Teste", saldo_inicial=0),
            criado_por=get_user_model().objects.create_user("teste"),
            tipo=TipoValor.DESPESA, origem=Movimento.Origem.PLUGGY,
            categoria=self.padrao, valor="12.50", data=timezone.localdate(),
            descricao="Viagem de ônibus",
        )
        self.dados = {"transaction_id": self.mov.pk, "category_id": self.destino.pk}

    def enviar(self, **campos):
        return self.client.post(self.url, self.dados | campos, content_type="application/json")

    def test_consulta_limitada(self):
        resposta = self.client.get(self.url)
        self.assertIn("no-store", resposta["Cache-Control"])
        dados = resposta.json()
        self.assertEqual(dados["transactions"], [{
            "id": self.mov.pk, "tipo": TipoValor.DESPESA, "valor": "12.50",
            "data": str(self.mov.data), "descricao": self.mov.descricao,
        }])
        self.assertEqual({c["id"] for c in dados["categories"]}, {self.destino.pk, self.receita.pk})

    def test_altera_so_categoria_e_nao_sobrescreve(self):
        antes = Movimento.objects.values().get()
        self.assertEqual(self.enviar().json(), self.dados)
        self.assertEqual(Movimento.objects.values().get(), antes | {"categoria_id": self.destino.pk})
        self.assertEqual(self.client.get(self.url).json()["transactions"], [])
        outra = Categoria.objects.create(nome="Outra", tipo=TipoValor.DESPESA)
        self.assertEqual(self.enviar(category_id=outra.pk).status_code, 404)
        self.mov.refresh_from_db()
        self.assertEqual(self.mov.categoria, self.destino)

    def test_manuais_e_cancelados_ficam_fora(self):
        for origem, cancelado in [(Movimento.Origem.MANUAL, False), (Movimento.Origem.PLUGGY, True)]:
            Movimento.objects.filter(pk=self.mov.pk).update(
                origem=origem, cancelado=cancelado,
                cancelado_por=self.mov.criado_por if cancelado else None,
                cancelado_em=timezone.now() if cancelado else None,
            )
            self.assertEqual(self.client.get(self.url).json()["transactions"], [])
            self.assertEqual(self.enviar().status_code, 404)

    def test_rejeita_categoria_invalida_e_campos_extras(self):
        for pk in (self.receita.pk, self.inativa.pk, self.padrao.pk, True, "1", -1):
            self.assertEqual(self.enviar(category_id=pk).status_code, 400)
        self.assertEqual(self.enviar(valor="0").status_code, 400)
        self.assertEqual(self.client.post(self.url, self.dados).status_code, 415)
        self.assertEqual(self.client.delete(self.url).status_code, 405)
        self.mov.refresh_from_db()
        self.assertEqual(self.mov.categoria, self.padrao)

    def test_token_exclusivo(self):
        self.assertEqual(Client().get(self.url).status_code, 401)
        self.assertEqual(self.client.get(self.url, HTTP_AUTHORIZATION="Bearer outro").status_code, 401)
        for chave in ("MUSE_TOKEN", "IMPORT_TOKEN", "MUSE_ROUTINE_TOKEN", "MUSE_CATEGORY_TOKEN"):
            with patch.dict(os.environ, {chave: "" if chave == "MUSE_CATEGORY_TOKEN" else "teste-categoria"}):
                self.assertEqual(self.client.get(self.url).status_code, 401)
                self.assertEqual(self.enviar().status_code, 401)
