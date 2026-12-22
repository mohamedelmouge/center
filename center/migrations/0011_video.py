"""Videos the center shares with its students.

The center pastes a link in the web portal and it appears in the student app on
every phone: the list is a database table, the phone reads it, and the video is
played by the phone's own browser. Nothing is pushed to a device and nothing on
a device is touched.
"""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("center", "0010_subscription_per_subject"),
    ]

    operations = [
        migrations.CreateModel(
            name="Video",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=160, verbose_name="العنوان")),
                ("url", models.URLField(max_length=500, verbose_name="اللينك")),
                ("note", models.CharField(blank=True, max_length=200, verbose_name="وصف قصير")),
                ("active", models.BooleanField(default=True, verbose_name="ظاهر للطلبة")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="تاريخ الإضافة")),
            ],
            options={
                "verbose_name": "فيديو",
                "verbose_name_plural": "فيديوهات الطلبة",
                "ordering": ("-created_at", "-id"),
            },
        ),
    ]
