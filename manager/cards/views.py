from django.shortcuts import render

from barcode.qr.render import qr_svg
from center import services
from groupe.models.group import Group
from student.models.enrollment import Enrollment

def cards_page(request):
    groups = list(Group.objects.all())
    group_id = request.GET.get("group") or (groups[0].pk if groups else None)
    group = next((item for item in groups if str(item.pk) == str(group_id)), None)
    cards = []
    if group:
        for student in services.students_in_group(group):
            # one card per student, a barcode for every subject he is enrolled in
            rows = list(
                Enrollment.objects.filter(student=student, active=True)
                .select_related("group")
                .order_by("group__subject__name")
            )
            barcodes = [
                {
                    "label": item.group.name,
                    "code": "%s#%s" % (student.code, item.group.code),
                    "svg": qr_svg("%s#%s" % (student.code, item.group.code)),
                }
                for item in rows
            ]
            if not barcodes:
                barcodes = [
                    {"label": group.name, "code": student.code, "svg": qr_svg(student.code)}
                ]
            cards.append({"student": student, "barcodes": barcodes})
    return render(
        request,
        "manager/cards/cards.html",
        {"groups": groups, "group": group, "cards": cards, "group_id": str(group_id or "")},
    )
