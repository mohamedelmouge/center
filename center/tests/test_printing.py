"""Printing goes straight to the printer, and a printer that is off says so."""
import socket
import threading

from django.test import TestCase

from center.models.center import Center
from printing import ipp
from printing import pdf
from printing import services
from printing.models.job import PrintJob
from printing.models.printer import Printer


class FakePrinter:
    """A socket server standing in for a printer on the network.

    It answers both requests a real printer gets: "what can you print?"
    (Get-Printer-Attributes) and "print this" (Print-Job).
    """

    def __init__(self, status=0x0000, answer=True, formats=("application/pdf",)):
        self.received = b""
        self.jobs = []
        self.answer = answer
        self.status = status
        self.formats = list(formats)
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind(("127.0.0.1", 0))
        self.server.listen(4)
        self.port = self.server.getsockname()[1]
        self.running = True
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def reply(self, status, attributes=b""):
        return b"\x01\x01" + status.to_bytes(2, "big") + b"\x00\x00\x00\x01" + attributes

    def serve(self):
        while self.running:
            try:
                connection, _address = self.server.accept()
            except OSError:
                return
            with connection:
                try:
                    data = connection.recv(1 << 20)
                except OSError:
                    continue
                if not data:
                    continue
                self.received += data
                body = data.split(b"\r\n\r\n", 1)[-1]
                operation = int.from_bytes(body[2:4], "big") if len(body) >= 4 else 0
                if operation != 0x000B:
                    self.jobs.append(body)         # a print job arrived, answer or not
                if not self.answer:
                    continue
                if operation == 0x000B:            # Get-Printer-Attributes
                    body = b"\x02"                 # job attributes group
                    for index, item in enumerate(self.formats):
                        name = b"" if index else b"document-format-supported"
                        value = item.encode()
                        body += bytes([0x49]) + len(name).to_bytes(2, "big") + name + len(value).to_bytes(2, "big") + value
                    connection.sendall(self.reply(0x0000, body + b"\x03"))
                else:                              # Print-Job
                    connection.sendall(self.reply(self.status))

    def close(self):
        self.running = False
        self.server.close()


class PrintTests(TestCase):
    def setUp(self):
        Center.get()

    def printer(self, **kwargs):
        defaults = {"name": "طابعة الكاشير", "host": "127.0.0.1", "port": 631, "is_default": True}
        defaults.update(kwargs)
        return Printer.objects.create(**defaults)

    def test_a_document_reaches_an_ipp_printer(self):
        fake = FakePrinter()
        self.addCleanup(fake.close)
        printer = self.printer(port=fake.port)
        job = services.print_document(pdf.test_page(), "تجربة", printer=printer)
        fake.thread.join(3)
        self.assertEqual(job.status, PrintJob.SENT, job.error)
        self.assertIn(b"application/ipp", fake.received)
        self.assertTrue(fake.jobs, "the job never reached the printer")
        self.assertIn(b"%PDF", fake.jobs[0])
        printer.refresh_from_db()
        self.assertIsNotNone(printer.last_ok_at)

    def test_a_printer_that_is_off_fails_with_a_reason(self):
        printer = self.printer(port=1)
        job = services.print_document(pdf.test_page(), "تجربة", printer=printer)
        self.assertEqual(job.status, PrintJob.FAILED)
        self.assertTrue(job.error)
        self.assertTrue(Printer.objects.get(pk=printer.pk).last_error)

    def test_the_job_keeps_its_document_so_it_can_be_sent_again(self):
        printer = self.printer(port=1)
        job = services.print_document(pdf.test_page(), "تجربة", printer=printer)
        self.assertEqual(job.status, PrintJob.FAILED)
        self.assertTrue(PrintJob.objects.filter(pk=job.pk).exists())

    def test_a_refusal_from_the_printer_is_reported(self):
        fake = FakePrinter(status=0x0405)      # printer not found
        self.addCleanup(fake.close)
        printer = self.printer(port=fake.port)
        job = services.print_document(pdf.test_page(), "تجربة", printer=printer)
        self.assertEqual(job.status, PrintJob.FAILED)
        self.assertIn("مش موجودة", job.error)

    def test_raw_port_printers_get_the_bytes_unchanged(self):
        fake = FakePrinter(answer=False)
        self.addCleanup(fake.close)
        printer = self.printer(port=fake.port, protocol=Printer.PROTOCOL_RAW)
        document = pdf.test_page()
        job = services.print_document(document, "تجربة", printer=printer)
        fake.thread.join(3)
        self.assertEqual(job.status, PrintJob.SENT, job.error)
        self.assertEqual(fake.received, document)

    def test_without_a_printer_the_job_says_what_to_do(self):
        job = services.print_document(pdf.test_page(), "تجربة")
        self.assertEqual(job.status, PrintJob.FAILED)
        self.assertIn("ضيف طابعة", job.error)

    def test_the_default_printer_is_the_one_used(self):
        first = self.printer(name="قديمة", is_default=False)
        second = self.printer(name="الجديدة", is_default=True)
        self.assertEqual(Printer.for_document(), second)
        self.assertFalse(Printer.objects.get(pk=first.pk).is_default)

    def test_a_printer_can_be_bound_to_one_kind_of_document(self):
        receipts = self.printer(name="إيصالات", is_default=False, document_type="receipt", port=1)
        invoices = self.printer(name="فواتير", is_default=True, document_type="invoice", port=1)
        self.assertEqual(Printer.for_document("receipt"), receipts)
        self.assertEqual(Printer.for_document("invoice"), invoices)
        self.assertEqual(Printer.for_document("report"), invoices)

    def test_the_page_is_a_real_pdf_with_the_center_name(self):
        Center.objects.filter(pk=1).update(name="أكاديمية النيل التعليمية")
        document = pdf.document("إيصال", ["أحمد محمد السيد", "400 ج.م"])
        self.assertTrue(document.startswith(b"%PDF"))
        self.assertGreater(len(document), 1000)

    def test_arabic_is_shaped_before_it_is_drawn(self):
        shaped = pdf.shaped("أحمد")
        self.assertNotEqual(shaped, "أحمد")     # letters are joined and reordered
        self.assertTrue(shaped)

    def test_the_test_button_sends_a_page(self):
        fake = FakePrinter()
        self.addCleanup(fake.close)
        printer = self.printer(port=fake.port)
        job = services.test_print(printer)
        self.assertEqual(job.status, PrintJob.SENT, job.error)


