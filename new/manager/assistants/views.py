from datetime import time

from django.contrib import messages
from django.shortcuts import redirect
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_POST

from center import services
from assistant.models.assistant import Assistant
from manager.settings.views import _month_options

def assistants_page(request):
    """Who is in today, each assistant's month, and one assistant's day-by-day log."""
    day = services.today()
    key = services.month_key(request.GET.get("month") or None)
    rows = services.assistants_overview(day=day, key=key)
    selected = None
    wanted = request.GET.get("assistant") or ""
    if wanted:
        selected = next((row for row in rows if str(row["assistant"].pk) == str(wanted)), None)
    context = {
        "rows": rows,
        "month_key": key,
        "month_label": services.month_label(key),
        "today_label": "%s %s" % (
            services.weekday_label(services.js_weekday(day)),
            services.date_label(day),
        ),
        "month_options": _month_options(),
        "selected": selected,
        "log": services.assistant_log(selected["assistant"], key) if selected else [],
    }
    return render(request, "manager/assistants/assistants.html", context)


@require_POST
def assistant_shift_start(request):
    """The start time the lateness figure is measured against, set from the page."""
    assistant = Assistant.objects.filter(pk=request.POST.get("assistant_id")).first()
    if assistant is None:
        messages.error(request, "المساعد ده مش موجود.")
        return redirect("assistants")
    raw = (request.POST.get("shift_start") or "").strip()
    value = None
    if raw:
        try:
            hour, minute = raw.split(":")[:2]
            value = time(int(hour), int(minute))
        except (ValueError, TypeError):
            messages.error(request, "وقت غير صالح — اكتبه زي 15:00.")
            return redirect("assistants")
    assistant.shift_start = value
    assistant.save(update_fields=["shift_start"])
    if value:
        messages.success(request, "بداية الشغل اتحفظت: %s (فيه ١٠ دقايق سماح)." % value.strftime("%H:%M"))
    else:
        messages.success(request, "بداية الشغل اتشالت — مفيش حساب تأخير للمساعد ده.")
    key = services.month_key(request.POST.get("month") or None)
    return redirect("%s?month=%s&assistant=%s" % (reverse("assistants"), key, assistant.pk))


@require_POST
def assistant_notice(request):
    """Send one assistant's month notice now, without waiting for the month's end."""
    assistant = Assistant.objects.select_related("user").filter(pk=request.POST.get("assistant_id")).first()
    key = services.month_key(request.POST.get("month") or None)
    if assistant is None:
        messages.error(request, "المساعد ده مش موجود.")
        return redirect("assistants")
    notice = services.send_assistant_month_notice(assistant, key, allow_open_month=True)
    if notice is None:
        messages.info(request, "مفيش حضور مسجل في الشهر ده، أو الإشعار اتبعت قبل كده.")
    else:
        messages.success(request, "تم إرسال إشعار الشهر: %s" % notice.title)
    return redirect("%s?month=%s&assistant=%s" % (reverse("assistants"), key, assistant.pk))
