"""Navegação global e textos da F1 da reestruturação de UX (2026-11-28).

A F1 aplica o glossário do documento 06, acrescenta os subtítulos de Mês e
Relatório, leva o "para onde foi" para o Início e cria o botão global de
lançar. O teste confere o HTML que o servidor entrega, sem navegador.
"""

from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Categoria, Conta, Movimento, TipoValor


class BaseNavegacao(TestCase):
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
            nome="Mercado", tipo=TipoValor.DESPESA
        )
        self.client.login(username="teste", password="senha-de-teste")

    def corpo(self, nome):
        return self.client.get(reverse(f"financas:{nome}")).content.decode()


class BotaoLancarTests(BaseNavegacao):
    """O "+ Lançar" aparece em todas as telas autenticadas e aponta o formulário."""

    def test_botao_aparece_nas_telas_principais(self):
        href = f'{reverse("financas:lancamentos")}?novo=1#novo'
        for nome in (
            "inicio",
            "lancamentos",
            "previstos",
            "relatorio",
            "rotina",
            "categorias",
            "contas",
        ):
            with self.subTest(tela=nome):
                corpo = self.corpo(nome)
                self.assertIn('class="lancar-flutuante"', corpo)
                self.assertIn(f'href="{href}"', corpo)

    def test_botao_nao_aparece_sem_login(self):
        self.client.logout()
        corpo = self.client.get(reverse("financas:login")).content.decode()
        self.assertNotIn("lancar-flutuante", corpo)

    def test_formulario_de_lancamento_e_o_alvo_do_botao(self):
        corpo = self.corpo("lancamentos")
        self.assertIn('id="novo"', corpo)

    def test_menus_de_ajustes_e_mais_apontam_para_contas(self):
        corpo = self.corpo("inicio")
        self.assertIn(f'href="{reverse("financas:contas")}"', corpo)


class CelularTests(BaseNavegacao):
    """Regressões da revisão no celular (2026-11-29)."""

    def test_relatorio_do_topo_fica_fora_da_barra_e_no_mais_sem_icone(self):
        corpo = self.corpo("inicio")
        # O link de desktop carrega nav-completo; o Relatório do "Mais" é só texto.
        self.assertIn('class="nav-completo"', corpo)
        self.assertIn(
            f'<a href="{reverse("financas:relatorio")}">Relatório</a>', corpo
        )
        self.assertNotIn("i-relatorio", corpo)
        css = (
            Path(settings.BASE_DIR)
            / "financas"
            / "static"
            / "financas"
            / "navegacao.css"
        ).read_text(encoding="utf-8")
        self.assertIn("@media (max-width: 719px)", css)
        self.assertIn(".navegacao .nav-completo", css)
        self.assertIn("display: none;", css)

    def test_fab_fica_abaixo_do_topo_da_barra(self):
        navegacao = (
            Path(settings.BASE_DIR)
            / "financas"
            / "static"
            / "financas"
            / "navegacao.css"
        ).read_text(encoding="utf-8")
        app = (
            Path(settings.BASE_DIR)
            / "financas"
            / "static"
            / "financas"
            / "app.css"
        ).read_text(encoding="utf-8")
        # O .topo é uma pilha com z-index 10; o FAB usa 5 para o "Mais" cobrir.
        self.assertIn("z-index: 5;", navegacao)
        self.assertIn("z-index: 10;", app)


class MenuSuspensoTests(BaseNavegacao):
    """O menu do topo fecha quando o clique cai fora, no celular e no desktop."""

    def test_menu_fecha_ao_clicar_fora(self):
        corpo = self.corpo("inicio")
        self.assertIn("details.ajustes[open]", corpo)
        self.assertIn("details.mais[open]", corpo)
        self.assertIn("details.adicionar-menu[open]", corpo)
        self.assertIn("menu.open = false;", corpo)


class TextosDeNavegacaoTests(BaseNavegacao):
    """Cada tela anuncia a pergunta que responde, com o glossário novo."""

    def test_mes_anuncia_o_plano_do_mes(self):
        corpo = self.corpo("previstos")
        self.assertIn(
            "Plano do mês: entradas, gastos fixos e gastos variáveis.",
            corpo,
        )

    def test_relatorio_anuncia_para_onde_foi(self):
        corpo = self.corpo("relatorio")
        self.assertIn("Para onde foi o dinheiro deste mês.", corpo)

    def test_inicio_usa_os_rotulos_uniformes(self):
        corpo = self.corpo("inicio")
        self.assertNotIn("Gasto fixo (compromissos)", corpo)
        self.assertNotIn("Gasto variável (destinações)", corpo)
        self.assertIn("Entradas", corpo)
        self.assertIn("gastos fixos", corpo)
        self.assertIn("gastos variáveis", corpo)
        self.assertIn("Livre no mês", corpo)
        self.assertIn("Falta pagar", corpo)
        self.assertIn("Gasto realizado", corpo)
        self.assertIn("Para onde foi", corpo)

    def test_inicio_leva_para_o_relatorio(self):
        Movimento.objects.create(
            data=timezone.localdate(),
            valor=Decimal("30.00"),
            tipo=TipoValor.DESPESA,
            conta=self.conta,
            categoria=self.categoria,
            criado_por=self.usuario,
        )
        corpo = self.corpo("inicio")
        self.assertIn(f'href="{reverse("financas:relatorio")}"', corpo)
        self.assertIn("Ver o relatório completo", corpo)
