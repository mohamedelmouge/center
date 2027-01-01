from django.urls import reverse


def center_url(request, name):
    """A URL that stays inside the center the request came in on.

    A center is mounted at ``/c/<slug>/``; a plain ``reverse()`` would send the
    browser to ``/manage/`` and land it on whatever database the server keeps by
    default. Every link the panel builds goes through here.
    """
    path = reverse(name)
    row = getattr(request, "center", None) if request is not None else None
    slug = getattr(row, "slug", "") if row is not None else ""
    return f"/c/{slug}{path}" if slug else path


def manager_nav_items(request=None):
    return [
        {"name": "dashboard", "url": center_url(request, "dashboard"), "label": "لوحة التحكم"},
        {"name": "attendance", "url": center_url(request, "attendance"), "label": "تسجيل الحضور"},
        {"name": "students", "url": center_url(request, "students"), "label": "الطلاب"},
        {"name": "assistants", "url": center_url(request, "assistants"), "label": "حضور المساعدين"},
        {"name": "accounts", "url": center_url(request, "accounts"), "label": "حسابات الطلاب"},
        {"name": "parents", "url": center_url(request, "parents"), "label": "أولياء الأمور"},
        {"name": "comments", "url": center_url(request, "comments"), "label": "تعليقات أولياء الأمور"},
        {"name": "announcements", "url": center_url(request, "announcements"), "label": "الإعلانات"},
        {"name": "groups", "url": center_url(request, "groups"), "label": "المجموعات"},
        {"name": "exams", "url": center_url(request, "exams"), "label": "الامتحانات والدرجات"},
        {"name": "payments", "url": center_url(request, "payments"), "label": "دفع الطلاب"},
        {"name": "money", "url": center_url(request, "money"), "label": "الإيرادات والمصروفات"},
        {"name": "teachers", "url": center_url(request, "teachers"), "label": "المدرسون"},
        {"name": "reports", "url": center_url(request, "reports"), "label": "التقارير"},
        {"name": "cards", "url": center_url(request, "cards"), "label": "طباعة الكروت"},
        {"name": "videos", "url": center_url(request, "videos"), "label": "فيديوهات الطلبة"},
        {"name": "devices", "url": center_url(request, "devices"), "label": "الأجهزة"},
        {"name": "settings", "url": center_url(request, "settings"), "label": "الإعدادات"},
    ]


def student_nav_items(request=None):
    return [
        {"name": "student_home", "url": center_url(request, "student_home"), "label": "نظرة عامة"},
        {"name": "student_attendance", "url": center_url(request, "student_attendance"), "label": "حضوري"},
        {"name": "student_grades", "url": center_url(request, "student_grades"), "label": "درجاتي"},
        {"name": "student_payments", "url": center_url(request, "student_payments"), "label": "مدفوعاتي"},
        {"name": "student_card", "url": center_url(request, "student_card"), "label": "كارت الطالب"},
        {"name": "student_videos", "url": center_url(request, "student_videos"), "label": "الحصص المصورة"},
    ]


def nav_items():
    return manager_nav_items()
