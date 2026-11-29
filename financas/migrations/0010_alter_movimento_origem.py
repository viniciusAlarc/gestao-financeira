"""Acrescenta `efi` às origens do `Movimento` (integração Efí, Fase 1).

Escrita à mão (sem `makemigrations`) para não arrastar mudanças de outra sessão
que estejam no modelo na mesma hora. O conteúdo é o que o `makemigrations
--dry-run` gerou em 2026-11-28.
"""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("financas", "0009_destinacao_planodestinacao_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="movimento",
            name="origem",
            field=models.CharField(
                choices=[
                    ("manual", "Manual"),
                    ("pluggy", "Pluggy"),
                    ("inter", "Inter"),
                    ("efi", "Efí"),
                ],
                default="manual",
                max_length=10,
                verbose_name="origem",
            ),
        ),
    ]
