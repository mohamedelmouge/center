"""A whole class sitting an exam at once, over real HTTP.

It builds the class, an online exam and an approved phone for each student,
then has every student sign in and sit the exam at the same moment, timing
each request. Run it against a live server:

    python manage.py exam_load --students 40 --questions 10 \
        --base-url http://127.0.0.1:8000

The point is to see what a class of 40 does to the server in the two minutes
when they all press "ابدأ", not to prove the rules (the tests do that).
"""
import json
import statistics
import threading
import time
import urllib.error
import urllib.request
from decimal import Decimal

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from api.models.device import Device
from exam.models import Exam
from exam.models import PaperQuestion
from exam.models import Question
from groupe.models import Group
from student.models import Student


class Command(BaseCommand):
    help = "امتحان أونلاين لصف كامل في نفس اللحظة، مع قياس وقت كل طلب"

    def add_arguments(self, parser):
        parser.add_argument("--students", type=int, default=40)
        parser.add_argument("--questions", type=int, default=10)
        parser.add_argument("--base-url", default="http://127.0.0.1:8000")
        parser.add_argument("--password", default="Load!2026x")
        parser.add_argument("--keep", action="store_true", help="سيب البيانات بعد الاختبار")

    def handle(self, *args, **options):
        count = options["students"]
        base = options["base_url"].rstrip("/")
        password = options["password"]
        group, exam, students = self._build(count, options["questions"], password)
        self.stdout.write("الصف: %d طالب، الامتحان: %d سؤال" % (count, exam.paper.count()))

        timings = {name: [] for name in ("login", "start", "answer", "submit")}
        # Students sign in before the exam, as they do in the room: the token is
        # kept on the phone, so the sitting itself is what has to hold up.
        tokens = {}
        for student in students:
            tokens[student.pk] = self._call(
                base, "/api/login/", {"code": student.code, "password": password},
                student.code, timings["login"])
        failures = []
        results = []
        barrier = threading.Barrier(count)

        def sit(index, student):
            try:
                barrier.wait(timeout=60)
                token = tokens[student.pk]
                state = self._call(base, "/api/exams/%d/start/" % exam.pk, {},
                                   student.code, timings["start"], token)
                for question in state["questions"]:
                    answer = "4" if question["kind"] == "mcq" else ("صح" if question["kind"] == "true_false" else "إجابة")
                    self._call(base, "/api/exams/%d/answer/" % exam.pk,
                               {"question": question["id"], "given": answer},
                               student.code, timings["answer"], token)
                done = self._call(base, "/api/exams/%d/submit/" % exam.pk, {},
                                  student.code, timings["submit"], token)
                results.append(done)
            except Exception as problem:          # noqa: BLE001 - the report wants every failure
                failures.append("%s: %s" % (student.code, problem))

        threads = [threading.Thread(target=sit, args=(index, student)) for index, student in enumerate(students)]
        started = time.monotonic()
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        elapsed = time.monotonic() - started

        self.stdout.write("خلصوا كلهم في %.1f ثانية" % elapsed)
        for name in ("login", "start", "answer", "submit"):
            self._report(name, timings[name])
        graded = sum(1 for row in results if row.get("status") in ("graded", "submitted"))
        self.stdout.write("محاولات اتسلّمت: %d من %d" % (graded, count))
        if failures:
            self.stdout.write(self.style.ERROR("فشل %d:" % len(failures)))
            for line in failures[:10]:
                self.stdout.write("  " + line)
        else:
            self.stdout.write(self.style.SUCCESS("مفيش فشل"))
        if not options["keep"]:
            self._cleanup(group, exam)

    # ------------------------------------------------------------------ data
    def _build(self, count, questions, password):
        with transaction.atomic():
            group = Group.objects.create(name="صف اختبار الحمل", code="LOAD-%d" % int(time.time()))
            students = []
            for index in range(count):
                code = "L%04d" % (index + 1)
                student = Student.objects.create(
                    name="طالب %d" % (index + 1), code=code, group=group, pay_type="monthly",
                )
                from django.contrib.auth import get_user_model

                get_user_model().objects.create(
                    username=code, password=make_password(password), first_name=student.name[:150],
                )
                student.user = get_user_model().objects.get(username=code)
                student.save(update_fields=["user"])
                device = Device.objects.create(key="load-" + code, name="جهاز " + code, app="student")
                device.approve()
                students.append(student)
            exam = Exam.objects.create(
                group=group, title="امتحان حمل %s" % timezone.localdate(), date=timezone.localdate(),
                mode="online", duration_minutes=20, max_score=Decimal(str(questions)),
            )
            for order in range(1, questions + 1):
                question = Question.objects.create(
                    text="سؤال %d: 2+2؟" % order, kind="mcq", choices=["3", "4", "5"],
                    answer="4", points=Decimal("1"), group=group,
                )
                PaperQuestion.objects.create(exam=exam, question=question, order=order, points=Decimal("1"))
        return group, exam, students

    def _cleanup(self, group, exam):
        from django.contrib.auth import get_user_model

        codes = list(group.students.values_list("code", flat=True))
        exam.delete()
        group.delete()
        Device.objects.filter(key__startswith="load-").delete()
        get_user_model().objects.filter(username__in=codes).delete()
        self.stdout.write("اتمسحت بيانات الاختبار")

    # ------------------------------------------------------------------ http
    def _call(self, base, path, body, device, bucket, token=None):
        request = urllib.request.Request(
            base + path,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json", "X-Device-Id": "load-" + device},
            method="POST",
        )
        if token:
            request.add_header("Authorization", "Bearer " + token)
        began = time.monotonic()
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.loads(response.read().decode("utf-8"))
        finally:
            bucket.append((time.monotonic() - began) * 1000)
        if "token" in payload:
            return payload["token"]
        return payload

    def _report(self, name, values):
        if not values:
            return
        ordered = sorted(values)
        p50 = statistics.median(ordered)
        p95 = ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))]
        self.stdout.write(
            "%-7s %4d طلب • متوسط %6.1f مللي • p50 %6.1f • p95 %6.1f • أبطأ %6.1f"
            % (name, len(ordered), statistics.mean(ordered), p50, p95, ordered[-1])
        )
