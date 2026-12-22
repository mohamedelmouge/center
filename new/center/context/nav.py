from django.urls import reverse

def manager_nav_items():
    return [
        {"name": "dashboard", "url": reverse("dashboard"), "label": "لوحة التحكم"},
        {"name": "attendance", "url": reverse("attendance"), "label": "تسجيل الحضور"},
        {"name": "students", "url": reverse("students"), "label": "الطلاب"},
        {"name": "assistants", "url": reverse("assistants"), "label": "حضور المساعدين"},
        {"name": "accounts", "url": reverse("accounts"), "label": "حسابات الطلاب"},
        {"name": "parents", "url": reverse("parents"), "label": "أولياء الأمور"},
        {"name": "comments", "url": reverse("comments"), "label": "تعليقات أولياء الأمور"},
        {"name": "announcements", "url": reverse("announcements"), "label": "الإعلانات"},
        {"name": "groups", "url": reverse("groups"), "label": "المجموعات"},
        {"name": "exams", "url": reverse("exams"), "label": "الامتحانات والدرجات"},
        {"name": "payments", "url": reverse("payments"), "label": "دفع الطلاب"},
        {"name": "money", "url": reverse("money"), "label": "الإيرادات والمصروفات"},
        {"name": "teachers", "url": reverse("teachers"), "label": "المدرسون"},
        {"name": "reports", "url": reverse("reports"), "label": "التقارير"},
        {"name": "cards", "url": reverse("cards"), "label": "طباعة الكروت"},
        {"name": "videos", "url": reverse("videos"), "label": "فيديوهات الطلبة"},
        {"name": "devices", "url": reverse("devices"), "label": "الأجهزة"},
        {"name": "settings", "url": reverse("settings"), "label": "الإعدادات"},
    ]


def student_nav_items():
    return [
        {"name": "student_home", "url": reverse("student_home"), "label": "نظرة عامة"},
        {"name": "student_attendance", "url": reverse("student_attendance"), "label": "حضوري"},
        {"name": "student_grades", "url": reverse("student_grades"), "label": "درجاتي"},
        {"name": "student_payments", "url": reverse("student_payments"), "label": "مدفوعاتي"},
        {"name": "student_card", "url": reverse("student_card"), "label": "كارت الطالب"},
        {"name": "student_videos", "url": reverse("student_videos"), "label": "الحصص المصورة"},
    ]


def nav_items():
    return manager_nav_items()
