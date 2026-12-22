from django.http import JsonResponse

def json_response(data, status=200):
    return JsonResponse(data, status=status, json_dumps_params={"ensure_ascii": False})


def error(message, status, code):
    return json_response({"error": message, "code": code}, status=status)
