from django.urls import path

from center.access.guards import student_required
from student.card.views import card_page


urlpatterns = [
    path("student/card/", student_required(card_page), name="student_card"),
]
