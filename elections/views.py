from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.formats import date_format
from django.views.decorators.http import require_POST

from comptes.decorators import role_requis
from .models import Election

S = Election.Statut

# action -> (statut de départ, statut d'arrivée, libellé du bouton, message de succès)
TRANSITIONS = {
    "ouvrir_campagne": (S.BROUILLON, S.CAMPAGNE, "Ouvrir la campagne", "La campagne est ouverte."),
    "ouvrir_vote": (S.CAMPAGNE, S.VOTE_OUVERT, "Ouvrir le vote", "Le vote est ouvert."),
    "cloturer": (S.VOTE_OUVERT, S.VOTE_FERME, "Clôturer le vote", "Le vote est clôturé."),
    "publier": (S.VOTE_FERME, S.PUBLIE, "Publier les résultats", "Les résultats sont publiés."),
}

# Pour chaque statut, la prochaine action possible (PUBLIE : plus rien à faire)
ACTION_SUIVANTE = {depart: action for action, (depart, *_reste) in TRANSITIONS.items()}

# Actions pour lesquelles on demande une confirmation dans le navigateur
A_CONFIRMER = {"ouvrir_vote", "cloturer", "publier"}


@role_requis("admin")
def gestion(request):
    """Tableau de bord de l'administrateur : une carte par élection."""
    lignes = []
    for election in Election.objects.all():
        action = ACTION_SUIVANTE.get(election.statut)
        lignes.append({
            "election": election,
            "action": action,
            "libelle": TRANSITIONS[action][2] if action else None,
            "confirmer": action in A_CONFIRMER,
            "listes_validees": election.listes.filter(statut="validee").count(),
            "listes_total": election.listes.count(),
        })
    return render(request, "elections/gestion.html", {"lignes": lignes})


@require_POST
@role_requis("admin")
def changer_statut(request, pk, action):
    """Fait avancer une élection d'une étape (jamais en arrière, jamais en sautant une étape)."""
    if action not in TRANSITIONS:
        raise Http404("Action inconnue.")
    election = get_object_or_404(Election, pk=pk)
    depart, arrivee, _libelle, succes = TRANSITIONS[action]

    if election.statut != depart:
        messages.error(request, f"Action impossible : l'élection est « {election.get_statut_display()} ».")
        return redirect("elections:gestion")

    if action == "ouvrir_vote":
        if election.nombre_electeurs == 0:
            messages.error(request, "Impossible d'ouvrir le vote : aucun électeur n'est inscrit.")
            return redirect("elections:gestion")
        if not election.listes.filter(statut="validee").exists():
            messages.error(request, "Impossible d'ouvrir le vote : aucune liste candidate n'est validée.")
            return redirect("elections:gestion")

    election.statut = arrivee
    election.save(update_fields=["statut", "modifie_le"])
    messages.success(request, f"{election.titre} : {succes}")

    # Le vote exige le bon statut ET d'être dans la plage horaire : on prévient l'admin
    if action == "ouvrir_vote":
        maintenant = timezone.now()
        if maintenant < election.date_debut_vote:
            debut = date_format(timezone.localtime(election.date_debut_vote), "DATETIME_FORMAT")
            messages.warning(request, f"Les étudiants pourront voter à partir du {debut}.")
        elif maintenant > election.date_fin_vote:
            messages.warning(request, "La date de fin du vote est déjà dépassée : personne ne pourra voter. Modifiez les dates.")

    return redirect("elections:gestion")
