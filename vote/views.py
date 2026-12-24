from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.contrib.auth.decorators import login_required

from elections.models import Election, InscriptionElectorale
from campagnes.models import ListeCandidate
from .models import Bulletin


@login_required
def voter(request, election_id):
    """Page de vote + enregistrement atomique."""
    election = get_object_or_404(Election, pk=election_id)

    # ---------- 1. Contrôles d'accès ----------

    # Rôle : seul un étudiant vote
    if not request.user.is_etudiant:
        raise PermissionDenied("Seuls les étudiants peuvent voter.")

    # Inscription sur la liste électorale
    try:
        inscription = InscriptionElectorale.objects.get(
            election=election, etudiant=request.user
        )
    except InscriptionElectorale.DoesNotExist:
        raise PermissionDenied(
            "Vous n'êtes pas inscrit sur la liste électorale de cette élection."
        )

    # Déjà voté ?
    if inscription.a_vote:
        messages.info(request, "Vous avez déjà voté. Le vote est définitif.")
        return redirect('home')

    # Vote ouvert (statut + plage horaire)
    if not election.est_ouverte_au_vote:
        raise PermissionDenied(
            "Le vote n'est pas ouvert (ou hors plage horaire)."
        )

    # ---------- 2. Traitement du formulaire ----------

    if request.method == 'POST':
        choix = request.POST.get('choix')

        if not choix:
            messages.error(request, "Vous devez faire un choix.")
            return redirect('vote:voter', election_id=election.id)

        # Re-vérification dans la transaction (contre les double-clics)
        with transaction.atomic():
            # select_for_update : n'a d'effet qu'avec PostgreSQL/MySQL
            # (sans effet sur SQLite, mais le code reste correct)
            inscription = (InscriptionElectorale.objects
                           .select_for_update()
                           .get(pk=inscription.pk))

            if inscription.a_vote:
                raise PermissionDenied("Vous avez déjà voté.")

            # Liste choisie ou blanc
            if choix == 'blanc':
                liste = None
            else:
                liste = get_object_or_404(
                    ListeCandidate,
                    pk=int(choix),
                    election=election,
                    statut=ListeCandidate.Statut.VALIDEE,
                )

            Bulletin.objects.create(election=election, liste=liste)
            inscription.a_vote = True
            inscription.save()

        return redirect('vote:confirmation')

    # ---------- 3. GET : afficher le formulaire ----------

    listes = ListeCandidate.objects.filter(
        election=election,
        statut=ListeCandidate.Statut.VALIDEE,
    ).order_by('nom')

    return render(request, 'vote/voter.html', {
        'election': election,
        'listes': listes,
    })


@login_required
def confirmation(request):
    """Page de confirmation — SANS rappeler le choix (vote secret)."""
    return render(request, 'vote/confirmation.html')
