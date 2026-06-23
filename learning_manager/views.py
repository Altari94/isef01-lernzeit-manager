from django.shortcuts import redirect, render

from .forms import LernzielForm
from .models import Lernziel


def lernziele(request):
    """
    UC01: Lernziele festlegen.

    Verarbeitet neue Lernziele und stellt gespeicherte Lernziele
    für die Lernzielübersicht bereit.
    """
    if request.method == "POST":
        form = LernzielForm(request.POST)

        if form.is_valid():
            form.save()
            return redirect("lernziele")
    else:
        form = LernzielForm()

    lernziele_liste = Lernziel.objects.order_by("-erstellt_am")

    return render(
        request,
        "learning_manager/lernziele.html",
        {
            "form": form,
            "lernziele": lernziele_liste,
        },
    )

def planung(request):
    lernziele_liste = list(Lernziel.objects.order_by("-erstellt_am"))
    ausgewaehltes_lernziel = None
    ausgewaehlte_id = request.GET.get("lernziel")

    if lernziele_liste:
        if ausgewaehlte_id:
            try:
                ausgewaehltes_lernziel = next(
                    lernziel for lernziel in lernziele_liste
                    if lernziel.pk == int(ausgewaehlte_id)
                )
            except (StopIteration, ValueError):
                ausgewaehltes_lernziel = lernziele_liste[0]
        else:
            ausgewaehltes_lernziel = lernziele_liste[0]

    return render(
        request,
        "learning_manager/planung.html",
        {
            "lernziele": lernziele_liste,
            "ausgewaehltes_lernziel": ausgewaehltes_lernziel,
        },
    )
