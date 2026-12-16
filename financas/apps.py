from django.apps import AppConfig
from django.db.backends.signals import connection_created
from django.db.models.signals import post_delete, post_save


def _configurar_sqlite(sender, connection, **kwargs):
    """Ajustes seguros de performance para SQLite (local e NFS/PythonAnywhere).

    Mantém 16 MB de page cache e tabelas temporárias em RAM, acelera escrita
    com `synchronous=NORMAL` e garante integridade referencial. Evita `WAL` e
    `mmap_size` porque o disco do PythonAnywhere usa NFS.
    """
    if connection.vendor != "sqlite":
        return
    with connection.cursor() as cursor:
        cursor.execute("PRAGMA temp_store = MEMORY;")
        cursor.execute("PRAGMA cache_size = -16000;")
        cursor.execute("PRAGMA synchronous = NORMAL;")
        cursor.execute("PRAGMA foreign_keys = ON;")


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
        connection_created.connect(
            _configurar_sqlite,
            dispatch_uid="financas_configurar_sqlite",
        )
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
