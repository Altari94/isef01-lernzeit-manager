from .models import LernzeitSession, Lernziel


def _format_dauer(total_seconds):
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def stoppuhr_widget_context(request):
    letzte_lernzeit_session = None
    session_id = request.GET.get("lernzeit_session")

    if session_id:
        try:
            session = LernzeitSession.objects.select_related("lernziel").get(pk=int(session_id))
        except (LernzeitSession.DoesNotExist, TypeError, ValueError):
            session = None
        if session is not None:
            letzte_lernzeit_session = {
                "lernziel": session.lernziel.modulname,
                "dauer": _format_dauer(session.dauer_sekunden),
            }

    return {
        "stoppuhr_lernziele": Lernziel.objects.order_by("-erstellt_am"),
        "letzte_lernzeit_session": letzte_lernzeit_session,
    }
