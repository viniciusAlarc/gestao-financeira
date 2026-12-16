"""Histórico da rotina (2026-11-27): calendário mensal com quatro níveis de
cor e detalhe do dia.

O dia conta só as tarefas que já existiam nele, pelo `criada_em` no fuso do
app. O histórico de outro perfil nunca entra no calendário do dono (G9).
Dado inventado; nenhum banco real é aberto.
"""

import calendar
from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import ConclusaoTarefa, Tarefa
from .rotina import (
    MAIORIA,
    NENHUMA,
    PARCIAL,
    TODAS,
    calendario_do_mes,
    detalhe_do_dia,
)

SENHA = "senha-de-teste-historico"


class BaseHistorico(TestCase):
    def setUp(self):
        Usuario = get_user_model()
        self.vinicius = Usuario.objects.create_user(
            username="vinicius", password=SENHA, first_name="Vinícius"
        )
        self.esposa = Usuario.objects.create_user(
            username="esposa", password=SENHA, first_name="Ana"
        )
        self.client.login(username="vinicius", password=SENHA)

        self.hoje = timezone.localdate()
        # Um mês inteiro no passado, para os dias 1 a 5 nunca serem futuro.
        self.mes_passado = (
            self.hoje.replace(day=1) - timedelta(days=1)
        ).replace(day=1)
        self.dia1 = self.mes_passado
        self.dia2 = self.mes_passado.replace(day=2)
        self.dia3 = self.mes_passado.replace(day=3)
        self.dia4 = self.mes_passado.replace(day=4)
        self.dia5 = self.mes_passado.replace(day=5)

    def _momento(self, dia):
        return timezone.make_aware(
            datetime.combine(dia, time(9, 0)), timezone.get_current_timezone()
        )

    def criar_tarefa(self, titulo, criada_em, dono=None):
        """Cria a tarefa e recua o `criada_em`, que o auto_now_add prende em hoje."""
        tarefa = Tarefa.objects.create(dono=dono or self.vinicius, titulo=titulo)
        Tarefa.objects.filter(pk=tarefa.pk).update(
            criada_em=self._momento(criada_em)
        )
        tarefa.refresh_from_db()
        return tarefa

    def concluir(self, tarefa, dia):
        return ConclusaoTarefa.objects.create(tarefa=tarefa, data=dia)

    def dia_do_contexto(self, resposta, data):
        for semana in resposta.context["semanas"]:
            for dia in semana:
                if dia is not None and dia.data == data:
                    return dia
        self.fail(f"{data} não apareceu no calendário")

    def url_rotina(self, perfil=None, mes=None, dia=None):
        parametros = []
        if perfil is not None:
            parametros.append(f"perfil={perfil.pk}")
        if mes is not None:
            parametros.append(f"mes={mes:%Y-%m}")
        if dia is not None:
            parametros.append(f"dia={dia:%Y-%m-%d}")
        url = reverse("financas:rotina")
        return f"{url}?{'&'.join(parametros)}" if parametros else url


