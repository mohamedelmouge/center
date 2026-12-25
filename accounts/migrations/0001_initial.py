from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="LoginEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("handle", models.CharField(blank=True, max_length=120, verbose_name="الاسم اللي اتكتب")),
                ("role", models.PositiveSmallIntegerField(choices=[(1, "مدير"), (2, "مساعد"), (3, "طالب"), (4, "ولي أمر"), (5, "غير معروف")], db_index=True, default=5, verbose_name="الدور")),
                ("result", models.PositiveSmallIntegerField(choices=[(1, "دخول ناجح"), (2, "محاولة فاشلة")], db_index=True, verbose_name="النتيجة")),
                ("reason", models.CharField(blank=True, max_length=40, verbose_name="السبب")),
                ("ip", models.CharField(blank=True, max_length=45, verbose_name="العنوان")),
                ("device", models.CharField(blank=True, max_length=120, verbose_name="الجهاز")),
                ("at", models.DateTimeField(auto_now_add=True, db_index=True, verbose_name="الوقت")),
                ("user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="login_events", to=settings.AUTH_USER_MODEL, verbose_name="الحساب")),
            ],
            options={
                "verbose_name": "محاولة دخول",
                "verbose_name_plural": "سجل الدخول",
                "ordering": ("-at", "-id"),
            },
        ),
    ]
