import csv

from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import render, get_object_or_404
from django.utils import timezone
from django.core.exceptions import PermissionDenied
from django.contrib.auth.decorators import login_required

from elections.models import Election
from vote.models import Bulletin


@login_required
def resultats(request, election_id):
    """Affiche les résultats. Bloqué avant clôture."""
    election = get_object_or_404(Election, pk=election_id)

    # ⚠️ Règle du sujet : rien avant clôture
    if not election.resultats_disponibles:
        raise PermissionDenied(
            "Les résultats ne sont disponibles qu'après la clôture du vote."
        )

    # Agrégats par liste
    resultats_qs = (Bulletin.objects
                    .filter(election=election, liste__isnull=False)
                    .values('liste__nom')
                    .annotate(total=Count('id'))
                    .order_by('-total'))

    blancs = Bulletin.objects.filter(
        election=election, liste__isnull=True
    ).count()

    votants = election.nombre_participants
    inscrits = election.nombre_electeurs
    participation = election.taux_participation

    return render(request, 'resultats/resultats.html', {
        'election': election,
        'resultats': resultats_qs,
        'blancs': blancs,
        'votants': votants,
        'inscrits': inscrits,
        'participation': participation,
    })


@login_required
def export_csv(request, election_id):
    """Export CSV des résultats. Réservé admin, après clôture."""
    # Réservé admin
    if not request.user.is_admin:
        raise PermissionDenied("Export réservé à l'administrateur.")

    election = get_object_or_404(Election, pk=election_id)

    if not election.resultats_disponibles:
        raise PermissionDenied(
            "Les résultats ne sont disponibles qu'après la clôture du vote."
        )

    voix = (Bulletin.objects
            .filter(election=election, liste__isnull=False)
            .values('liste__nom')
            .annotate(total=Count('id'))
            .order_by('-total'))

    blancs = Bulletin.objects.filter(
        election=election, liste__isnull=True
    ).count()

    votants = election.nombre_participants
    inscrits = election.nombre_electeurs
    total_exprimes = votants or 1  # évite division par 0

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = (
        f'attachment; filename="resultats_{election.id}_'
        f'{timezone.now():%Y%m%d}.csv"'
    )

    writer = csv.writer(response, delimiter=';')

    # Métadonnées
    writer.writerow(['election', election.titre])
    writer.writerow(['annee_academique', election.annee_academique])
    writer.writerow(['statut', election.get_statut_display()])
    writer.writerow(['inscrits', inscrits])
    writer.writerow(['votants', votants])
    writer.writerow(['taux_participation', f"{election.taux_participation} %"])
    writer.writerow([])

    # Détail par liste
    writer.writerow(['liste', 'voix', 'pourcentage'])
    for v in voix:
        pct = round((v['total'] / total_exprimes) * 100, 2)
        writer.writerow([v['liste__nom'], v['total'], pct])
    writer.writerow([
        'Vote blanc',
        blancs,
        round((blancs / total_exprimes) * 100, 2),
    ])

    return response