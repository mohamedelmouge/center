


urlpatterns=[
    path("manage/cards/", management_required(views.cards_page), name="cards"),
]