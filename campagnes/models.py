from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models

# Statuts d'élection à partir desquels listes et programmes ne sont plus modifiables.
# À aligner avec les valeurs de Election.statut choisies par le groupe.
STATUTS_ELECTION_VERROUILLES = ("vote_ouvert", "clos", "publie")


class Candidature(models.Model):
    """Une liste candidate à une élection, rattachée au compte de son directeur."""

    class Statut(models.TextChoices):
        BROUILLON = "brouillon", "Brouillon"
        SOUMISE = "soumise", "Soumise"
        VALIDEE = "validee", "Validée"
        REFUSEE = "refusee", "Refusée"

    election = models.ForeignKey(
        "elections.Election",
        on_delete=models.CASCADE,
        related_name="candidatures",
    )
    directeur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="candidatures_dirigees",
    )
    nom_liste = models.CharField("nom de la liste", max_length=150)
    slogan = models.CharField(max_length=255, blank=True)
    logo = models.ImageField(upload_to="campagnes/logos/", blank=True, null=True)
    statut = models.CharField(
        max_length=20, choices=Statut.choices, default=Statut.BROUILLON
    )
    commentaire_admin = models.TextField("commentaire de l'administrateur", blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("election", "nom_liste")
        ordering = ["nom_liste"]

    def __str__(self):
        return self.nom_liste

    def est_verrouillee(self):
        """Vrai dès que le vote est ouvert (ou terminé) : plus de modification."""
        return self.election.statut in STATUTS_ELECTION_VERROUILLES

    def a_traiter(self):
        """Vrai si l'administrateur a quelque chose à valider sur cette liste."""
        programme = getattr(self, "programme", None)
        return self.statut == self.Statut.SOUMISE or (
            programme is not None and programme.statut == Programme.StatutValidation.SOUMIS
        )


class MembreListe(models.Model):
    candidature = models.ForeignKey(
        Candidature, on_delete=models.CASCADE, related_name="membres"
    )
    nom = models.CharField(max_length=150)
    role_liste = models.CharField("poste dans la liste", max_length=100, blank=True)
    photo = models.ImageField(upload_to="campagnes/membres/", blank=True, null=True)

    def __str__(self):
        return f"{self.nom} ({self.candidature.nom_liste})"


class Programme(models.Model):
    class StatutValidation(models.TextChoices):
        BROUILLON = "brouillon", "Brouillon"
        SOUMIS = "soumis", "Soumis"
        VALIDE = "valide", "Validé"
        A_CORRIGER = "a_corriger", "À corriger"

    candidature = models.OneToOneField(
        Candidature, on_delete=models.CASCADE, related_name="programme"
    )
    resume = models.TextField("résumé")
    axes = models.TextField("axes du programme", help_text="Un axe par ligne.")
    document_pdf = models.FileField(
        "document PDF",
        upload_to="campagnes/programmes/",
        blank=True,
        null=True,
        validators=[FileExtensionValidator(["pdf"])],
    )
    statut = models.CharField(
        max_length=20,
        choices=StatutValidation.choices,
        default=StatutValidation.BROUILLON,
    )
    commentaire_admin = models.TextField("commentaire de l'administrateur", blank=True)
    mis_a_jour_le = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Programme de {self.candidature.nom_liste}"

    def est_verrouille(self):
        return self.candidature.est_verrouillee()
