"""One shape for a refusal, whichever layer raised it.

Django raises its own exceptions for an oversized body or a bad request and
answers with an HTML page. The apps parse JSON, so on an /api/ path those
answers are turned into the same {"error", "code"} shape every other refusal
uses - and no technical page is ever handed to a phone.
"""
from django.core.exceptions import RequestDataTooBig
from django.http import JsonResponse

API_PREFIX = "/api/"


class ApiErrorMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        if not (request.path or "").startswith(API_PREFIX):
            return None
        if isinstance(exception, RequestDataTooBig):
            return JsonResponse(
                {"error": "الطلب أكبر من المسموح.", "code": "too_big"}, status=413
            )
        return None
