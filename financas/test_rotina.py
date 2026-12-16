"""Rotina diária (2026-11-22): tarefas por pessoa, check que reinicia todo dia
e escrita na rotina do outro perfil.

Desde 2026-11-29 qualquer perfil real (ativo e fora dos usuários técnicos) cria,
edita, exclui e marca tarefa em qualquer rotina; o usuário técnico da importação
não é perfil. Dado inventado; nenhum banco real é aberto.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import ConclusaoTarefa, Tarefa

SENHA = "senha-de-teste-rotina"


class BaseRotina(TestCase):
    def setUp(self):
        Usuario = get_user_model()
        self.vinicius = Usuario.objects.create_user(
            username="vinicius", password=SENHA, first_name="Vinícius"
        )
        self.esposa = Usuario.objects.create_user(
            username="esposa", password=SENHA, first_name="Ana"
        )
        self.tarefa = Tarefa.objects.create(dono=self.vinicius, titulo="Tomar água")
        self.tarefa_dela = Tarefa.objects.create(dono=self.esposa, titulo="Alongar")
        self.client.login(username="vinicius", password=SENHA)

    def url_rotina(self, perfil=None):
        url = reverse("financas:rotina")
        if perfil is None:
            return url
        return f"{url}?perfil={perfil.pk}"

    def concluir(self, tarefa, quando=None):
        return ConclusaoTarefa.objects.create(
            tarefa=tarefa, data=quando or timezone.localdate()
        )


class TelaDaRotinaTests(BaseRotina):
    def test_login_obrigatorio(self):
        self.client.logout()
        resposta = self.client.get(reverse("financas:rotina"))
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta.url.startswith(reverse("financas:login")))

    def test_minhas_tarefas_mostram_formulario_e_nao_as_do_outro(self):
        resposta = self.client.get(self.url_rotina())
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Tomar água")
        self.assertNotContains(resposta, "Alongar")
        self.assertContains(resposta, 'name="titulo"')

    def test_contagem_do_dia(self):
        Tarefa.objects.create(dono=self.vinicius, titulo="Ler")
        self.concluir(self.tarefa)
        resposta = self.client.get(self.url_rotina())
        self.assertEqual(resposta.context["concluidas"], 1)
        self.assertEqual(resposta.context["total"], 2)
        self.assertContains(resposta, "1 de 2</strong> concluídas hoje", html=False)

    def test_rotina_do_outro_abre_com_formulario_e_check(self):
        resposta = self.client.get(self.url_rotina(self.esposa))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Alongar")
        self.assertNotContains(resposta, "Tomar água")
        self.assertContains(resposta, "Você está na rotina de Ana.")
        self.assertContains(resposta, 'name="titulo"')
        self.assertContains(
            resposta,
            reverse("financas:concluir_tarefa", args=[self.tarefa_dela.pk]),
        )
        self.assertContains(
            resposta,
            reverse("financas:editar_tarefa", args=[self.tarefa_dela.pk]),
        )

    def test_esposa_tambem_gerencia_a_rotina_do_outro(self):
        self.client.logout()
        self.client.login(username="esposa", password=SENHA)
        resposta = self.client.get(self.url_rotina(self.vinicius))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Tomar água")
        self.assertContains(resposta, "Você está na rotina de Vinícius.")
        self.assertContains(resposta, 'name="titulo"')
        self.assertContains(
            resposta,
            reverse("financas:concluir_tarefa", args=[self.tarefa.pk]),
        )

    def test_perfil_proprio_abre_minhas_tarefas(self):
        resposta = self.client.get(self.url_rotina(self.vinicius))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Tomar água")
        self.assertContains(resposta, 'name="titulo"')

    def test_perfil_inexistente_responde_404(self):
        for valor in ("999999", "abc", "-1"):
            with self.subTest(valor=valor):
                resposta = self.client.get(
                    f"{reverse('financas:rotina')}?perfil={valor}"
                )
                self.assertEqual(resposta.status_code, 404)

    def test_perfil_sem_nome_aparece_com_username(self):
        get_user_model().objects.create_user(username="sem-nome", password=SENHA)
        resposta = self.client.get(self.url_rotina())
        self.assertContains(resposta, "sem-nome")

    def test_navegacao_tem_link_da_rotina(self):
        resposta = self.client.get(reverse("financas:inicio"))
        self.assertContains(resposta, reverse("financas:rotina"))
        self.assertContains(resposta, "Rotina")


class PerfisReaisTests(BaseRotina):
    """Usuário técnico da importação não é perfil de rotina (2026-11-29)."""

    def criar_tecnico(self):
        tecnico = get_user_model().objects.create(username="Efí")
        tecnico.set_unusable_password()
        tecnico.save(update_fields=["password"])
        return tecnico

    def test_usuario_tecnico_nao_aparece_no_seletor(self):
        self.criar_tecnico()
        resposta = self.client.get(self.url_rotina())
        self.assertNotContains(resposta, "Efí")

    def test_pessoa_real_sem_senha_utilizavel_continua_no_seletor(self):
        """A Kethlen foi criada ativa e sem senha (P3-9); ela é gente, não técnico."""
        kethlen = get_user_model().objects.create(
            username="Kethlen", first_name="Kethlen"
        )
        resposta = self.client.get(self.url_rotina())
        self.assertContains(resposta, "Kethlen")
        resposta = self.client.get(self.url_rotina(kethlen))
        self.assertEqual(resposta.status_code, 200)

    def test_rotina_de_usuario_tecnico_responde_404(self):
        tecnico = self.criar_tecnico()
        resposta = self.client.get(self.url_rotina(tecnico))
        self.assertEqual(resposta.status_code, 404)

    def test_acoes_em_tarefa_de_usuario_tecnico_respondem_404(self):
        tecnico = self.criar_tecnico()
        tarefa = Tarefa.objects.create(dono=tecnico, titulo="Importar extrato")
        self.concluir(tarefa)
        urls = [
            reverse("financas:concluir_tarefa", args=[tarefa.pk]),
            reverse("financas:desfazer_conclusao_tarefa", args=[tarefa.pk]),
            reverse("financas:editar_tarefa", args=[tarefa.pk]),
            reverse("financas:excluir_tarefa", args=[tarefa.pk]),
        ]
        for url in urls:
            with self.subTest(url=url):
                resposta = self.client.post(url)
                self.assertEqual(resposta.status_code, 404)
        self.assertTrue(Tarefa.objects.filter(pk=tarefa.pk).exists())
        self.assertTrue(ConclusaoTarefa.objects.filter(tarefa=tarefa).exists())


class CheckDiarioTests(BaseRotina):
    def test_concluir_cria_registro_de_hoje(self):
        resposta = self.client.post(
            reverse("financas:concluir_tarefa", args=[self.tarefa.pk])
        )
        self.assertRedirects(resposta, reverse("financas:rotina"))
        conclusao = ConclusaoTarefa.objects.get(tarefa=self.tarefa)
        self.assertEqual(conclusao.data, timezone.localdate())
        resposta = self.client.get(self.url_rotina())
        self.assertContains(resposta, "checked")

    def test_concluir_duas_vezes_nao_duplica(self):
        url = reverse("financas:concluir_tarefa", args=[self.tarefa.pk])
        self.client.post(url)
        self.client.post(url)
        self.assertEqual(
            ConclusaoTarefa.objects.filter(tarefa=self.tarefa).count(), 1
        )

    def test_desmarcar_apaga_so_o_dia_de_hoje(self):
        ontem = timezone.localdate() - timedelta(days=1)
        self.concluir(self.tarefa, ontem)
        self.concluir(self.tarefa)
        resposta = self.client.post(
            reverse("financas:desfazer_conclusao_tarefa", args=[self.tarefa.pk])
        )
        self.assertRedirects(resposta, reverse("financas:rotina"))
        self.assertFalse(
            ConclusaoTarefa.objects.filter(
                tarefa=self.tarefa, data=timezone.localdate()
            ).exists()
        )
        self.assertTrue(
            ConclusaoTarefa.objects.filter(tarefa=self.tarefa, data=ontem).exists()
        )

    def test_desmarcar_sem_conclusao_e_idempotente(self):
        resposta = self.client.post(
            reverse("financas:desfazer_conclusao_tarefa", args=[self.tarefa.pk])
        )
        self.assertRedirects(resposta, reverse("financas:rotina"))
        self.assertFalse(ConclusaoTarefa.objects.exists())

    def test_conclusao_de_ontem_nao_aparece_como_hoje(self):
        self.concluir(self.tarefa, timezone.localdate() - timedelta(days=1))
        resposta = self.client.get(self.url_rotina())
        self.assertEqual(resposta.context["concluidas"], 0)
        self.assertFalse(resposta.context["tarefas"][0].concluida_hoje)

    def test_conclui_tarefa_do_outro_e_volta_para_a_rotina_dela(self):
        resposta = self.client.post(
            reverse("financas:concluir_tarefa", args=[self.tarefa_dela.pk])
        )
        self.assertRedirects(
            resposta, f"{reverse('financas:rotina')}?perfil={self.esposa.pk}"
        )
        self.assertTrue(
            ConclusaoTarefa.objects.filter(
                tarefa=self.tarefa_dela, data=timezone.localdate()
            ).exists()
        )

    def test_desmarca_tarefa_do_outro_e_volta_para_a_rotina_dela(self):
        self.concluir(self.tarefa_dela)
        resposta = self.client.post(
            reverse("financas:desfazer_conclusao_tarefa", args=[self.tarefa_dela.pk])
        )
        self.assertRedirects(
            resposta, f"{reverse('financas:rotina')}?perfil={self.esposa.pk}"
        )
        self.assertFalse(
            ConclusaoTarefa.objects.filter(tarefa=self.tarefa_dela).exists()
        )

    def test_acoes_de_check_sao_post(self):
        for nome in ("concluir_tarefa", "desfazer_conclusao_tarefa"):
            with self.subTest(nome=nome):
                resposta = self.client.get(
                    reverse(f"financas:{nome}", args=[self.tarefa.pk])
                )
                self.assertEqual(resposta.status_code, 405)

    def test_conclusao_unica_por_dia_no_banco(self):
        self.concluir(self.tarefa)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.concluir(self.tarefa)


class GerenciarTarefasTests(BaseRotina):
    def test_criar_tarefa_propria(self):
        resposta = self.client.post(
            reverse("financas:rotina"),
            {"titulo": "Meditar", "dias_semana": ["1"]},
        )
        self.assertRedirects(resposta, reverse("financas:rotina"))
        tarefa = Tarefa.objects.get(titulo="Meditar")
        self.assertEqual(tarefa.dono, self.vinicius)

    def test_titulo_vazio_nao_cria_tarefa(self):
        resposta = self.client.post(
            reverse("financas:rotina"), {"titulo": "   "}
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(Tarefa.objects.filter(dono=self.vinicius).count(), 1)
        self.assertIn("titulo", resposta.context["form"].errors)

    def test_titulo_longo_nao_cria_tarefa(self):
        resposta = self.client.post(
            reverse("financas:rotina"), {"titulo": "T" * 121}
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(Tarefa.objects.filter(titulo="T" * 121).exists())

    def test_post_no_perfil_do_outro_cria_tarefa_para_ele(self):
        resposta = self.client.post(
            self.url_rotina(self.esposa),
            {"titulo": "Lavar o cabelo", "dias_semana": ["1"]},
        )
        self.assertRedirects(
            resposta, f"{reverse('financas:rotina')}?perfil={self.esposa.pk}"
        )
        tarefa = Tarefa.objects.get(titulo="Lavar o cabelo")
        self.assertEqual(tarefa.dono, self.esposa)

    def test_editar_tarefa_propria(self):
        resposta = self.client.post(
            reverse("financas:editar_tarefa", args=[self.tarefa.pk]),
            {
                "titulo": "Tomar dois copos de água",
                "dias_semana": ["0", "1", "2", "3", "4", "5", "6"],
            },
        )
        self.assertRedirects(resposta, reverse("financas:rotina"))
        self.tarefa.refresh_from_db()
        self.assertEqual(self.tarefa.titulo, "Tomar dois copos de água")

    def test_editar_tarefa_do_outro_e_voltar_para_a_rotina_dela(self):
        resposta = self.client.get(
            reverse("financas:editar_tarefa", args=[self.tarefa_dela.pk])
        )
        self.assertContains(
            resposta, f"{reverse('financas:rotina')}?perfil={self.esposa.pk}"
        )
        resposta = self.client.post(
            reverse("financas:editar_tarefa", args=[self.tarefa_dela.pk]),
            {
                "titulo": "Alongar por 10 minutos",
                "dias_semana": ["0", "1", "2", "3", "4", "5", "6"],
            },
        )
        self.assertRedirects(
            resposta, f"{reverse('financas:rotina')}?perfil={self.esposa.pk}"
        )
        self.tarefa_dela.refresh_from_db()
        self.assertEqual(self.tarefa_dela.titulo, "Alongar por 10 minutos")

    def test_excluir_tarefa_propria_apaga_historico(self):
        self.concluir(self.tarefa)
        resposta = self.client.post(
            reverse("financas:excluir_tarefa", args=[self.tarefa.pk])
        )
        self.assertRedirects(resposta, reverse("financas:rotina"))
        self.assertFalse(Tarefa.objects.filter(pk=self.tarefa.pk).exists())
        self.assertFalse(ConclusaoTarefa.objects.exists())

    def test_excluir_tarefa_do_outro_e_voltar_para_a_rotina_dela(self):
        resposta = self.client.post(
            reverse("financas:excluir_tarefa", args=[self.tarefa_dela.pk])
        )
        self.assertRedirects(
            resposta, f"{reverse('financas:rotina')}?perfil={self.esposa.pk}"
        )
        self.assertFalse(Tarefa.objects.filter(pk=self.tarefa_dela.pk).exists())

    def test_excluir_exige_post(self):
        resposta = self.client.get(
            reverse("financas:excluir_tarefa", args=[self.tarefa.pk])
        )
        self.assertEqual(resposta.status_code, 405)


class AcoesExigemLoginTests(BaseRotina):
    def test_acoes_redirecionam_anonimo_para_login(self):
        self.client.logout()
        urls = [
            ("get", reverse("financas:rotina")),
            ("post", reverse("financas:concluir_tarefa", args=[self.tarefa.pk])),
            (
                "post",
                reverse("financas:desfazer_conclusao_tarefa", args=[self.tarefa.pk]),
            ),
            ("get", reverse("financas:editar_tarefa", args=[self.tarefa.pk])),
            ("post", reverse("financas:excluir_tarefa", args=[self.tarefa.pk])),
            (
                "post",
                reverse("financas:alterar_nome_perfil", args=[self.vinicius.pk]),
            ),
        ]
        for metodo, url in urls:
            with self.subTest(url=url):
                resposta = getattr(self.client, metodo)(url)
                self.assertEqual(resposta.status_code, 302)
                self.assertTrue(resposta.url.startswith(reverse("financas:login")))


class AlterarNomePerfilTests(BaseRotina):
    def test_alterar_nome_proprio_atualiza_first_name_e_limpa_sobrenome(self):
        self.vinicius.first_name = "Vinícius"
        self.vinicius.last_name = "Apps"
        self.vinicius.save(update_fields=["first_name", "last_name"])

        resposta = self.client.post(
            reverse("financas:alterar_nome_perfil", args=[self.vinicius.pk]),
            {"nome": "  Vinícius  "},
        )
        self.assertRedirects(resposta, reverse("financas:rotina"))
        self.vinicius.refresh_from_db()
        self.assertEqual(self.vinicius.first_name, "Vinícius")
        self.assertEqual(self.vinicius.last_name, "")

    def test_alterar_nome_do_outro_perfil_redireciona_para_a_rotina_dele(self):
        resposta = self.client.post(
            reverse("financas:alterar_nome_perfil", args=[self.esposa.pk]),
            {"nome": "Kethlen"},
        )
        self.assertRedirects(
            resposta, f"{reverse('financas:rotina')}?perfil={self.esposa.pk}"
        )
        self.esposa.refresh_from_db()
        self.assertEqual(self.esposa.first_name, "Kethlen")

    def test_nome_vazio_nao_apaga_nome_atual(self):
        resposta = self.client.post(
            reverse("financas:alterar_nome_perfil", args=[self.vinicius.pk]),
            {"nome": "   "},
        )
        self.assertRedirects(resposta, reverse("financas:rotina"))
        self.vinicius.refresh_from_db()
        self.assertEqual(self.vinicius.first_name, "Vinícius")

    def test_usuario_tecnico_ou_inexistente_responde_404(self):
        tecnico = get_user_model().objects.create_user(username="Pluggy")
        for pk in (tecnico.pk, 999999):
            with self.subTest(pk=pk):
                resposta = self.client.post(
                    reverse("financas:alterar_nome_perfil", args=[pk]),
                    {"nome": "Outro"},
                )
                self.assertEqual(resposta.status_code, 404)

    def test_alterar_nome_exige_post(self):
        resposta = self.client.get(
            reverse("financas:alterar_nome_perfil", args=[self.vinicius.pk])
        )
        self.assertEqual(resposta.status_code, 405)

    def test_migration_preenche_nome_viniciusapps_quando_vazio(self):
        from importlib import import_module

        from django.apps import apps

        mig = import_module("financas.migrations.0014_nome_exibicao_vinicius")
        Usuario = get_user_model()
        conta = Usuario.objects.create_user(username="viniciusapps", password=SENHA)
        self.assertEqual(conta.first_name, "")

        mig.definir_nome_vinicius(apps, None)
        conta.refresh_from_db()
        self.assertEqual(conta.first_name, "Vinícius")

        # Não sobrescreve se o usuário já definiu outro nome
        conta.first_name = "Vini"
        conta.save(update_fields=["first_name"])
        mig.definir_nome_vinicius(apps, None)
        conta.refresh_from_db()
        self.assertEqual(conta.first_name, "Vini")
