from django.db import migrations, models
import django.db.models.deletion


def words_to_rows(apps, schema_editor):
    alias = schema_editor.connection.alias
    """Every category the center already typed becomes a row he can rename."""
    Category = apps.get_model("money", "Category")
    for model_name, kind in (("Expense", 1), ("Revenue", 2)):
        Model = apps.get_model("money", model_name)
        names = (
            Model.objects.using(alias).exclude(legacy_category="")
            .values_list("legacy_category", flat=True)
            .distinct()
        )
        for name in names:
            row, _created = Category.objects.using(alias).get_or_create(kind=kind, name=str(name).strip())
            Model.objects.using(alias).filter(legacy_category=name).update(category=row)


def rows_to_words(apps, schema_editor):
    alias = schema_editor.connection.alias
    for model_name in ("Expense", "Revenue"):
        Model = apps.get_model("money", model_name)
        for row in Model.objects.using(alias).exclude(category__isnull=True).select_related("category"):
            Model.objects.using(alias).filter(pk=row.pk).update(legacy_category=row.category.name)


class Migration(migrations.Migration):

    dependencies = [
        ("money", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Category",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.PositiveSmallIntegerField(choices=[(1, "مصروف"), (2, "إيراد")], db_index=True, default=1, verbose_name="النوع")),
                ("name", models.CharField(max_length=60, verbose_name="الاسم")),
                ("sort", models.PositiveSmallIntegerField(default=0, verbose_name="الترتيب")),
            ],
            options={
                "verbose_name": "تصنيف",
                "verbose_name_plural": "التصنيفات",
                "ordering": ("kind", "sort", "name"),
                "constraints": [
                    models.UniqueConstraint(fields=("kind", "name"), name="uniq_category_kind_name")
                ],
            },
        ),
        migrations.RenameField(model_name="expense", old_name="category", new_name="legacy_category"),
        migrations.RenameField(model_name="revenue", old_name="category", new_name="legacy_category"),
        migrations.AddField(
            model_name="expense",
            name="category",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="expenses",
                to="money.category",
                verbose_name="التصنيف",
            ),
        ),
        migrations.AddField(
            model_name="revenue",
            name="category",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="revenues",
                to="money.category",
                verbose_name="التصنيف",
            ),
        ),
        migrations.RunPython(words_to_rows, rows_to_words),
        migrations.RemoveField(model_name="expense", name="legacy_category"),
        migrations.RemoveField(model_name="revenue", name="legacy_category"),
    ]
