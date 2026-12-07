from django.urls import path

from . import views

app_name = "conversations"

urlpatterns = [
    path("", views.history, name="history"),
    path("<uuid:pk>/export/", views.export, name="export"),
]
