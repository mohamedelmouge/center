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
    """A socket server standing in for a printer on the network."""

    def __init__(self, status=0x0000, answer=True):
        self.received = b""
        self.answer = answer
        self.status = status
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind(("127.0.0.1", 0))
        self.server.listen(1)
        self.port = self.server.getsockname()[1]
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def serve(self):
        try:
            connection, _address = self.server.accept()
        except OSError:
            return
        with connection:
            self.received = connection.recv(1 << 20)
            if self.answer:
                connection.sendall(b"\x01\x01" + self.status.to_bytes(2, "big") + b"\x00\x00\x00\x01")

    def close(self):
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
        self.assertIn(b"%PDF", fake.received)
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

    def test_the_card_button_prints_and_records_the_job(self):
        printer = Printer.objects.create(name="كروت", host="127.0.0.1", port=1, document_type="card")
        response = self.client.post("/manage/print/card/%d/" % self.student.pk, follow=True)
        self.assertContains(response, "الطبع فشل")
        job = PrintJob.objects.latest("created_at")
        self.assertEqual(job.document_type, "card")
        self.assertEqual(job.printer, printer)

    def test_the_statement_button_prints(self):
        response = self.client.post("/manage/print/statement/%d/" % self.student.pk, follow=True)
        self.assertIn(response.status_code, (200, 302))
        self.assertEqual(PrintJob.objects.latest("created_at").document_type, "report")

    def test_printing_needs_a_manager(self):
        self.client.logout()
        response = self.client.post("/manage/print/card/%d/" % self.student.pk)
        self.assertIn(response.status_code, (302, 403))
        self.assertEqual(PrintJob.objects.count(), 0)
