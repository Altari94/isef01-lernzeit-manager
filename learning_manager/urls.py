from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("lernziele/", views.lernziele, name="lernziele"),
    path("planung/", views.planung, name="planung"),
    path("auswertung/", views.auswertung, name="auswertung"),
    path("lernzeit-speichern/", views.lernzeit_speichern, name="lernzeit_speichern"),
]
