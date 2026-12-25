from django.db import models


class MonthKeyField(models.PositiveIntegerField):
    """A month kept as one number: December 2026 is 202612.

    The database holds a number, not the word "2026-12". The rest of the app
    keeps speaking the key it always spoke, so a filter, a report or an export
    written before this field existed still works, and the month's name comes
    from the calendar rows the center edits itself.
    """

    description = "شهر كرقم سنة وشهر"

    @staticmethod
    def key(number):
        return f"{number // 100:04d}-{number % 100:02d}"

    def to_number(self, value):
        if value in (None, ""):
            return None
        if isinstance(value, int):
            return value
        text = str(value).strip()
        if text.isdigit():
            return int(text)
        year, _, month = text.partition("-")
        if year.isdigit() and month.isdigit():
            return int(year) * 100 + int(month)
        raise ValueError(f"شهر غير صحيح: {value}")

    def to_python(self, value):
        number = self.to_number(value)
        return self.key(number) if number is not None else None

    def get_prep_value(self, value):
        return self.to_number(value)

    def from_db_value(self, value, expression, connection):
        if value in (None, ""):
            return value
        return self.key(int(value))
