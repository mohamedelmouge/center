"""The attendance percentage on the reports screen.

A makeup puts a student from another group into a session, so a group can have
more attendance records in a month than (sessions x students). A percentage over
100 on a report is nonsense, so it is capped.
"""
from decimal import Decimal

from django.test import TestCase

from center import services
from groupe.models.schedule import Schedule
from attendance.models.attendance import Attendance
from center.models.center import Center
from groupe.models.group import Group
from center.models.reference import Reference
from student.models.student import Student


class RateTests(TestCase):
    def setUp(self):
        center = Center.get()
        center.name = "سنتر"
        center.save()
        self.group = Group.objects.create(name="مجموعة", code="R1")
        self.other = Group.objects.create(name="مجموعة تانية", code="R2")
        self.students = [
            Student.objects.create(name=f"طالب {i}", code=f"90{i}", group=self.group,
                                   pay_type=Student.PAY_MONTH, monthly_fee=Decimal("300"))
            for i in range(2)
        ]
        self.guest = Student.objects.create(name="ضيف", code="909", group=self.other,
                                            pay_type=Student.PAY_MONTH, monthly_fee=Decimal("300"))

    def _weekday(self, day):
        return Reference.objects.get_or_create(
            kind=Reference.KIND_WEEKDAY, key=str(services.js_weekday(day)),
            defaults={"label": "يوم"},
        )[0]

    def test_makeup_cannot_push_the_group_rate_over_100(self):
        day = services.today()
        for student in self.students:
            Attendance.objects.create(student=student, group=self.group, date=day,
                                      status=Attendance.STATUS_PRESENT)
        Attendance.objects.create(student=self.guest, group=self.group, date=day,
                                  status=Attendance.STATUS_MAKEUP)
        row = next(r for r in services.group_report() if r["group"] == self.group)
        self.assertEqual(row["days"], 1)
        self.assertEqual(row["present"], 3)
        self.assertEqual(row["rate"], 100)

    def test_overall_rate_is_capped_too(self):
        day = services.today()
        Schedule.objects.create(group=self.group, weekday=self._weekday(day))
        Schedule.objects.create(group=self.other, weekday=self._weekday(day))
        for student in self.students + [self.guest]:
            Attendance.objects.create(student=student, group=student.group, date=day,
                                      status=Attendance.STATUS_PRESENT)
        Attendance.objects.create(student=self.guest, group=self.group, date=day,
                                  status=Attendance.STATUS_MAKEUP)
        self.assertLessEqual(services.attendance_rate(), 100)
