from django import forms
from django.core.exceptions import ValidationError

from elections.models import Election


class ImportEtudiantsForm(forms.Form):
    """Formulaire d'import : un fichier + (facultatif) l'élection où inscrire les étudiants."""

    fichier = forms.FileField(
        label="Fichier des étudiants (.csv ou .xlsx)",
    )

    # On ne propose que les élections où l'on peut encore modifier la liste électorale
    election = forms.ModelChoiceField(
        queryset=Election.objects.filter(
            statut__in=[Election.Statut.BROUILLON, Election.Statut.CAMPAGNE]
        ),
        required=False,
        empty_label="- Ne pas inscrire (créer seulement les comptes) -",
        label="Inscrire sur la liste électorale de",
    )

    def clean_fichier(self):
        fichier = self.cleaned_data["fichier"]
        if not fichier.name.lower().endswith((".csv", ".xlsx")):
            raise ValidationError("Format non accepté : envoyez un fichier .csv ou .xlsx.")
        if fichier.size > 5 * 1024 * 1024:
            raise ValidationError("Fichier trop volumineux (5 Mo maximum).")
        return fichier
