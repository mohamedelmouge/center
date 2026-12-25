from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="PasswordState",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("must_change", models.BooleanField(default=False, verbose_name="لازم يتغير")),
                ("changed_at", models.DateTimeField(blank=True, null=True, verbose_name="آخر تغيير")),
                ("given_at", models.DateTimeField(blank=True, null=True, verbose_name="وقت التسليم")),
                ("given_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="passwords_given", to=settings.AUTH_USER_MODEL, verbose_name="مين اللي اداه")),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="password_state", to=settings.AUTH_USER_MODEL, verbose_name="الحساب")),
            ],
            options={"verbose_name": "حالة كلمة السر", "verbose_name_plural": "حالات كلمات السر"},
        ),
    ]
