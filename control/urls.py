from django.urls import path

from control import views

urlpatterns = [
    path("request/", views.ask, name="control_ask"),
    path("control/", views.board, name="control_board"),
    path("control/approve/<int:pk>/", views.approve, name="control_approve"),
    path("control/reject/<int:pk>/", views.reject_request, name="control_reject"),
]
