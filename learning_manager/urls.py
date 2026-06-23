from django.urls import path
from . import views

urlpatterns = [
    path("lernziele/", views.lernziele, name="lernziele"),
    path("planung/", views.planung, name="planung"),
]