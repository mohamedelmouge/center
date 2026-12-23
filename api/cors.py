"""CORS for the JSON API only.

The student app ships its pages inside the APK, so they run from a ``file://``
origin (which browsers send as ``Origin: null``) and call the server over the
local network. Only ``/api/`` is opened up; the two web portals keep the
default same-origin behaviour. Tokens travel in a header, never a cookie, so a
wildcard origin carries no credentials.
"""

API_PREFIX = "/api/"


class ApiCorsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.path.startswith(API_PREFIX):
            return self.get_response(request)
        if request.method == "OPTIONS":
            from django.http import HttpResponse

            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)
        response["Access-Control-Allow-Origin"] = "*"
        response["Access-Control-Allow-Headers"] = "Authorization, Content-Type, X-Api-Token, X-Device-Id"
        response["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        response["Access-Control-Max-Age"] = "600"
        return response
