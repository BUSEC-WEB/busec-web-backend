import django.db.models.deletion
from django.db import migrations, models
from django.utils.text import slugify


def migrate_categories_and_slugs(apps, schema_editor):
    Category = apps.get_model("content", "Category")
    Post = apps.get_model("content", "Post")

    used_slugs = set()
    for post in Post.objects.all().order_by("pk"):
        if post.category:
            name = post.category.strip()
            if name:
                cat_slug = slugify(name)[:120] or "category"
                category, _ = Category.objects.get_or_create(
                    slug=cat_slug,
                    defaults={"name": name[:100]},
                )
                post.category_fk = category

        base = slugify(post.title)[:240] or "post"
        candidate = base
        counter = 2
        while candidate in used_slugs:
            suffix = f"-{counter}"
            candidate = f"{base[: 255 - len(suffix)]}{suffix}"
            counter += 1
        used_slugs.add(candidate)
        post.slug = candidate
        post.save(update_fields=["category_fk", "slug"])


class Migration(migrations.Migration):

    dependencies = [
        ("content", "0002_alter_post_cover_image"),
    ]

    operations = [
        migrations.CreateModel(
            name="Category",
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
                ("name", models.CharField(max_length=100, unique=True)),
                ("slug", models.SlugField(blank=True, max_length=120, unique=True)),
            ],
            options={
                "verbose_name_plural": "categories",
                "ordering": ("name",),
                "abstract": False,
            },
        ),
        migrations.AddField(
            model_name="post",
            name="cover_alt_text",
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name="post",
            name="slug",
            field=models.SlugField(blank=True, max_length=255, null=True),
        ),
        migrations.AddField(
            model_name="post",
            name="category_fk",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="posts",
                to="content.category",
            ),
        ),
        migrations.RunPython(
            migrate_categories_and_slugs,
            migrations.RunPython.noop,
        ),
        migrations.RemoveField(
            model_name="post",
            name="category",
        ),
        migrations.RenameField(
            model_name="post",
            old_name="category_fk",
            new_name="category",
        ),
        migrations.AlterField(
            model_name="post",
            name="slug",
            field=models.SlugField(blank=True, max_length=255, unique=True),
        ),
    ]
