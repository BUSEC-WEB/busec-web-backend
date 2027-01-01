import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

import shared.storage


class Migration(migrations.Migration):

    dependencies = [
        ("content", "0003_category_post_cover_alt_text_post_slug_and_more"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Media",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "file",
                    models.FileField(
                        storage=shared.storage.StorageAlias("public_media"),
                        upload_to="posts/media/",
                    ),
                ),
                ("alt_text", models.CharField(max_length=255)),
                (
                    "uploaded_by",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="uploaded_media",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name_plural": "media",
                "ordering": ("-created_at",),
                "abstract": False,
            },
        ),
    ]
