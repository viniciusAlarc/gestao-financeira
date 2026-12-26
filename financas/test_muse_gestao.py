import os
from unittest.mock import patch
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.utils import timezone

from . import models
from .models import Categoria, Conta, Movimento, Previsto, GastoFixo, EntradaFixa, PlanoDestinacao


class GestaoMuseTests(TestCase):
    url = "/api/muse/management/"

    def setUp(self):
        config = patch.dict(os.environ, MUSE_MANAGEMENT_TOKEN="gestao-ficticia")
        config.start()
        self.addCleanup(config.stop)
        self.client = Client(enforce_csrf_checks=True, HTTP_AUTHORIZATION="Bearer gestao-ficticia")
        self.usuario = get_user_model().objects.create_user("perfil")
        self.conta = Conta.objects.create(nome="Casa", padrao=True)
        self.cat = Categoria.objects.create(nome="Transporte", tipo="despesa")
        self.receita = Categoria.objects.create(nome="Renda", tipo="receita")
        self.hoje = timezone.localdate()
        self.mes = self.hoje.strftime("%Y-%m")
        self.mov = Movimento.objects.create(
            conta=self.conta, categoria=self.cat, tipo="despesa", data=self.hoje,
            valor="22.00", criado_por=self.usuario, descricao="Ônibus",
        )
        self.original = Movimento.objects.values().get()

    def tearDown(self):
        self.assertEqual(Movimento.objects.values().get(), self.original)

    def post(self, **pedido):
        return self.client.post(self.url, pedido, content_type="application/json")

    def aplicar(self, recurso, pk=None, **campos):
        dados = {"recurso": recurso, "campos": campos}
        if pk:
            dados["id"] = pk
        previa = self.post(**dados)
        self.assertEqual(previa.status_code, 200, previa.content)
        resposta = self.post(confirmation=previa.json()["confirmation"])
        self.assertEqual(resposta.status_code, 200, resposta.content)
        return resposta.json().get("id")

    def test_autenticacao_e_metodos(self):
        for cliente in (Client(), Client(HTTP_AUTHORIZATION="Bearer errado")):
            self.assertEqual(cliente.get(self.url).status_code, 401)
            self.assertEqual(cliente.post(self.url).status_code, 401)
        for nome in ("MUSE_TOKEN", "IMPORT_TOKEN", "MUSE_CATEGORY_TOKEN", "MUSE_ROUTINE_TOKEN"):
            with patch.dict(os.environ, {nome: "gestao-ficticia"}):
                self.assertEqual(self.client.get(self.url).status_code, 401)
        self.assertEqual(self.client.delete(self.url).status_code, 405)
        self.assertEqual(self.client.post(self.url, {}).status_code, 415)
        self.assertEqual(self.client.get(self.url, {"month": "abc"}).status_code, 400)

    def test_consulta_mensal_e_bloqueios(self):
        resposta = self.client.get(self.url, {"resource": "lancamentos", "month": self.mes})
        self.assertIn("no-store", resposta["Cache-Control"])
        self.assertEqual(resposta.json()["lancamentos"], [{
            "id": self.mov.pk, "data": str(self.hoje), "descricao": "Ônibus", "tipo": "despesa",
            "conta_id": self.conta.pk, "categoria_id": self.cat.pk, "valor": "22.00",
        }])
        self.assertFalse(self.client.get(self.url, {
            "resource": "lancamentos", "month": "2000-01"
        }).json()["lancamentos"])
        for recurso in ("lancamentos", "movimento", "pagar_previsto", "importar", "admin"):
            self.assertEqual(self.post(recurso=recurso, id=self.mov.pk, campos={"valor": "2"}).status_code, 400)
        self.assertEqual(self.post(recurso="conta", id=self.conta.pk, campos={"saldo": "99"}).status_code, 400)

    def test_previa_vencida_adulterada_ou_desatualizada(self):
        previa = self.post(recurso="conta", id=self.conta.pk, campos={"saldo_inicial": "15"})
        codigo = previa.json()["confirmation"]
        self.conta.refresh_from_db()
        self.assertEqual(self.conta.saldo_inicial, 0)
        self.assertEqual(self.post(confirmation=codigo+"x").status_code, 400)
        with patch("django.core.signing.time.time", return_value=9999999999):
            self.assertEqual(self.post(confirmation=codigo).status_code, 400)
        Conta.objects.filter(pk=self.conta.pk).update(saldo_inicial=50)
        self.assertEqual(self.post(confirmation=codigo).status_code, 409)
        self.conta.refresh_from_db()
        self.assertEqual(self.conta.saldo_inicial, 50)

    def test_contas_categorias_e_perfil(self):
        conta = self.aplicar("conta", nome="Outra", tipo="carteira", saldo_inicial="12,30")
        self.aplicar("conta", conta, padrao=True)
        self.assertEqual(Conta.objects.get(padrao=True).pk, conta)
        cat = self.aplicar("categoria", nome="Mercado", tipo="despesa")
        self.aplicar("categoria", cat, ativa=False)
        self.assertFalse(Categoria.objects.get(pk=cat).ativa)
        self.assertEqual(self.post(recurso="categoria", id=cat, campos={"tipo": "receita"}).status_code, 400)
        self.aplicar("perfil", self.usuario.pk, nome="Novo")
        self.assertEqual(self.client.get(self.url).json()["perfis"][0]["nome"], "Novo")
        self.usuario.is_active = False
        self.usuario.save()
        self.assertEqual(self.post(recurso="perfil", id=self.usuario.pk, campos={"nome": "X"}).status_code, 404)

    def test_fixos_entradas_e_variaveis(self):
        gasto = self.aplicar("fixo", descricao="Internet", valor="55", categoria=self.cat.pk, dia_vencimento=8)
        self.aplicar("fixo", gasto, valor="60")
        self.assertEqual(Previsto.objects.get(fixo_id=gasto).valor, 60)
        self.aplicar("fixo", gasto, ativo=False)
        self.assertFalse(Previsto.objects.filter(fixo_id=gasto).exists())
        self.aplicar("fixo", gasto, ativo=True)
        self.assertTrue(GastoFixo.objects.get(pk=gasto).ativo)
        entrada = self.aplicar("entrada", descricao="Renda", valor="100", categoria=self.receita.pk,
                               dia_recebimento=1)
        self.aplicar("entrada", entrada, valor="120")
        self.assertEqual(EntradaFixa.objects.get().valor, 120)
        self.aplicar("variavel", descricao="Trem", valor="25", categoria=self.cat.pk)
        variavel = Previsto.objects.get(natureza="variavel")
        self.assertEqual(self.post(recurso="previsto", id=variavel.pk, campos={"resolvido": True}).status_code, 400)
        self.aplicar("previsto", variavel.pk, resolvido=True, valor_pago="23")
        variavel.refresh_from_db()
        self.assertEqual(variavel.valor_pago, 23)
        self.aplicar("previsto", variavel.pk, resolvido=False)
        variavel.refresh_from_db()
        self.assertIsNone(variavel.valor_pago)

    def test_parcelas_e_check_sem_movimento(self):
        campos = dict(mes=self.mes, descricao="Móvel", valor="30", quantidade=3,
                      dia_vencimento=20, categoria=self.cat.pk)
        codigo = self.post(recurso="parcelas", campos=campos).json()["confirmation"]
        self.assertFalse(Previsto.objects.exists())
        self.assertEqual(self.post(confirmation=codigo).status_code, 200)
        self.assertEqual(self.post(confirmation=codigo).status_code, 409)
        self.assertEqual(Previsto.objects.count(), 3)
        item = self.client.get(self.url, {"resource": "mes"}).json()["previstos"][0]
        for resolvido in (True, True, False, False):
            self.aplicar("previsto", item["id"], resolvido=resolvido)
        self.assertEqual(Previsto.objects.get(pk=item["id"]).status, "aberto")

    def test_destinacao_e_plano(self):
        pk = self.aplicar("destinacao", categoria=self.cat.pk, valor="40")
        self.aplicar("destinacao", pk, valor="65")
        for ativo in (False, False, True):
            self.aplicar("plano", pk, mes=self.mes, ativo=ativo)
            self.assertEqual(PlanoDestinacao.objects.get().ativo, ativo)

    @skipUnless(hasattr(models, "MetaAnual"), "Recurso de metas anuais ainda não instalado")
    def test_metas_por_perfil(self):
        perfil = self.usuario.pk
        pk = self.aplicar("meta", perfil=perfil, titulo="Ler", ano=self.hoje.year)
        self.aplicar("meta", pk, perfil=perfil, concluida=True)
        self.assertTrue(self.client.get(self.url, {"resource": "metas"}).json()["metas"][0]["concluida"])
        outro = get_user_model().objects.create_user("outro")
        self.assertEqual(self.post(recurso="meta", id=pk, campos={
            "perfil": outro.pk, "excluir": True
        }).status_code, 404)
        self.aplicar("meta", pk, perfil=perfil, excluir=True)
        self.assertFalse(self.client.get(self.url, {"resource": "metas"}).json()["metas"])
