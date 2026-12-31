from django import forms
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import UploadedFile
from django.forms import inlineformset_factory

from .models import Candidature, MembreListe, Programme

TAILLE_MAX_PDF = 5 * 1024 * 1024
TAILLE_MAX_IMAGE = 2 * 1024 * 1024
MESSAGE_VERROUILLE = "Le vote est ouvert : cette fiche n'est plus modifiable."


def _verifier_taille(fichier, maximum, libelle):
    if isinstance(fichier, UploadedFile) and fichier.size > maximum:
        raise forms.ValidationError(
            f"{libelle} trop volumineux : {maximum // (1024 * 1024)} Mo au maximum."
        )
    return fichier


class BootstrapMixin:
    """Ajoute les classes Bootstrap 5 à tous les champs."""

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
            widget.attrs["class"] = f"{widget.attrs.get('class', '')} {classe}".strip()


# --------------------------------------------------------------------------
# Directeur de campagne
# --------------------------------------------------------------------------
class CandidatureForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Candidature
        fields = ["nom_liste", "slogan", "logo"]

    def clean_logo(self):
        return _verifier_taille(self.cleaned_data.get("logo"), TAILLE_MAX_IMAGE, "Logo")

    def clean(self):
        cleaned = super().clean()
        if self.instance.pk and self.instance.est_verrouillee():
            raise forms.ValidationError(MESSAGE_VERROUILLE)
        return cleaned


class MembreListeForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = MembreListe
        fields = ["nom", "role_liste", "photo"]

    def clean_photo(self):
        return _verifier_taille(self.cleaned_data.get("photo"), TAILLE_MAX_IMAGE, "Photo")


MembreListeFormSet = inlineformset_factory(
    Candidature, MembreListe, form=MembreListeForm, extra=2, can_delete=True
)


class ProgrammeForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Programme
        fields = ["resume", "axes", "document_pdf"]
        widgets = {
            "resume": forms.Textarea(attrs={"rows": 4}),
            "axes": forms.Textarea(attrs={"rows": 8}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.candidature_id and self.instance.est_verrouille():
            for champ in self.fields.values():
                champ.disabled = True

    def clean_document_pdf(self):
        return _verifier_taille(
            self.cleaned_data.get("document_pdf"), TAILLE_MAX_PDF, "Document"
        )

    def clean(self):
        cleaned = super().clean()
        # Contrôle de verrouillage dans le formulaire, en plus de celui de la vue.
        if self.instance.candidature_id and self.instance.est_verrouille():
            raise forms.ValidationError(
                "Le vote est ouvert : le programme est verrouillé et ne peut plus être modifié."
            )
        return cleaned


# --------------------------------------------------------------------------
# Administrateur
# --------------------------------------------------------------------------
class CreationListeForm(BootstrapMixin, forms.ModelForm):
    """Crée une liste pour un directeur de campagne qui a déjà un compte."""

    class Meta:
        model = Candidature
        fields = ["election", "directeur", "nom_liste"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["directeur"].queryset = get_user_model().objects.filter(
            role="directeur"
        )
        self.fields["directeur"].label_from_instance = (
            lambda u: u.get_full_name() or u.get_username()
        )


class ValidationCandidatureForm(BootstrapMixin, forms.ModelForm):
    statut = forms.ChoiceField(
        label="Décision",
        choices=[
            ("", "— Choisir —"),
            (Candidature.Statut.VALIDEE, "Valider la liste"),
            (Candidature.Statut.REFUSEE, "Refuser la liste"),
        ],
    )

    class Meta:
        model = Candidature
        fields = ["statut", "commentaire_admin"]
        widgets = {"commentaire_admin": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        autorises = (Candidature.Statut.VALIDEE, Candidature.Statut.REFUSEE)
        self.initial["statut"] = (
            self.instance.statut if self.instance.statut in autorises else ""
        )

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("statut") == Candidature.Statut.REFUSEE and not cleaned.get(
            "commentaire_admin", ""
        ).strip():
            self.add_error("commentaire_admin", "Expliquez le refus au directeur de campagne.")
        if cleaned.get("statut") == Candidature.Statut.VALIDEE:
            cleaned["commentaire_admin"] = ""
        return cleaned


class ValidationProgrammeForm(BootstrapMixin, forms.ModelForm):
    statut = forms.ChoiceField(
        label="Décision",
        choices=[
            ("", "— Choisir —"),
            (Programme.StatutValidation.VALIDE, "Valider le programme"),
            (Programme.StatutValidation.A_CORRIGER, "Demander une correction"),
        ],
    )

    class Meta:
        model = Programme
        fields = ["statut", "commentaire_admin"]
        widgets = {"commentaire_admin": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        autorises = (
            Programme.StatutValidation.VALIDE,
            Programme.StatutValidation.A_CORRIGER,
        )
        self.initial["statut"] = (
            self.instance.statut if self.instance.statut in autorises else ""
        )

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("statut") == Programme.StatutValidation.A_CORRIGER and not cleaned.get(
            "commentaire_admin", ""
        ).strip():
            self.add_error(
                "commentaire_admin", "Écrivez ce que le directeur doit corriger."
            )
        if cleaned.get("statut") == Programme.StatutValidation.VALIDE:
            cleaned["commentaire_admin"] = ""
        return cleaned
