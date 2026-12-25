"""An assistant only ever gets JSON, so the money strip can do its job.

The strip works on JSON. A file answer would walk straight past it, so an
assistant is refused anything that is not a JSON screen.
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.test.client import Client
from django.urls import path

from api.tokens import issue_token
from center.models.center import Center

User = get_user_model()


def a_file_view(request):
    from django.http import HttpResponse

    return HttpResponse(b"%PDF-1.4 money", content_type="application/pdf")


urlpatterns = [path("api/manage/audit-file/", a_file_view)]


class AssistantSurfaceTests(TestCase):
    def setUp(self):
        Center.get()
        self.user = User.objects.create_user(username="asst", password="assistant-pass-123")
        from assistant.models.assistant import Assistant

        Assistant.objects.create(user=self.user)
        self.token = issue_token(self.user)

    def test_an_assistant_is_refused_a_file_answer(self):
        import manager.app.base as base

        base_view = base.api_manager(a_file_view)
        request = Client().get("/api/manage/audit-file/", HTTP_AUTHORIZATION=f"Bearer {self.token}").wsgi_request
        response = base_view(request)
        import json

        self.assertEqual(response.status_code, 403)
        self.assertEqual(json.loads(response.content)["code"], "assistant_forbidden")
