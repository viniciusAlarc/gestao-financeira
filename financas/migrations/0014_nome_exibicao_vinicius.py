"""Define o nome de exibição 'Vinícius' para o login 'viniciusapps' quando vazio."""

from django.conf import settings
from django.db import migrations


def definir_nome_vinicius(apps, schema_editor):
    app_label, model_name = settings.AUTH_USER_MODEL.split(".")
    Usuario = apps.get_model(app_label, model_name)
    Usuario.objects.filter(
        username="viniciusapps", first_name="", last_name=""
    ).update(first_name="Vinícius")


class Migration(migrations.Migration):

    dependencies = [
        ("financas", "0013_gasto_variavel_previsto"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(definir_nome_vinicius, migrations.RunPython.noop),
    ]
