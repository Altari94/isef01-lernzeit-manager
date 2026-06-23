from django.shortcuts import render
from .forms import LernzielForm


def lernziele(request):
    form = LernzielForm()

    return render(
        request,
        "learning_manager/lernziele.html",
        {
            "form": form,
        }
    )