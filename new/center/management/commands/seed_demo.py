"""Load the optional demo data: python manage.py seed_demo"""
from django.core.management.base import BaseCommand

from center.demo import load_demo_data


class Command(BaseCommand):
    help = "تحميل بيانات تجريبية (اختياري) — كلها بيانات عادية في قاعدة البيانات ويمكن حذفها"

    def handle(self, *args, **options):
        result = load_demo_data()
        self.stdout.write(self.style.SUCCESS(result))
