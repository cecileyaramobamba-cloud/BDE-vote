from django import forms
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import UploadedFile
from django.forms import inlineformset_factory

from .models import ListeCandidate, MembreListe, Programme

Utilisateur = get_user_model()

TAILLE_MAX_PDF = 5 * 1024 * 1024
TAILLE_MAX_IMAGE = 2 * 1024 * 1024


def verifier_taille(fichier, maximum, libelle):
    if isinstance(fichier, UploadedFile) and fichier.size > maximum:
        raise forms.ValidationError(
            f"{libelle} trop volumineux : {maximum // (1024 * 1024)} Mo maximum."
        )
    return fichier


class BootstrapMixin:
    """Ajoute les classes Bootstrap 5 aux champs."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for champ in self.fields.values():
            widget = champ.widget

            if isinstance(widget, forms.CheckboxInput):
                classe = "form-check-input"
            elif isinstance(widget, forms.Select):
                classe = "form-select"
            else:
                classe = "form-control"

            widget.attrs["class"] = (
                f"{widget.attrs.get('class', '')} {classe}".strip()
            )


class ListeCandidateForm(BootstrapMixin, forms.ModelForm):

    class Meta:
        model = ListeCandidate
        fields = ["nom", "slogan"]

    def clean(self):
        cleaned = super().clean()

        if self.instance.pk and not self.instance.peut_etre_modifiee:
            raise forms.ValidationError(
                "Cette liste ne peut plus être modifiée."
            )

        return cleaned


class MembreListeForm(BootstrapMixin, forms.ModelForm):

    class Meta:
        model = MembreListe
        fields = ["utilisateur", "poste", "ordre"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["utilisateur"].queryset = (
            Utilisateur.objects.filter(role="etudiant", is_active=True)
        )


MembreListeFormSet = inlineformset_factory(
    ListeCandidate,
    MembreListe,
    form=MembreListeForm,
    extra=2,
    can_delete=True,
)


class ProgrammeForm(BootstrapMixin, forms.ModelForm):

    class Meta:
        model = Programme
        fields = ["resume", "axes", "document_pdf"]

        widgets = {
            "resume": forms.Textarea(attrs={"rows": 4}),
            "axes": forms.Textarea(attrs={"rows": 8}),
        }

    def clean_document_pdf(self):
        fichier = self.cleaned_data.get("document_pdf")

        fichier = verifier_taille(
            fichier,
            TAILLE_MAX_PDF,
            "Document PDF",
        )

        if fichier and not fichier.name.lower().endswith(".pdf"):
            raise forms.ValidationError(
                "Le document doit être au format PDF."
            )

        return fichier

    def clean(self):
        cleaned = super().clean()

        if self.instance.pk and not self.instance.est_modifiable:
            raise forms.ValidationError(
                "Le vote est ouvert : ce programme ne peut plus être modifié."
            )

        return cleaned


class CreationListeForm(BootstrapMixin, forms.ModelForm):

    class Meta:
        model = ListeCandidate
        fields = ["election", "directeur", "nom", "slogan"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["directeur"].queryset = Utilisateur.objects.filter(
            role="directeur",
            is_active=True,
        )


class ValidationListeForm(BootstrapMixin, forms.ModelForm):

    class Meta:
        model = ListeCandidate
        fields = ["statut", "motif_rejet"]

        widgets = {
            "motif_rejet": forms.Textarea(attrs={"rows": 3}),
        }

    def clean(self):
        cleaned = super().clean()

        if (
            cleaned.get("statut") == ListeCandidate.Statut.REJETEE
            and not cleaned.get("motif_rejet", "").strip()
        ):
            self.add_error(
                "motif_rejet",
                "Un motif est obligatoire pour rejeter une liste.",
            )

        if cleaned.get("statut") == ListeCandidate.Statut.VALIDEE:
            cleaned["motif_rejet"] = ""

        return cleaned


class ValidationProgrammeForm(BootstrapMixin, forms.ModelForm):

    class Meta:
        model = Programme
        fields = ["statut", "commentaire_admin"]

        widgets = {
            "commentaire_admin": forms.Textarea(attrs={"rows": 3}),
        }

    def clean(self):
        cleaned = super().clean()

        if (
            cleaned.get("statut") == Programme.Statut.A_CORRIGER
            and not cleaned.get("commentaire_admin", "").strip()
        ):
            self.add_error(
                "commentaire_admin",
                "Précisez les corrections demandées au directeur.",
            )

        if cleaned.get("statut") == Programme.Statut.VALIDE:
            cleaned["commentaire_admin"] = ""

        return cleaned