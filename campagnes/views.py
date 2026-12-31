
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from comptes.decorators import role_requis
from elections.models import Election

from .models import ListeCandidate, Programme

from .forms import (
    ListeCandidateForm,
    MembreListeFormSet,
    ProgrammeForm,
    CreationListeForm,
    ValidationListeForm,
    ValidationProgrammeForm,
)


def election_courante():
    """Récupère l'élection la plus récente qui n'est pas en brouillon."""

    return (
        Election.objects
        .exclude(statut=Election.Statut.BROUILLON)
        .order_by("-date_debut_campagne")
        .first()
    )


def liste_publiques(request):
    """Affiche les listes candidates validées."""

    election = election_courante()

    listes = ListeCandidate.objects.filter(
        statut=ListeCandidate.Statut.VALIDEE
    ).select_related(
        "election",
        "directeur"
    ).prefetch_related(
        "membres"
    )

    if election:
        listes = listes.filter(election=election)

    return render(
        request,
        "campagnes/liste_publiques.html",
        {
            "listes": listes,
            "election": election,
        }
    )


def detail_liste(request, candidature_id):
    """Affiche les détails d'une liste candidate."""

    liste = get_object_or_404(
        ListeCandidate.objects.select_related(
            "election",
            "directeur"
        ).prefetch_related("membres"),
        pk=candidature_id,
        statut=ListeCandidate.Statut.VALIDEE,
    )

    return render(
        request,
        "campagnes/detail_liste.html",
        {
            "liste": liste,
            "candidature": liste,
        }
    )


@role_requis("directeur")
def espace_directeur(request):
    """Affiche les listes créées par le directeur connecté."""

    listes = ListeCandidate.objects.filter(
        directeur=request.user
    ).select_related(
        "election"
    ).prefetch_related(
        "membres"
    ).order_by("-cree_le")

    return render(
    request,
    "campagnes/espace_directeur.html",
    {
        "listes": listes,
        "listes_validees": listes.filter(
            statut=ListeCandidate.Statut.VALIDEE
        ).count(),
        "listes_en_attente": listes.filter(
            statut=ListeCandidate.Statut.SOUMISE
        ).count(),
    }
)


@role_requis("directeur")
def editer_liste(request, candidature_id):
    """Permet au directeur de modifier sa liste et ses membres."""

    liste = get_object_or_404(
        ListeCandidate,
        pk=candidature_id,
        directeur=request.user,
    )

    if not liste.peut_etre_modifiee:
        messages.error(request, "Cette liste ne peut plus être modifiée.")
        return redirect("campagnes:espace_directeur")

    if request.method == "POST":
        form = ListeCandidateForm(request.POST, instance=liste)
        formset = MembreListeFormSet(
            request.POST,
            instance=liste,
        )

        if form.is_valid() and formset.is_valid():
            form.save()
            formset.save()

            messages.success(request, "Votre liste a été mise à jour.")
            return redirect("campagnes:espace_directeur")

    else:
        form = ListeCandidateForm(instance=liste)
        formset = MembreListeFormSet(instance=liste)

    return render(
        request,
        "campagnes/editer_liste.html",
        {
            "form": form,
            "formset": formset,
            "liste": liste,
        }
    )


@role_requis("directeur")
@require_POST
def soumettre_liste(request, candidature_id):
    """Permet au directeur de soumettre sa liste."""

    liste = get_object_or_404(
        ListeCandidate,
        pk=candidature_id,
        directeur=request.user,
    )

    if liste.peut_etre_soumise:
        liste.statut = ListeCandidate.Statut.SOUMISE
        liste.save()

        messages.success(request, "Votre liste a été soumise.")

    else:
        messages.error(
            request,
            "Votre liste ne peut pas être soumise. "
            "Vérifiez les membres, le programme et les dates de campagne.",
        )

    return redirect("campagnes:espace_directeur")


@role_requis("directeur")
def editer_programme(request, candidature_id):
    """Permet au directeur de modifier le programme de sa liste."""

    liste = get_object_or_404(
        ListeCandidate,
        pk=candidature_id,
        directeur=request.user,
    )

    programme = Programme.objects.filter(liste=liste).first()

    if programme is None:
        if liste.election.statut not in (
            Election.Statut.BROUILLON,
            Election.Statut.CAMPAGNE,
        ):
            messages.error(
                request,
                "La création d'un programme n'est plus autorisée."
            )
            return redirect("campagnes:espace_directeur")

        programme = Programme.objects.create(liste=liste)

    if not programme.est_modifiable:
        messages.error(
            request,
            "Ce programme ne peut plus être modifié.",
        )
        return redirect("campagnes:espace_directeur")

    if request.method == "POST":
        form = ProgrammeForm(
            request.POST,
            request.FILES,
            instance=programme,
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Votre programme a été enregistré."
            )

            return redirect("campagnes:espace_directeur")

    else:
        form = ProgrammeForm(instance=programme)

    return render(
        request,
        "campagnes/editer_programme.html",
        {
            "form": form,
            "liste": liste,
            "programme": programme,
        }
    )


@role_requis("admin")
def validation_liste(request):
    """Affiche les listes candidates à examiner par l'administrateur."""

    listes = ListeCandidate.objects.select_related(
        "election",
        "directeur",
    ).prefetch_related(
        "membres",
    ).order_by("-cree_le")

    return render(
        request,
        "campagnes/validation_liste.html",
        {
            "listes": listes,
        }
    )


@role_requis("admin")
def creer_liste(request):
    """Permet à l'administrateur de créer une liste candidate."""

    if request.method == "POST":
        form = CreationListeForm(request.POST)

        if form.is_valid():
            liste = form.save()

            messages.success(
                request,
                "La liste a été créée avec succès."
            )

            return redirect(
                "campagnes:valider_candidature",
                candidature_id=liste.pk,
            )

    else:
        form = CreationListeForm()

    return render(
        request,
        "campagnes/creer_liste.html",
        {
            "form": form,
        }
    )


@role_requis("admin")
def valider_candidature(request, candidature_id):
    """Permet à l'administrateur de valider ou rejeter une liste."""

    liste = get_object_or_404(
        ListeCandidate.objects.select_related(
            "election",
            "directeur",
        ),
        pk=candidature_id,
    )

    if request.method == "POST":
        form = ValidationListeForm(
            request.POST,
            instance=liste
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "La décision concernant la liste a été enregistrée.",
            )

            return redirect("campagnes:validation_liste")

    else:
        form = ValidationListeForm(instance=liste)

    return render(
        request,
        "campagnes/valider_candidature.html",
        {
            "form": form,
            "liste": liste,
        }
    )


@role_requis("admin")
def valider_programme(request, programme_id):
    """Permet à l'administrateur d'examiner un programme."""

    programme = get_object_or_404(
        Programme.objects.select_related(
            "liste",
            "liste__directeur",
            "liste__election",
        ),
        pk=programme_id,
    )

    if request.method == "POST":
        form = ValidationProgrammeForm(
            request.POST,
            instance=programme,
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "La décision concernant le programme a été enregistrée.",
            )

            return redirect("campagnes:validation_liste")

    else:
        form = ValidationProgrammeForm(instance=programme)

    return render(
        request,
        "campagnes/valider_programme.html",
        {
            "form": form,
            "programme": programme,
            "liste": programme.liste,
        }
    )
