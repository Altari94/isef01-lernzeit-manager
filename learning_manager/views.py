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
    return render(request, "learning_manager/planung.html")