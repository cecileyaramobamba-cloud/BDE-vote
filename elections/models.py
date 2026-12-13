from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.conf import settings


class Election(models.Model):
    """Représente une élection (ex: BDE 2025-2026)."""

    class Statut(models.TextChoices):
        BROUILLON    = 'brouillon',    'Brouillon'
        CAMPAGNE     = 'campagne',     'Campagne ouverte'
        VOTE_OUVERT  = 'vote_ouvert',  'Vote ouvert'
        VOTE_FERME   = 'vote_ferme',   'Vote fermé'
        PUBLIE       = 'publie',       'Résultats publiés'

    titre = models.CharField(
        max_length=200,
        verbose_name="Titre",
        help_text="Ex : Élection du Bureau du BDE",
    )

    description = models.TextField(
        blank=True,
        verbose_name="Description",
    )

    annee_academique = models.CharField(
        max_length=9,
        verbose_name="Année académique",
        help_text="Format attendu : 2025-2026",
    )

    date_debut_campagne = models.DateTimeField(
        verbose_name="Début de la campagne",
    )
    date_fin_campagne = models.DateTimeField(
        verbose_name="Fin de la campagne",
    )
    date_debut_vote = models.DateTimeField(
        verbose_name="Début du vote",
    )
    date_fin_vote = models.DateTimeField(
        verbose_name="Fin du vote",
    )

    statut = models.CharField(
        max_length=20,
        choices=Statut.choices,
        default=Statut.BROUILLON,
        verbose_name="Statut",
    )

    electeurs = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name='elections',
        verbose_name="Électeurs",
        help_text="Liste des utilisateurs autorisés à voter à cette élection.",
    )

    cree_le = models.DateTimeField(auto_now_add=True, verbose_name="Créée le")
    modifie_le = models.DateTimeField(auto_now=True, verbose_name="Modifiée le")

    class Meta:
        verbose_name = "Élection"
        verbose_name_plural = "Élections"
        ordering = ['-annee_academique', '-date_debut_vote']
        constraints = [
            models.UniqueConstraint(
                fields=['titre', 'annee_academique'],
                name='unique_titre_par_annee',
            ),
        ]

    def __str__(self):
        return f"{self.titre} ({self.annee_academique})"

    # ---------- Validation ----------

    def clean(self):
        """Valide la cohérence des dates."""
        if self.date_fin_campagne and self.date_debut_campagne:
            if self.date_fin_campagne <= self.date_debut_campagne:
                raise ValidationError({
                    'date_fin_campagne':
                    "La fin de la campagne doit être après le début."
                })

        if self.date_debut_vote and self.date_fin_campagne:
            if self.date_debut_vote < self.date_fin_campagne:
                raise ValidationError({
                    'date_debut_vote':
                    "Le vote ne peut pas commencer avant la fin de la campagne."
                })

        if self.date_fin_vote and self.date_debut_vote:
            if self.date_fin_vote <= self.date_debut_vote:
                raise ValidationError({
                    'date_fin_vote':
                    "La fin du vote doit être après le début."
                })

    # ---------- Méthodes utilitaires ----------

    @property
    def est_ouverte_aux_candidatures(self) -> bool:
        """Vrai si la campagne est ouverte et que l'élection est en statut campagne."""
        if self.statut != self.Statut.CAMPAGNE:
            return False
        maintenant = timezone.now()
        return self.date_debut_campagne <= maintenant <= self.date_fin_campagne

    @property
    def est_ouverte_au_vote(self) -> bool:
        """Vrai si le vote est ouvert (statut + dates)."""
        if self.statut != self.Statut.VOTE_OUVERT:
            return False
        maintenant = timezone.now()
        return self.date_debut_vote <= maintenant <= self.date_fin_vote

    @property
    def resultats_disponibles(self) -> bool:
        """Vrai si les résultats peuvent être consultés."""
        return self.statut in (self.Statut.VOTE_FERME, self.Statut.PUBLIE)

    def peut_voter(self, utilisateur) -> bool:
        """Vérifie qu'un utilisateur est autorisé à voter maintenant."""
        if not self.est_ouverte_au_vote:
            return False
        if not utilisateur.is_authenticated:
            return False
        return self.electeurs.filter(pk=utilisateur.pk).exists()

    def a_deja_vote(self, utilisateur) -> bool:
        """Vérifie via la Participation (si l'app vote est installée)."""
        try:
            from vote.models import Participation
        except ImportError:
            return False
        return Participation.objects.filter(
            election=self, utilisateur=utilisateur
        ).exists()

    @property
    def nombre_electeurs(self) -> int:
        return self.electeurs.count()

    @property
    def nombre_participants(self) -> int:
        try:
            from vote.models import Participation
        except ImportError:
            return 0
        return Participation.objects.filter(election=self).count()

    @property
    def taux_participation(self) -> float:
        total = self.nombre_electeurs
        if total == 0:
            return 0.0
        return round((self.nombre_participants / total) * 100, 2)
