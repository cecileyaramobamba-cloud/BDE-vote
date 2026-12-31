from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import (
    CandidatureForm,
    CreationListeForm,
    MembreListeFormSet,
    ProgrammeForm,
    ValidationCandidatureForm,
    ValidationProgrammeForm,
)
from .models import Candidature, Programme
from .permissions import role_requis  # à remplacer par le décorateur de B (comptes)

MESSAGE_VERROUILLE = "Le vote est ouvert : modification impossible."


def election_courante():
    """Dernière élection qui n'est plus un brouillon (None s'il n'y en a pas)."""
    from elections.models import Election

    return Election.objects.exclude(statut="brouillon").order_by("-id").first()


# --------------------------------------------------------------------------
# Pages communes et publiques
# --------------------------------------------------------------------------
def accueil(request):
    return render(request, "accueil.html", {"election": election_courante()})


def liste_publiques(request):
    """Listes validées de l'élection en cours ; programme visible seulement s'il est validé."""
    election = election_courante()
    candidatures = Candidature.objects.none()
    if election:
        candidatures = (
            Candidature.objects.filter(
                election=election, statut=Candidature.Statut.VALIDEE
            )
            .select_related("election")
            .prefetch_related("membres")
        )
    programmes_valides = {
        p.candidature_id: p
        for p in Programme.objects.filter(
            candidature__in=candidatures, statut=Programme.StatutValidation.VALIDE
        )
    }
    for c in candidatures:
        c.programme_visible = programmes_valides.get(c.pk)
    return render(
        request,
        "campagnes/liste_publiques.html",
        {"election": election, "candidatures": candidatures},
    )


def detail_liste(request, candidature_id):
    candidature = get_object_or_404(
        Candidature, pk=candidature_id, statut=Candidature.Statut.VALIDEE
    )
    programme = Programme.objects.filter(
        candidature=candidature, statut=Programme.StatutValidation.VALIDE
    ).first()
    return render(
        request,
        "campagnes/detail_liste.html",
        {
            "candidature": candidature,
            "membres": candidature.membres.all(),
            "programme": programme,
        },
    )


# --------------------------------------------------------------------------
# Directeur de campagne
# --------------------------------------------------------------------------
@role_requis("directeur")
def espace_directeur(request):
    candidatures = (
        Candidature.objects.filter(directeur=request.user)
        .select_related("election", "programme")
        .order_by("-cree_le")
    )
    return render(request, "campagnes/espace_directeur.html", {"candidatures": candidatures})


@role_requis("directeur")
def editer_liste(request, candidature_id):
    """Fiche de la liste : nom, slogan, logo et membres."""
    candidature = get_object_or_404(Candidature, pk=candidature_id, directeur=request.user)
    verrouillee = candidature.est_verrouillee()

    if request.method == "POST":
        if verrouillee:
            messages.error(request, MESSAGE_VERROUILLE)
            return redirect("campagnes:editer_liste", candidature_id=candidature.pk)
        form = CandidatureForm(request.POST, request.FILES, instance=candidature)
        formset = MembreListeFormSet(request.POST, request.FILES, instance=candidature)
        if form.is_valid() and formset.is_valid():
            etait_validee = candidature.statut == Candidature.Statut.VALIDEE
            fiche = form.save(commit=False)
            if etait_validee:
                # Une fiche validée qu'on modifie doit être validée à nouveau.
                fiche.statut = Candidature.Statut.BROUILLON
            fiche.save()
            formset.save()
            if etait_validee:
                messages.warning(
                    request,
                    "Fiche enregistrée. Comme elle avait été validée, elle doit être "
                    "soumise et validée à nouveau.",
                )
            else:
                messages.success(request, "La fiche de la liste est enregistrée.")
            return redirect("campagnes:editer_liste", candidature_id=candidature.pk)
    else:
        form = CandidatureForm(instance=candidature)
        formset = MembreListeFormSet(instance=candidature)

    return render(
        request,
        "campagnes/editer_liste.html",
        {
            "candidature": candidature,
            "form": form,
            "formset": formset,
            "verrouillee": verrouillee,
        },
    )