class CalculoDoCalendarioTests(BaseHistorico):
    def test_dia_sem_conclusao_fica_nenhuma(self):
        self.criar_tarefa("Tomar água", self.dia1)
        dia = self.dia_do_contexto(
            self.client.get(self.url_rotina(mes=self.mes_passado)), self.dia2
        )
        self.assertEqual(dia.total, 1)
        self.assertEqual(dia.concluidas, 0)
        self.assertEqual(dia.nivel, NENHUMA)

    def test_faixas_parcial_maioria_e_todas(self):
        tarefas = [
            self.criar_tarefa(f"Tarefa {indice}", self.dia1)
            for indice in range(4)
        ]
        self.concluir(tarefas[0], self.dia3)
        self.concluir(tarefas[0], self.dia4)
        self.concluir(tarefas[1], self.dia4)
        for tarefa in tarefas:
            self.concluir(tarefa, self.dia5)

        resposta = self.client.get(self.url_rotina(mes=self.mes_passado))
        casos = [
            (self.dia2, 0, NENHUMA),
            (self.dia3, 1, PARCIAL),
            (self.dia4, 2, MAIORIA),
            (self.dia5, 4, TODAS),
        ]
        for data, concluidas, nivel in casos:
            with self.subTest(data=data):
                dia = self.dia_do_contexto(resposta, data)
                self.assertEqual(dia.total, 4)
                self.assertEqual(dia.concluidas, concluidas)
                self.assertEqual(dia.nivel, nivel)

    def test_dia_sem_tarefa_nao_tem_nivel(self):
        self.criar_tarefa("Tomar água", self.dia2)
        dia = self.dia_do_contexto(
            self.client.get(self.url_rotina(mes=self.mes_passado)), self.dia1
        )
        self.assertEqual(dia.total, 0)
        self.assertIsNone(dia.nivel)

    def test_tarefa_criada_depois_nao_conta_no_dia_anterior(self):
        self.criar_tarefa("Tomar água", self.dia3)
        resposta = self.client.get(self.url_rotina(mes=self.mes_passado))
        self.assertEqual(self.dia_do_contexto(resposta, self.dia2).total, 0)
        self.assertEqual(self.dia_do_contexto(resposta, self.dia3).total, 1)

    def test_futuro_fica_sem_nivel_e_sem_link(self):
        self.criar_tarefa("Tomar água", self.dia1)
        mes_futuro = (self.hoje.replace(day=28) + timedelta(days=4)).replace(day=1)
        resposta = self.client.get(self.url_rotina(mes=mes_futuro))
        dias = [dia for semana in resposta.context["semanas"] for dia in semana if dia]
        self.assertTrue(dias)
        for dia in dias:
            with self.subTest(dia=dia.data):
                self.assertTrue(dia.futuro)
                self.assertIsNone(dia.nivel)
                self.assertEqual(dia.link, "")

    def test_so_conta_conclusao_do_proprio_perfil(self):
        self.criar_tarefa("Tomar água", self.dia1)
        dela = self.criar_tarefa("Alongar", self.dia1, dono=self.esposa)
        self.concluir(dela, self.dia2)

        dia = self.dia_do_contexto(
            self.client.get(self.url_rotina(mes=self.mes_passado)), self.dia2
        )
        self.assertEqual(dia.total, 1)
        self.assertEqual(dia.concluidas, 0)

    def test_calendario_do_outro_perfil_mostra_o_dele(self):
        self.criar_tarefa("Tomar água", self.dia1)
        dela = self.criar_tarefa("Alongar", self.dia1, dono=self.esposa)
        self.concluir(dela, self.dia2)

        resposta = self.client.get(
            self.url_rotina(perfil=self.esposa, mes=self.mes_passado)
        )
        dia = self.dia_do_contexto(resposta, self.dia2)
        self.assertEqual(dia.total, 1)
        self.assertEqual(dia.concluidas, 1)
        self.assertEqual(dia.nivel, TODAS)

    def test_criada_em_usa_o_fuso_local(self):
        """23h de Brasília é 02h UTC do dia seguinte: o dia local é que conta."""
        tarefa = Tarefa.objects.create(dono=self.vinicius, titulo="Antes de dormir")
        Tarefa.objects.filter(pk=tarefa.pk).update(
            criada_em=timezone.make_aware(
                datetime.combine(self.dia1, time(23, 0)),
                timezone.get_current_timezone(),
            )
        )
        resposta = self.client.get(self.url_rotina(mes=self.mes_passado))
        self.assertEqual(self.dia_do_contexto(resposta, self.dia1).total, 1)
        self.assertEqual(self.dia_do_contexto(resposta, self.dia2).total, 1)

    def test_mes_anterior_nao_entra_no_mes(self):
        tarefa = self.criar_tarefa("Tomar água", self.mes_passado - timedelta(days=10))
        self.concluir(tarefa, self.mes_passado - timedelta(days=10))
        primeiro_dia = self.hoje.replace(day=1)
        semanas = calendario_do_mes(self.vinicius, primeiro_dia)
        dias = [dia for semana in semanas for dia in semana if dia]
        self.assertTrue(dias)
        for dia in dias:
            self.assertEqual(dia.concluidas, 0)


