"""One payment per collected month, and one subject-less month per student.

Two constraints, and the rows that came before them.

A month collected twice in the same instant could leave two payments on one
subscription, and a student with no subject could collect the same month twice
as two rows with no subject (a unique constraint over a nullable column does not
stop that: to the database two NULLs are two different rows).

Both are now refused by the database. A center that already has such rows would
fail to migrate, so they are merged first, and merging never loses money: the
amounts are added into the row that is kept, so the day's takings stay the same
and only the duplicate rows go.
"""
from decimal import Decimal

from django.db import migrations
from django.db import models


def merge_duplicates(apps, schema_editor):
    Payment = apps.get_model("payment", "Payment")
    Subscription = apps.get_model("payment", "Subscription")

    # 1. Two payments on one subscription: keep the first, add the rest into it.
    seen = {}
    for payment in Payment.objects.filter(subscription__isnull=False).order_by("subscription_id", "id"):
        kept = seen.get(payment.subscription_id)
        if kept is None:
            seen[payment.subscription_id] = payment
            continue
        kept.amount = (kept.amount or Decimal("0")) + (payment.amount or Decimal("0"))
        kept.save(update_fields=["amount"])
        payment.delete()

    # 2. Two subject-less subscriptions for one student and month: keep the
    #    first, move its payments over (adding their money into a payment that
    #    is already there), then delete the extra row.
    kept_by_month = {}
    for subscription in Subscription.objects.filter(group__isnull=True).order_by("id"):
        key = (subscription.student_id, subscription.month)
        kept = kept_by_month.get(key)
        if kept is None:
            kept_by_month[key] = subscription
            continue
        kept_payment = Payment.objects.filter(subscription=kept).first()
        for payment in Payment.objects.filter(subscription=subscription):
            if kept_payment is None:
                payment.subscription = kept
                payment.save(update_fields=["subscription"])
                kept_payment = payment
                continue
            kept_payment.amount = (kept_payment.amount or Decimal("0")) + (payment.amount or Decimal("0"))
            kept_payment.save(update_fields=["amount"])
            payment.delete()
        kept.amount = (kept.amount or Decimal("0")) + (subscription.amount or Decimal("0"))
        kept.save(update_fields=["amount"])
        subscription.delete()


class Migration(migrations.Migration):

    dependencies = [
        ("payment", "0006_payment_subscription"),
    ]

    operations = [
        migrations.RunPython(merge_duplicates, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="payment",
            constraint=models.UniqueConstraint(
                condition=models.Q(("subscription__isnull", False)),
                fields=("subscription",),
                name="uniq_payment_subscription",
            ),
        ),
        migrations.AddConstraint(
            model_name="subscription",
            constraint=models.UniqueConstraint(
                condition=models.Q(("group__isnull", True)),
                fields=("student", "month"),
                name="uniq_subscription_student_month_nogroup",
            ),
        ),
    ]