@role_requis("directeur")
@require_POST
def soumettre_liste(request, candidature_id):
    candidature = get_object_or_404(Candidature, pk=candidature_id, directeur=request.user)
    if candidature.est_verrouillee():
        messages.error(request, MESSAGE_VERROUILLE)
    elif candidature.statut in (Candidature.Statut.BROUILLON, Candidature.Statut.REFUSEE):
        candidature.statut = Candidature.Statut.SOUMISE
        candidature.save(update_fields=["statut"])
        messages.success(request, "La liste est soumise à validation.")
    else:
        messages.info(request, "Cette liste est déjà soumise ou validée.")
    return redirect("campagnes:espace_directeur")


@role_requis("directeur")
def editer_programme(request, candidature_id):
    candidature = get_object_or_404(Candidature, pk=candidature_id, directeur=request.user)
    programme = getattr(candidature, "programme", None) or Programme(candidature=candidature)
    verrouille = programme.est_verrouille()

    if request.method == "POST":
        if verrouille:
            messages.error(request, MESSAGE_VERROUILLE)
            return redirect("campagnes:editer_programme", candidature_id=candidature.pk)
        action = request.POST.get("action", "save")
        form = ProgrammeForm(request.POST, request.FILES, instance=programme)
        if form.is_valid():
            obj = form.save(commit=False)
            if action == "submit":
                obj.statut = Programme.StatutValidation.SOUMIS
            elif programme.statut == Programme.StatutValidation.A_CORRIGER:
                obj.statut = Programme.StatutValidation.A_CORRIGER
            else:
                # Brouillon, ou programme validé qu'on modifie : à valider à nouveau.
                obj.statut = Programme.StatutValidation.BROUILLON
            obj.save()
            messages.success(
                request,
                "Programme soumis à validation."
                if action == "submit"
                else "Brouillon enregistré.",
            )
            return redirect("campagnes:espace_directeur")
    else:
        form = ProgrammeForm(instance=programme)

    return render(
        request,
        "campagnes/editer_programme.html",
        {
            "form": form,
            "candidature": candidature,
            "programme": programme if programme.pk else None,
            "verrouille": verrouille,
        },
    )


# --------------------------------------------------------------------------
# Administrateur
# --------------------------------------------------------------------------
@role_requis("admin")
def validation_liste(request):
    candidatures = list(
        Candidature.objects.select_related("election", "directeur", "programme")
    )
    # Les listes à traiter d'abord.
    candidatures.sort(key=lambda c: (not c.a_traiter(), c.election_id, c.nom_liste))
    return render(request, "campagnes/validation_liste.html", {"candidatures": candidatures})


@role_requis("admin")
def creer_liste(request):
    form = CreationListeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        candidature = form.save()
        messages.success(request, f"La liste « {candidature.nom_liste} » est créée.")
        return redirect("campagnes:validation_liste")
    return render(request, "campagnes/creer_liste.html", {"form": form})


@role_requis("admin")
def valider_candidature(request, candidature_id):
    candidature = get_object_or_404(
        Candidature.objects.select_related("election", "directeur"), pk=candidature_id
    )
    if candidature.statut == Candidature.Statut.BROUILLON:
        messages.info(request, "Cette liste n'a pas encore été soumise par son directeur.")
        return redirect("campagnes:validation_liste")

    form = ValidationCandidatureForm(request.POST or None, instance=candidature)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Décision enregistrée sur la liste.")
        return redirect("campagnes:validation_liste")
    return render(
        request,
        "campagnes/valider_candidature.html",
        {"form": form, "candidature": candidature, "membres": candidature.membres.all()},
    )


@role_requis("admin")
def valider_programme(request, programme_id):
    programme = get_object_or_404(
        Programme.objects.select_related("candidature__election"), pk=programme_id
    )
    if programme.statut == Programme.StatutValidation.BROUILLON:
        messages.info(request, "Ce programme n'a pas encore été soumis par son directeur.")
        return redirect("campagnes:validation_liste")

    form = ValidationProgrammeForm(request.POST or None, instance=programme)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Décision enregistrée sur le programme.")
        return redirect("campagnes:validation_liste")
    return render(
        request,
        "campagnes/valider_programme.html",
        {"form": form, "programme": programme},
    )
