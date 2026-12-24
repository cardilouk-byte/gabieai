from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("gaybai", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="GaybMemory",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(choices=[("explicit", "Itilizatè a mande GAYB sonje l"), ("action", "Rezime aksyon ki konfime e egzekite"), ("context", "Kontèks pwojè oswa preferans detekte")], default="context", max_length=12)),
                ("content", models.TextField()),
                ("keywords", models.CharField(blank=True, max_length=300)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="memories", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ["-updated_at"],
                "verbose_name": "Mémoire GAYB",
                "verbose_name_plural": "Mémoires GAYB",
            },
        ),
    ]
