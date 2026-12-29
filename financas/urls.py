"""Rotas do app. A tela inicial é a raiz e exige login (D5: duas pessoas)."""

from django.contrib.auth import views as auth_views
from django.urls import path

from . import views
from .muse_categorias import categorizar_muse
from .muse_gestao import gestao_muse
from .muse_rotina import rotina_muse

app_name = "financas"

urlpatterns = [
    path("api/muse/management/", gestao_muse, name="muse_management"),
    path("api/muse/categorization/", categorizar_muse, name="muse_categorization"),
    path("api/muse/routine/", rotina_muse, name="muse_routine"),
    path("", views.inicio, name="inicio"),
    path("lancamentos/", views.lancamentos, name="lancamentos"),
    path(
        "lancamentos/<int:pk>/editar/",
        views.editar_movimento,
        name="editar_movimento",
    ),
    path(
        "lancamentos/<int:pk>/categorizar/",
        views.categorizar_movimento,
        name="categorizar_movimento",
    ),
    path(
        "lancamentos/<int:pk>/desfazer/",
        views.desfazer_movimento,
        name="desfazer_movimento",
    ),
    path("previstos/", views.previstos, name="previstos"),
    path("previstos/cadastros/", views.cadastros, name="cadastros"),
    path(
        "previstos/fixos/<int:pk>/editar/",
        views.editar_gasto_fixo,
        name="editar_gasto_fixo",
    ),
    path(
        "previstos/entradas/<int:pk>/editar/",
        views.editar_entrada_fixa,
        name="editar_entrada_fixa",
    ),
    path(
        "previstos/fixos/<int:pk>/desativar/",
        views.desativar_gasto_fixo,
        name="desativar_gasto_fixo",
    ),
    path(
        "previstos/fixos/<int:pk>/excluir/",
        views.excluir_gasto_fixo,
        name="excluir_gasto_fixo",
    ),
    path(
        "previstos/entradas/<int:pk>/desativar/",
        views.desativar_entrada_fixa,
        name="desativar_entrada_fixa",
    ),
    path(
        "previstos/entradas/<int:pk>/excluir/",
        views.excluir_entrada_fixa,
        name="excluir_entrada_fixa",
    ),
    path(
        "previstos/destinacoes/<int:pk>/editar/",
        views.editar_destinacao,
        name="editar_destinacao",
    ),
    path(
        "previstos/destinacoes/<int:pk>/mes/",
        views.alternar_destinacao_do_mes,
        name="alternar_destinacao_do_mes",
    ),
    path("relatorio/", views.relatorio, name="relatorio"),
    path("rotina/", views.rotina, name="rotina"),
    path(
        "rotina/perfil/<int:pk>/nome/",
        views.alterar_nome_perfil,
        name="alterar_nome_perfil",
    ),
    path(
        "rotina/<int:pk>/concluir/",
        views.concluir_tarefa,
        name="concluir_tarefa",
    ),
    path(
        "rotina/<int:pk>/desfazer/",
        views.desfazer_conclusao_tarefa,
        name="desfazer_conclusao_tarefa",
    ),
    path(
        "rotina/<int:pk>/editar/",
        views.editar_tarefa,
        name="editar_tarefa",
    ),
    path(
        "rotina/<int:pk>/excluir/",
        views.excluir_tarefa,
        name="excluir_tarefa",
    ),
    path(
        "rotina/metas/",
        views.criar_meta_anual,
        name="criar_meta_anual",
    ),
    path(
        "rotina/metas/<int:pk>/concluir/",
        views.concluir_meta_anual,
        name="concluir_meta_anual",
    ),
    path(
        "rotina/metas/<int:pk>/desfazer/",
        views.desfazer_conclusao_meta_anual,
        name="desfazer_conclusao_meta_anual",
    ),
    path(
        "rotina/metas/<int:pk>/editar/",
        views.editar_meta_anual,
        name="editar_meta_anual",
    ),
    path(
        "rotina/metas/<int:pk>/excluir/",
        views.excluir_meta_anual,
        name="excluir_meta_anual",
    ),
    path(
        "tarefas/importar-pluggy/",
        views.importar_pluggy_tarefa,
        name="importar_pluggy_tarefa",
    ),
    path(
        "api/muse/financial-summary/",
        views.muse_financial_summary,
        name="muse_financial_summary",
    ),
    path("atualizar-pluggy/", views.atualizar_pluggy, name="atualizar_pluggy"),
    path("contas/", views.contas, name="contas"),
    path("contas/<int:pk>/editar/", views.editar_conta, name="editar_conta"),
    path(
        "contas/<int:pk>/padrao/",
        views.marcar_conta_padrao,
        name="marcar_conta_padrao",
    ),
    path("categorias/", views.categorias, name="categorias"),
    path(
        "categorias/<int:pk>/editar/",
        views.editar_categoria,
        name="editar_categoria",
    ),
    path(
        "previstos/<int:pk>/editar/",
        views.editar_previsto,
        name="editar_previsto",
    ),
    path(
        "previstos/<int:pk>/excluir/",
        views.excluir_previsto,
        name="excluir_previsto",
    ),
    path(
        "previstos/<int:pk>/paguei/",
        views.pagar_previsto,
        name="pagar_previsto",
    ),
    path(
        "previstos/<int:pk>/ignorar/",
        views.ignorar_previsto,
        name="ignorar_previsto",
    ),
    path(
        "previstos/<int:pk>/reabrir/",
        views.reabrir_previsto,
        name="reabrir_previsto",
    ),
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="login.html", redirect_authenticated_user=True
        ),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("sw.js", views.service_worker, name="service_worker"),
]
