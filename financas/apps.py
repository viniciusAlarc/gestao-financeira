from django.apps import AppConfig
from django.db.models.signals import post_delete, post_save


def _invalidar_previstos(**kwargs):
    from .gastos_fixos import invalidar_cache_previstos

    invalidar_cache_previstos()


def _invalidar_planos(**kwargs):
    from .destinacoes import invalidar_cache_planos

    invalidar_cache_planos()


class FinancasConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "financas"

    def ready(self):
        from .models import (
            Categoria,
            Destinacao,
            EntradaFixa,
            GastoFixo,
            PlanoDestinacao,
            Previsto,
        )

        for modelo in (GastoFixo, EntradaFixa, Previsto):
            nome = modelo._meta.model_name
            post_save.connect(
                _invalidar_previstos,
                sender=modelo,
                dispatch_uid=f"financas_invalidar_previstos_save_{nome}",
            )
            post_delete.connect(
                _invalidar_previstos,
                sender=modelo,
                dispatch_uid=f"financas_invalidar_previstos_delete_{nome}",
            )

        for modelo in (Destinacao, PlanoDestinacao, Categoria):
            nome = modelo._meta.model_name
            post_save.connect(
                _invalidar_planos,
                sender=modelo,
                dispatch_uid=f"financas_invalidar_planos_save_{nome}",
            )
            post_delete.connect(
                _invalidar_planos,
                sender=modelo,
                dispatch_uid=f"financas_invalidar_planos_delete_{nome}",
            )
