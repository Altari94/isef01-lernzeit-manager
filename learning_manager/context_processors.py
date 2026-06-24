from .models import Lernziel


def stoppuhr_widget_context(request):
    return {
        "stoppuhr_lernziele": Lernziel.objects.order_by("-erstellt_am"),
    }
