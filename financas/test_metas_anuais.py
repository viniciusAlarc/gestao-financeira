"""Testes das metas anuais na tela de rotina (2026-12-26).

Metas por perfil real, separadas por ano, com título, descrição opcional,
check de concluída (sem expirar), edição e exclusão. Usuário técnico responde
404 (G9). Dado inventado; nenhum banco real é aberto.
"""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import MetaAnual

SENHA = "senha-de-teste-metas"


class BaseMetasAnuais(TestCase):
    def setUp(self):
        Usuario = get_user_model()
        self.vinicius = Usuario.objects.create_user(
            username="vinicius", password=SENHA, first_name="Vinícius"
        )
        self.esposa = Usuario.objects.create_user(
            username="esposa", password=SENHA, first_name="Ana"
        )
        self.tecnico = Usuario.objects.create_user(
            username="Pluggy", password=SENHA
        )
        self.ano_atual = timezone.localdate().year
        self.client.login(username="vinicius", password=SENHA)


class MetasAnuaisTests(BaseMetasAnuais):
    def test_rotina_mostra_secao_metas_no_ano_atual_por_padrao(self):
        MetaAnual.objects.create(
            dono=self.vinicius,
            ano=self.ano_atual,
            titulo="Ler 12 livros",
            descricao="Um por mês",
        )
        MetaAnual.objects.create(
            dono=self.vinicius,
            ano=self.ano_atual - 1,
            titulo="Correr 5 km",
        )
        MetaAnual.objects.create(
            dono=self.esposa,
            ano=self.ano_atual,
            titulo="Aprender violão",
        )

        resposta = self.client.get(reverse("financas:rotina"))

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Metas anuais")
        self.assertContains(resposta, "Ler 12 livros")
        self.assertContains(resposta, "Um por mês")
        self.assertNotContains(resposta, "Correr 5 km")
        self.assertNotContains(resposta, "Aprender violão")
        self.assertContains(resposta, "0 de 1")

    def test_navegacao_por_ano_mostra_metas_do_ano_escolhido(self):
        ano_anterior = self.ano_atual - 1
        MetaAnual.objects.create(
            dono=self.vinicius,
            ano=ano_anterior,
            titulo="Organizar documentos",
            concluida=True,
            concluida_em=timezone.now(),
        )
        resposta = self.client.get(
            f"{reverse('financas:rotina')}?ano_metas={ano_anterior}"
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Organizar documentos")
        self.assertContains(resposta, "1 de 1")
        self.assertContains(resposta, f"Voltar para {self.ano_atual}")

    def test_criar_meta_com_titulo_e_descricao_opcional(self):
        resposta = self.client.post(
            reverse("financas:criar_meta_anual"),
            {
                "perfil": str(self.vinicius.pk),
                "ano": str(self.ano_atual + 1),
                "titulo": "Viajar para a serra",
                "descricao": "Planejar até junho",
            },
        )
        self.assertRedirects(
            resposta,
            f"{reverse('financas:rotina')}?ano_metas={self.ano_atual + 1}#metas-anuais",
        )
        meta = MetaAnual.objects.get(titulo="Viajar para a serra")
        self.assertEqual(meta.dono, self.vinicius)
        self.assertEqual(meta.ano, self.ano_atual + 1)
        self.assertEqual(meta.descricao, "Planejar até junho")
        self.assertFalse(meta.concluida)
        self.assertIsNone(meta.concluida_em)

    def test_criar_meta_sem_titulo_retorna_400_com_erro(self):
        resposta = self.client.post(
            reverse("financas:criar_meta_anual"),
            {
                "perfil": str(self.vinicius.pk),
                "ano": str(self.ano_atual),
                "titulo": "",
                "descricao": "Só descrição",
            },
        )
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(MetaAnual.objects.count(), 0)
        self.assertContains(resposta, "form-novo", status_code=400)

    def test_criar_meta_no_outro_perfil_real(self):
        resposta = self.client.post(
            reverse("financas:criar_meta_anual"),
            {
                "perfil": str(self.esposa.pk),
                "ano": str(self.ano_atual),
                "titulo": "Fazer curso de fotografia",
                "descricao": "",
            },
        )
        self.assertEqual(resposta.status_code, 302)
        meta = MetaAnual.objects.get(titulo="Fazer curso de fotografia")
        self.assertEqual(meta.dono, self.esposa)

    def test_usuario_tecnico_responde_404_ao_criar_ou_alterar_meta(self):
        resposta_criar = self.client.post(
            reverse("financas:criar_meta_anual"),
            {
                "perfil": str(self.tecnico.pk),
                "ano": str(self.ano_atual),
                "titulo": "Meta inválida",
            },
        )
        self.assertEqual(resposta_criar.status_code, 404)

        meta_tecnico = MetaAnual.objects.create(
            dono=self.tecnico,
            ano=self.ano_atual,
            titulo="Meta técnica",
        )
        for nome in (
            "financas:concluir_meta_anual",
            "financas:desfazer_conclusao_meta_anual",
            "financas:excluir_meta_anual",
        ):
            self.assertEqual(
                self.client.post(reverse(nome, args=[meta_tecnico.pk])).status_code,
                404,
            )
        self.assertEqual(
            self.client.get(
                reverse("financas:editar_meta_anual", args=[meta_tecnico.pk])
            ).status_code,
            404,
        )

    def test_concluir_e_desfazer_meta_via_htmx_e_idempotente(self):
        meta = MetaAnual.objects.create(
            dono=self.vinicius,
            ano=self.ano_atual,
            titulo="Trocar o colchão",
        )
        cabecalhos = {"HX-Request": "true", "HX-Target": "painel-rotina"}

        resposta = self.client.post(
            reverse("financas:concluir_meta_anual", args=[meta.pk]),
            headers=cabecalhos,
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertTemplateUsed(resposta, "_painel_rotina.html")
        meta.refresh_from_db()
        self.assertTrue(meta.concluida)
        self.assertIsNotNone(meta.concluida_em)
        primeiro_momento = meta.concluida_em

        # Idempotente: concluir de novo mantém a data original.
        self.client.post(
            reverse("financas:concluir_meta_anual", args=[meta.pk]),
            headers=cabecalhos,
        )
        meta.refresh_from_db()
        self.assertEqual(meta.concluida_em, primeiro_momento)

        # Desfazer volta para em aberto.
        resposta_desfazer = self.client.post(
            reverse("financas:desfazer_conclusao_meta_anual", args=[meta.pk]),
            headers=cabecalhos,
        )
        self.assertEqual(resposta_desfazer.status_code, 200)
        meta.refresh_from_db()
        self.assertFalse(meta.concluida)
        self.assertIsNone(meta.concluida_em)

    def test_editar_e_excluir_meta(self):
        meta = MetaAnual.objects.create(
            dono=self.vinicius,
            ano=self.ano_atual,
            titulo="Meta antiga",
            descricao="Rascunho",
        )
        resposta_get = self.client.get(
            reverse("financas:editar_meta_anual", args=[meta.pk])
        )
        self.assertEqual(resposta_get.status_code, 200)
        self.assertContains(resposta_get, "Meta antiga")

        resposta_post = self.client.post(
            reverse("financas:editar_meta_anual", args=[meta.pk]),
            {"titulo": "Meta revisada", "descricao": "Detalhe novo"},
        )
        self.assertRedirects(
            resposta_post,
            f"{reverse('financas:rotina')}#metas-anuais",
        )
        meta.refresh_from_db()
        self.assertEqual(meta.titulo, "Meta revisada")
        self.assertEqual(meta.descricao, "Detalhe novo")

        resposta_excluir = self.client.post(
            reverse("financas:excluir_meta_anual", args=[meta.pk])
        )
        self.assertRedirects(
            resposta_excluir,
            f"{reverse('financas:rotina')}#metas-anuais",
        )
        self.assertFalse(MetaAnual.objects.filter(pk=meta.pk).exists())

    def test_metas_abertas_aparecem_antes_das_concluidas(self):
        feita = MetaAnual.objects.create(
            dono=self.vinicius,
            ano=self.ano_atual,
            titulo="Meta concluída",
            concluida=True,
            concluida_em=timezone.now(),
        )
        aberta = MetaAnual.objects.create(
            dono=self.vinicius,
            ano=self.ano_atual,
            titulo="Meta em aberto",
        )
        resposta = self.client.get(reverse("financas:rotina"))
        self.assertEqual(list(resposta.context["metas_anuais"]), [aberta, feita])

    def test_ano_invalido_na_querystring_cai_no_ano_atual(self):
        resposta = self.client.get(
            f"{reverse('financas:rotina')}?ano_metas=abc"
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.context["ano_metas"], self.ano_atual)
