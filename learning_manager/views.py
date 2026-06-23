from django.shortcuts import redirect, render
from .forms import LernzielForm


def lernziele(request):
    """
    UC01: Lernziele festlegen.

    Verarbeitet das Formular zur Anlage eines Lernziels
    und speichert gültige Eingaben über das Django ORM.
    """
    if request.method == "POST":
        form = LernzielForm(request.POST)

        if form.is_valid():
            form.save()
            return redirect("lernziele")
    else:
        form = LernzielForm()

    return render(
        request,
        "learning_manager/lernziele.html",
        {
            "form": form,
        },
    )