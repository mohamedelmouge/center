from django.urls import path

from printing import views

urlpatterns = [
    path("manage/settings/printers/", views.printers_page, name="printers"),
    path("manage/settings/printers/<int:pk>/edit/", views.printer_edit, name="printer_edit"),
    path("manage/settings/printers/<int:pk>/delete/", views.printer_delete, name="printer_delete"),
    path("manage/settings/printers/<int:pk>/test/", views.printer_test, name="printer_test"),
    path("manage/print/card/<int:pk>/", views.print_card, name="print_card"),
    path("manage/print/statement/<int:pk>/", views.print_statement, name="print_statement"),
]
