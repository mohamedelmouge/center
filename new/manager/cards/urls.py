from django.urls import path

from center.access.guards import management_required
from manager.cards.views import cards_page


urlpatterns = [
    path("manage/cards/", management_required(cards_page), name="cards"),
]
