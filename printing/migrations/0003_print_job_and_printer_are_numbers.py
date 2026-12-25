"""Print job status, printer protocol and document kind are stored as numbers."""
from django.db import migrations
from django.db import models

JOB_STATUS = {"queued": 1, "sent": 2, "failed": 3}
PROTOCOLS = {"ipp": 1, "raw": 2}
DOCUMENTS = {"": 1, "receipt": 2, "invoice": 3, "report": 4, "card": 5}


def to_numbers(apps, schema_editor):
    alias = schema_editor.connection.alias
    Job = apps.get_model("printing", "PrintJob")
    Printer = apps.get_model("printing", "Printer")
    for text, number in JOB_STATUS.items():
        Job.objects.using(alias).filter(status=text).update(status=str(number))
    for text, number in DOCUMENTS.items():
        Job.objects.using(alias).filter(document_type=text).update(document_type=str(number))
    for text, number in PROTOCOLS.items():
        Printer.objects.using(alias).filter(protocol=text).update(protocol=str(number))
    for text, number in DOCUMENTS.items():
        Printer.objects.using(alias).filter(document_type=text).update(document_type=str(number))


def to_text(apps, schema_editor):
    alias = schema_editor.connection.alias
    Job = apps.get_model("printing", "PrintJob")
    Printer = apps.get_model("printing", "Printer")
    for text, number in JOB_STATUS.items():
        Job.objects.using(alias).filter(status=str(number)).update(status=text)
    for text, number in DOCUMENTS.items():
        Job.objects.using(alias).filter(document_type=str(number)).update(document_type=text)
    for text, number in PROTOCOLS.items():
        Printer.objects.using(alias).filter(protocol=str(number)).update(protocol=text)
    for text, number in DOCUMENTS.items():
        Printer.objects.using(alias).filter(document_type=str(number)).update(document_type=text)


class Migration(migrations.Migration):

    dependencies = [
        ("printing", "0002_printjob_printed_at_printjob_requested_by_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="printjob", name="status",
            field=models.CharField(default="failed", max_length=10),
        ),
        migrations.AlterField(
            model_name="printjob", name="document_type",
            field=models.CharField(blank=True, default="", max_length=20),
        ),
        migrations.AlterField(
            model_name="printer", name="protocol",
            field=models.CharField(default="ipp", max_length=10),
        ),
        migrations.AlterField(
            model_name="printer", name="document_type",
            field=models.CharField(blank=True, default="", max_length=20),
        ),
        migrations.RunPython(to_numbers, to_text),
        migrations.AlterField(
            model_name="printjob", name="status",
            field=models.PositiveSmallIntegerField(
                choices=[(1, "مستنية جهاز يبعتها"), (2, "اتبعتت"), (3, "فشلت")],
                default=3, verbose_name="الحالة",
            ),
        ),
        migrations.AlterField(
            model_name="printjob", name="document_type",
            field=models.PositiveSmallIntegerField(
                blank=True, choices=[], null=True, verbose_name="نوع المستند"
            ),
        ),
        migrations.AlterField(
            model_name="printer", name="protocol",
            field=models.PositiveSmallIntegerField(
                choices=[(1, "IPP (طابعة شبكة حديثة)"), (2, "RAW 9100 (طابعة شبكة قديمة)")],
                default=1, verbose_name="النوع",
            ),
        ),
        migrations.AlterField(
            model_name="printer", name="document_type",
            field=models.PositiveSmallIntegerField(
                blank=True,
                choices=[(1, "أي مستند"), (2, "إيصال"), (3, "فاتورة"), (4, "تقرير"), (5, "كارت طالب")],
                default=1,
                help_text="اتركه فاضي لو الطابعة لأي مستند. تحدد بعدين: الإيصالات على الصغيرة والفواتير على A4.",
                verbose_name="نوع المستند",
            ),
        ),
    ]
