from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("dashboard/demodaten-laden/", views.demodaten_laden, name="demodaten_laden"),
    path("dashboard/alle-daten-loeschen/", views.alle_daten_loeschen, name="alle_daten_loeschen"),
    path("lernziele/", views.lernziele, name="lernziele"),
    path("planung/", views.planung, name="planung"),
    path("auswertung/", views.auswertung, name="auswertung"),
    path("lernzeit-speichern/", views.lernzeit_speichern, name="lernzeit_speichern"),
]
