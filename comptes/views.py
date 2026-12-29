from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from elections.models import Election


@login_required
def home(request):
    """
    Page d'accueil. L'administrateur voit toutes les élections (brouillons compris) ;
    les autres ne voient que celles qui ont dépassé le stade de brouillon.
    """
    elections = Election.objects.all()
    if not request.user.is_admin:
        elections = elections.exclude(statut=Election.Statut.BROUILLON)
    return render(request, "comptes/home.html", {"elections": elections})