class TelaDoHistoricoTests(BaseHistorico):
    def test_historico_aparece_na_tela_da_rotina(self):
        resposta = self.client.get(reverse("financas:rotina"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Histórico")
        self.assertContains(resposta, "calendario-rotina")
        self.assertContains(resposta, "Cada dia mostra quantas tarefas")

    def test_mes_pedido_abre_o_calendario_correto(self):
        resposta = self.client.get(self.url_rotina(mes=self.mes_passado))
        self.assertEqual(resposta.context["mes_atual"], self.mes_passado)
        self.assertIn("?mes=", resposta.context["url_mes_anterior"])
        self.assertEqual(
            resposta.context["url_mes_seguinte"], reverse("financas:rotina")
        )

    def test_dia_com_tarefas_tem_link(self):
        self.criar_tarefa("Tomar água", self.dia1)
        resposta = self.client.get(self.url_rotina(mes=self.mes_passado))
        dia = self.dia_do_contexto(resposta, self.dia1)
        self.assertIn(f"dia={self.dia1:%Y-%m-%d}", dia.link)
        self.assertContains(resposta, f'dia={self.dia1:%Y-%m-%d}')

    def test_dia_sem_tarefas_nao_tem_link(self):
        self.criar_tarefa("Tomar água", self.dia2)
        resposta = self.client.get(self.url_rotina(mes=self.mes_passado))
        self.assertEqual(self.dia_do_contexto(resposta, self.dia1).link, "")

    def test_link_do_dia_preserva_o_perfil_visto(self):
        self.criar_tarefa("Alongar", self.dia1, dono=self.esposa)
        resposta = self.client.get(
            self.url_rotina(perfil=self.esposa, mes=self.mes_passado)
        )
        dia = self.dia_do_contexto(resposta, self.dia1)
        self.assertIn(f"perfil={self.esposa.pk}", dia.link)
        self.assertIn(f"dia={self.dia1:%Y-%m-%d}", dia.link)

    def test_navegacao_de_mes_preserva_o_perfil_visto(self):
        resposta = self.client.get(
            self.url_rotina(perfil=self.esposa, mes=self.mes_passado)
        )
        self.assertIn(
            f"perfil={self.esposa.pk}", resposta.context["url_mes_anterior"]
        )
        self.assertIn(
            f"perfil={self.esposa.pk}", resposta.context["url_mes_seguinte"]
        )

    def test_dia_pedido_manda_no_mes_do_calendario(self):
        resposta = self.client.get(
            self.url_rotina(
                mes=self.hoje.replace(day=1), dia=self.dia2
            )
        )
        self.assertEqual(resposta.context["mes_atual"], self.mes_passado)

    def test_dia_invalido_nao_quebra(self):
        for valor in ("abc", "2026-13-40", "27/11/2026", ""):
            with self.subTest(valor=valor):
                resposta = self.client.get(f"{reverse('financas:rotina')}?dia={valor}")
                self.assertEqual(resposta.status_code, 200)
                self.assertEqual(resposta.context["dia_selecionado"], self.hoje)
                self.assertTrue(resposta.context["eh_hoje"])

    def test_dia_futuro_nao_abre_detalhe(self):
        amanha = self.hoje + timedelta(days=1)
        resposta = self.client.get(
            f"{reverse('financas:rotina')}?dia={amanha:%Y-%m-%d}"
        )
        self.assertEqual(resposta.context["dia_selecionado"], self.hoje)
        self.assertTrue(resposta.context["eh_hoje"])
        self.assertEqual(
            resposta.context["mes_atual"], self.hoje.replace(day=1)
        )


class DetalheDoDiaTests(BaseHistorico):
    def test_detalhe_lista_concluidas_e_abertas(self):
        agua = self.criar_tarefa("Tomar água", self.dia1)
        self.criar_tarefa("Ler", self.dia1)
        self.concluir(agua, self.dia2)

        resposta = self.client.get(self.url_rotina(dia=self.dia2))
        self.assertEqual(resposta.context["dia_selecionado"], self.dia2)
        self.assertFalse(resposta.context["eh_hoje"])
        self.assertEqual(resposta.context["total"], 2)
        self.assertEqual(resposta.context["concluidas"], 1)
        self.assertContains(resposta, "Tomar água")
        self.assertContains(resposta, "Ler")
        self.assertContains(resposta, "Voltar para hoje")
        self.assertContains(
            resposta,
            f"1 de 2</strong> concluídas em {self.dia2:%d/%m/%Y}",
            html=False,
        )

    def test_detalhe_nao_mostra_tarefa_criada_depois(self):
        self.criar_tarefa("Mais tarde", self.dia3)
        resposta = self.client.get(self.url_rotina(dia=self.dia2))
        self.assertEqual(resposta.context["total"], 0)
        self.assertEqual(resposta.context["tarefas"], [])
        self.assertContains(resposta, "Nenhuma tarefa neste dia")

    def test_detalhe_do_outro_perfil_mostra_so_as_tarefas_dele(self):
        self.criar_tarefa("Tomar água", self.dia1)
        dela = self.criar_tarefa("Alongar", self.dia1, dono=self.esposa)
        self.concluir(dela, self.dia2)

        resposta = self.client.get(
            self.url_rotina(perfil=self.esposa, dia=self.dia2)
        )
        self.assertEqual(resposta.context["total"], 1)
        self.assertEqual(resposta.context["concluidas"], 1)
        self.assertContains(resposta, "Alongar")
        self.assertNotContains(resposta, "Tomar água")

    def test_detalhe_do_dia_sem_tarefas(self):
        resposta = self.client.get(self.url_rotina(dia=self.dia1))
        self.assertEqual(resposta.context["total"], 0)
        self.assertContains(resposta, "Nenhuma tarefa ainda")

    def test_detalhe_do_dia_de_hoje_reflete_o_check(self):
        tarefa = self.criar_tarefa("Tomar água", self.dia1)
        self.concluir(tarefa, self.hoje)
        resposta = self.client.get(
            f"{reverse('financas:rotina')}?dia={self.hoje:%Y-%m-%d}"
        )
        self.assertEqual(resposta.context["dia_selecionado"], self.hoje)
        self.assertEqual(resposta.context["total"], 1)
        self.assertEqual(resposta.context["concluidas"], 1)

    def test_detalhe_de_outro_mes_abre_o_mes_do_dia(self):
        resposta = self.client.get(self.url_rotina(dia=self.dia3))
        self.assertEqual(resposta.context["mes_atual"], self.mes_passado)
        self.assertEqual(resposta.context["dia_selecionado"], self.dia3)


class FuncoesDoHistoricoTests(BaseHistorico):
    def test_detalhe_do_dia_marca_item_concluido(self):
        agua = self.criar_tarefa("Tomar água", self.dia1)
        self.criar_tarefa("Ler", self.dia1)
        self.concluir(agua, self.dia2)

        detalhe = detalhe_do_dia(self.vinicius, self.dia2)
        self.assertEqual(detalhe.total, 2)
        self.assertEqual(detalhe.concluidas, 1)
        self.assertEqual(
            [item.concluida for item in detalhe.itens], [True, False]
        )

    def test_mes_do_calendario_tem_so_os_dias_do_mes(self):
        semanas = calendario_do_mes(self.vinicius, self.mes_passado)
        dias = [dia for semana in semanas for dia in semana if dia]
        self.assertEqual(len(dias), calendar.monthrange(
            self.mes_passado.year, self.mes_passado.month
        )[1])
        self.assertTrue(all(dia.data.month == self.mes_passado.month for dia in dias))


class AlterarDiaAnteriorTests(BaseHistorico):
    HTMX_PAINEL = {
        "HTTP_HX_REQUEST": "true",
        "HTTP_HX_TARGET": "painel-rotina",
    }

    def test_detalhe_mostra_checkbox_com_data_do_dia(self):
        agua = self.criar_tarefa("Tomar água", self.dia1)
        ler = self.criar_tarefa("Ler", self.dia1)
        self.concluir(agua, self.dia2)

        resposta = self.client.get(self.url_rotina(dia=self.dia2))
        self.assertContains(
            resposta, f'name="dia" value="{self.dia2:%Y-%m-%d}"'
        )
        self.assertContains(
            resposta,
            reverse("financas:desfazer_conclusao_tarefa", args=[agua.pk]),
        )
        self.assertContains(
            resposta,
            reverse("financas:concluir_tarefa", args=[ler.pk]),
        )

    def test_concluir_tarefa_em_dia_anterior(self):
        tarefa = self.criar_tarefa("Tomar água", self.dia1)
        resposta = self.client.post(
            reverse("financas:concluir_tarefa", args=[tarefa.pk]),
            {"dia": f"{self.dia2:%Y-%m-%d}"},
        )
        self.assertRedirects(
            resposta,
            self.url_rotina(dia=self.dia2),
        )
        self.assertTrue(
            ConclusaoTarefa.objects.filter(tarefa=tarefa, data=self.dia2).exists()
        )
        self.assertFalse(
            ConclusaoTarefa.objects.filter(tarefa=tarefa, data=self.hoje).exists()
        )

    def test_desmarcar_tarefa_em_dia_anterior_preserva_outros_dias(self):
        tarefa = self.criar_tarefa("Tomar água", self.dia1)
        self.concluir(tarefa, self.dia2)
        self.concluir(tarefa, self.dia3)

        resposta = self.client.post(
            reverse("financas:desfazer_conclusao_tarefa", args=[tarefa.pk]),
            {"dia": f"{self.dia2:%Y-%m-%d}"},
        )
        self.assertRedirects(
            resposta,
            self.url_rotina(dia=self.dia2),
        )
        self.assertFalse(
            ConclusaoTarefa.objects.filter(tarefa=tarefa, data=self.dia2).exists()
        )
        self.assertTrue(
            ConclusaoTarefa.objects.filter(tarefa=tarefa, data=self.dia3).exists()
        )

    def test_recusa_dia_futuro_ou_invalido(self):
        tarefa = self.criar_tarefa("Tomar água", self.dia1)
        amanha = self.hoje + timedelta(days=1)

        for valor in (f"{amanha:%Y-%m-%d}", "data-invalida"):
            with self.subTest(valor=valor):
                self.client.post(
                    reverse("financas:concluir_tarefa", args=[tarefa.pk]),
                    {"dia": valor},
                )
        self.assertEqual(ConclusaoTarefa.objects.filter(tarefa=tarefa).count(), 0)

    def test_alterar_dia_anterior_no_outro_perfil_volta_para_ele(self):
        dela = self.criar_tarefa("Alongar", self.dia1, dono=self.esposa)
        resposta = self.client.post(
            reverse("financas:concluir_tarefa", args=[dela.pk]),
            {"dia": f"{self.dia2:%Y-%m-%d}"},
        )
        self.assertRedirects(
            resposta,
            self.url_rotina(perfil=self.esposa, dia=self.dia2),
        )
        self.assertTrue(
            ConclusaoTarefa.objects.filter(tarefa=dela, data=self.dia2).exists()
        )

    def test_seletor_de_data_exibe_setas_input_e_desabilita_futuro_em_hoje(self):
        resposta_hoje = self.client.get(self.url_rotina())
        ontem = self.hoje - timedelta(days=1)
        self.assertContains(resposta_hoje, f'value="{self.hoje:%Y-%m-%d}"')
        self.assertContains(resposta_hoje, f'max="{self.hoje:%Y-%m-%d}"')
        self.assertEqual(
            resposta_hoje.context["url_dia_anterior"],
            self.url_rotina(dia=ontem),
        )
        self.assertEqual(resposta_hoje.context["url_dia_seguinte"], "")
        self.assertNotContains(resposta_hoje, "Voltar para hoje")

        resposta_ontem = self.client.get(self.url_rotina(dia=ontem))
        self.assertContains(resposta_ontem, "Ontem")
        self.assertContains(resposta_ontem, "Voltar para hoje")
        self.assertEqual(
            resposta_ontem.context["url_dia_seguinte"],
            reverse("financas:rotina"),
        )

    def test_htmx_concluir_em_dia_anterior_atualiza_lista_e_cor_do_calendario(self):
        agua = self.criar_tarefa("Tomar água", self.dia1)
        self.criar_tarefa("Ler", self.dia1)

        resposta = self.client.post(
            reverse("financas:concluir_tarefa", args=[agua.pk]),
            {"dia": f"{self.dia2:%Y-%m-%d}"},
            **self.HTMX_PAINEL,
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertNotContains(resposta, "<!DOCTYPE html>")
        self.assertContains(resposta, 'id="painel-rotina"')
        self.assertEqual(resposta.context["dia_selecionado"], self.dia2)
        self.assertEqual(resposta.context["concluidas"], 1)
        dia_cal = self.dia_do_contexto(resposta, self.dia2)
        self.assertEqual(dia_cal.concluidas, 1)
        self.assertEqual(dia_cal.nivel, MAIORIA)
        self.assertContains(resposta, "nivel-2")

    def test_htmx_desmarcar_em_dia_anterior_atualiza_cor_para_nenhuma(self):
        agua = self.criar_tarefa("Tomar água", self.dia1)
        self.concluir(agua, self.dia2)

        resposta = self.client.post(
            reverse("financas:desfazer_conclusao_tarefa", args=[agua.pk]),
            {"dia": f"{self.dia2:%Y-%m-%d}"},
            **self.HTMX_PAINEL,
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.context["concluidas"], 0)
        dia_cal = self.dia_do_contexto(resposta, self.dia2)
        self.assertEqual(dia_cal.concluidas, 0)
        self.assertEqual(dia_cal.nivel, NENHUMA)
        self.assertContains(resposta, "nivel-0")

    def test_htmx_trocar_data_devolve_apenas_o_painel(self):
        self.criar_tarefa("Tomar água", self.dia1)
        resposta = self.client.get(
            self.url_rotina(dia=self.dia2),
            **self.HTMX_PAINEL,
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertNotContains(resposta, "<!DOCTYPE html>")
        self.assertContains(resposta, 'id="painel-rotina"')
        self.assertEqual(resposta.context["dia_selecionado"], self.dia2)

    def test_hx_boost_devolve_pagina_completa(self):
        resposta = self.client.get(
            self.url_rotina(),
            HTTP_HX_REQUEST="true",
            HTTP_HX_BOOSTED="true",
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "<!DOCTYPE html>")

    def test_htmx_recusa_dia_futuro_ou_invalido_com_400(self):
        tarefa = self.criar_tarefa("Tomar água", self.dia1)
        amanha = self.hoje + timedelta(days=1)
        for valor in (f"{amanha:%Y-%m-%d}", "invalida"):
            with self.subTest(valor=valor):
                resposta = self.client.post(
                    reverse("financas:concluir_tarefa", args=[tarefa.pk]),
                    {"dia": valor},
                    **self.HTMX_PAINEL,
                )
                self.assertEqual(resposta.status_code, 400)
        self.assertEqual(ConclusaoTarefa.objects.filter(tarefa=tarefa).count(), 0)