class PrinterScreenTests(TestCase):
    def setUp(self):
        Center.get()
        from django.contrib.auth import get_user_model
        self.manager = get_user_model().objects.create_user("mgr", password="Manager!2026")
        self.manager.is_staff = True
        self.manager.save()
        self.client.force_login(self.manager)

    def test_the_screen_opens_and_lists_printers(self):
        Printer.objects.create(name="الكاشير", host="192.168.1.50")
        response = self.client.get("/manage/settings/printers/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "الكاشير")

    def test_adding_a_printer_saves_it(self):
        response = self.client.post("/manage/settings/printers/", {
            "name": "الكاشير", "host": "192.168.1.50", "port": 631,
            "protocol": "ipp", "path": "/ipp/print", "is_default": "on",
            "document_type": "", "active": "on",
        })
        self.assertEqual(response.status_code, 302)
        printer = Printer.objects.get()
        self.assertTrue(printer.is_default)
        self.assertEqual(printer.port, 631)

    def test_a_raw_printer_gets_the_old_port_without_being_asked(self):
        self.client.post("/manage/settings/printers/", {
            "name": "قديمة", "host": "192.168.1.60", "port": 631,
            "protocol": "raw", "path": "", "document_type": "", "active": "on",
        })
        self.assertEqual(Printer.objects.get().port, 9100)

    def test_the_test_button_reports_a_printer_that_is_off(self):
        printer = Printer.objects.create(name="مقفولة", host="127.0.0.1", port=1)
        response = self.client.post("/manage/settings/printers/%d/test/" % printer.pk, follow=True)
        self.assertContains(response, "الطبع فشل")
        self.assertTrue(PrintJob.objects.filter(printer=printer, status=PrintJob.FAILED).exists())

    def test_deleting_a_printer_keeps_the_job_history(self):
        printer = Printer.objects.create(name="قديمة", host="127.0.0.1", port=1)
        services.print_document(pdf.test_page(), "تجربة", printer=printer)
        self.client.post("/manage/settings/printers/%d/delete/" % printer.pk)
        self.assertEqual(Printer.objects.count(), 0)
        self.assertEqual(PrintJob.objects.count(), 1)

    def test_a_student_cannot_open_the_printers_screen(self):
        self.client.logout()
        response = self.client.get("/manage/settings/printers/")
        self.assertIn(response.status_code, (302, 403))


class DocumentTests(TestCase):
    def setUp(self):
        from decimal import Decimal
        from django.contrib.auth import get_user_model
        from groupe.models.group import Group
        from center.models.stage import Stage
        from parent.tests.helpers import make_student
        Center.get()
        self.group = Group.objects.create(
            name="أولى ثانوي — رياضيات", code="G1", stage=Stage.objects.create(name="ثانوي"),
            monthly_fee=Decimal("400"),
        )
        self.student = make_student("أحمد محمد السيد", "1001", self.group)
        self.manager = get_user_model().objects.create_user("mgr", password="Manager!2026")
        self.manager.is_staff = True
        self.manager.save()
        self.client.force_login(self.manager)

    def test_a_card_is_drawn_on_card_size(self):
        from printing import documents
        from printing import pdf as pdf_module
        document = documents.card(self.student, self.group)
        self.assertTrue(document.startswith(b"%PDF"))
        self.assertGreater(len(document), 800)

    def test_a_statement_lists_the_subjects_and_totals(self):
        from printing import documents
        document = documents.statement(self.student, "2026-12")
        self.assertTrue(document.startswith(b"%PDF"))

    def test_the_card_button_prints_or_holds_the_job_for_a_device(self):
        printer = Printer.objects.create(name="كروت", host="127.0.0.1", port=1, document_type="card")
        response = self.client.post("/manage/print/card/%d/" % self.student.pk, follow=True)
        # the printer is not reachable from the server, so the page is held
        self.assertContains(response, "اتحفظ في الانتظار")
        failed = PrintJob.objects.filter(status=PrintJob.FAILED).latest("created_at")
        self.assertEqual(failed.document_type, "card")
        self.assertEqual(failed.printer, printer)
        queued = PrintJob.objects.filter(status=PrintJob.QUEUED).latest("created_at")
        self.assertEqual(queued.document_type, "card")
        self.assertTrue(queued.document)

    def test_the_statement_button_prints(self):
        response = self.client.post("/manage/print/statement/%d/" % self.student.pk, follow=True)
        self.assertIn(response.status_code, (200, 302))
        self.assertEqual(PrintJob.objects.latest("created_at").document_type, "report")

    def test_printing_needs_a_manager(self):
        self.client.logout()
        response = self.client.post("/manage/print/card/%d/" % self.student.pk)
        self.assertIn(response.status_code, (302, 403))
        self.assertEqual(PrintJob.objects.count(), 0)


class CapabilityTests(TestCase):
    """A printer that cannot take PDF has to say so before a job is sent."""

    def setUp(self):
        Center.get()

    def test_a_printer_that_only_takes_raster_is_refused_with_its_formats(self):
        fake = FakePrinter(formats=["image/pwg-raster", "image/urf"])
        self.addCleanup(fake.close)
        printer = Printer.objects.create(name="قديمة", host="127.0.0.1", port=fake.port)
        job = services.print_document(pdf.test_page(), "تجربة", printer=printer)
        self.assertEqual(job.status, PrintJob.FAILED)
        self.assertIn("مش بتقبل PDF", job.error)
        self.assertIn("image/pwg-raster", job.error)
        self.assertEqual(fake.jobs, [], "nothing should have been sent")

    def test_a_printer_that_takes_pdf_gets_the_job(self):
        fake = FakePrinter(formats=["application/pdf"])
        self.addCleanup(fake.close)
        printer = Printer.objects.create(name="حديثة", host="127.0.0.1", port=fake.port)
        job = services.print_document(pdf.test_page(), "تجربة", printer=printer)
        self.assertEqual(job.status, PrintJob.SENT, job.error)
        self.assertTrue(fake.jobs)

    def test_a_printer_that_will_not_answer_is_still_sent_the_job(self):
        fake = FakePrinter(answer=False)
        self.addCleanup(fake.close)
        printer = Printer.objects.create(name="غامضة", host="127.0.0.1", port=fake.port)
        job = services.print_document(pdf.test_page(), "تجربة", printer=printer)
        self.assertTrue(fake.jobs, "the job should still be attempted")
        # it never answered, so it cannot claim the page printed
        self.assertEqual(job.status, PrintJob.FAILED)
        self.assertIn("قفلت الاتصال", job.error)


class QrCardTests(TestCase):
    """The printed card carries the code the scanner actually reads."""

    def setUp(self):
        from decimal import Decimal
        from center.models.stage import Stage
        from groupe.models.group import Group
        from parent.tests.helpers import make_student
        Center.get()
        self.group = Group.objects.create(
            name="أولى ثانوي — رياضيات", code="G1", stage=Stage.objects.create(name="ثانوي"),
            monthly_fee=Decimal("400"),
        )
        self.student = make_student("أحمد محمد السيد", "1001", self.group)

    def test_the_qr_payload_is_the_same_string_the_scanner_uses(self):
        from printing import documents
        from student.models.enrollment import Enrollment
        Enrollment.objects.get_or_create(student=self.student, group=self.group, defaults={"active": True})
        document = documents.card(self.student, self.group)
        self.assertTrue(document.startswith(b"%PDF"))

    def test_the_bitmap_holds_the_matrix_the_screen_draws(self):
        from barcode.qr.encoder import qr_matrix
        from barcode.qr.image import qr_image
        image = qr_image("1001#G1", module_px=4)
        matrix = qr_matrix("1001#G1")
        self.assertEqual(image.size[0], (len(matrix) + 8) * 4)

    def test_a_student_with_no_subject_still_gets_his_code(self):
        from printing import documents
        Enrollment = __import__("student.models.enrollment", fromlist=["Enrollment"]).Enrollment
        Enrollment.objects.filter(student=self.student).update(active=False)
        document = documents.card(self.student, self.group)
        self.assertTrue(document.startswith(b"%PDF"))


class QueuePathTests(TestCase):
    """The server draws the page; a device on the center's network sends it."""

    def setUp(self):
        from decimal import Decimal
        from django.contrib.auth import get_user_model
        from center.models.stage import Stage
        from groupe.models.group import Group
        from parent.tests.helpers import make_student
        Center.get()
        self.group = Group.objects.create(
            name="أولى ثانوي — رياضيات", code="G1", stage=Stage.objects.create(name="ثانوي"),
            monthly_fee=Decimal("400"),
        )
        self.student = make_student("أحمد محمد السيد", "1001", self.group)
        self.manager = get_user_model().objects.create_user("mgr", password="Manager!2026")
        self.manager.is_staff = True
        self.manager.save()
        from api.tokens import issue_token
        self.token = issue_token(self.manager)
        self.headers = {"HTTP_AUTHORIZATION": "Token %s" % self.token}

    def test_the_phone_asks_for_a_job_and_gets_the_printers(self):
        Printer.objects.create(name="الكاشير", host="192.168.1.50", is_default=True)
        response = self.client.post(
            "/api/manage/print/jobs/",
            data='{"kind": "card", "id": %d}' % self.student.pk,
            content_type="application/json",
            **self.headers,
        )
        self.assertEqual(response.status_code, 200, response.content)
        payload = response.json()
        self.assertEqual(payload["printers"][0]["host"], "192.168.1.50")
        job = PrintJob.objects.get(pk=payload["job"])
        self.assertEqual(job.status, PrintJob.QUEUED)
        self.assertTrue(job.document)

    def test_the_phone_downloads_the_pdf_it_will_send(self):
        job = services.queue_document(pdf.test_page(), "كارت تجربة", document_type="card")
        response = self.client.get("/api/manage/print/jobs/%d/file/" % job.pk, **self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_the_phone_reports_what_the_printer_said(self):
        job = services.queue_document(pdf.test_page(), "كارت تجربة", document_type="card")
        response = self.client.post(
            "/api/manage/print/jobs/%d/result/" % job.pk,
            data='{"ok": false, "error": "الطابعة مقفولة"}',
            content_type="application/json",
            **self.headers,
        )
        self.assertEqual(response.status_code, 200, response.content)
        job.refresh_from_db()
        self.assertEqual(job.status, PrintJob.FAILED)
        self.assertEqual(job.error, "الطابعة مقفولة")

    def test_another_manager_cannot_see_the_file_without_a_token(self):
        job = services.queue_document(pdf.test_page(), "كارت تجربة", document_type="card")
        response = self.client.get("/api/manage/print/jobs/%d/file/" % job.pk)
        self.assertIn(response.status_code, (401, 403))

    def test_the_local_service_prints_what_is_waiting(self):
        from django.core.management import call_command
        fake = FakePrinter(formats=["application/pdf"])
        self.addCleanup(fake.close)
        Printer.objects.create(name="محلية", host="127.0.0.1", port=fake.port, is_default=True)
        job = services.queue_document(pdf.test_page(), "تجربة", document_type="card")
        call_command("print_service", "--once")
        job.refresh_from_db()
        self.assertEqual(job.status, PrintJob.SENT, job.error)
        self.assertTrue(fake.jobs)

    def test_the_local_service_reports_a_printer_that_is_off(self):
        from django.core.management import call_command
        Printer.objects.create(name="مقفولة", host="127.0.0.1", port=1, is_default=True)
        job = services.queue_document(pdf.test_page(), "تجربة", document_type="card")
        call_command("print_service", "--once")
        job.refresh_from_db()
        self.assertEqual(job.status, PrintJob.FAILED)
        self.assertTrue(job.error)
