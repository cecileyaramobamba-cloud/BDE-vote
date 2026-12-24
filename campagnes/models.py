from django.db import models
from django.core.exceptions import ValidationError
from django.conf import settings
from elections.models import Election


class ListeCandidate(models.Model):
    """Une liste candidate à une élection."""

    class Statut(models.TextChoices):
        BROUILLON = 'brouillon', 'Brouillon'
        SOUMISE = 'soumise', 'Soumise'
        VALIDEE = 'validee', 'Validée'
        REJETEE = 'rejetee', 'Rejetée'

    election = models.ForeignKey(
        Election,
        on_delete=models.CASCADE,
        related_name='listes',
        verbose_name="Élection",
    )

    directeur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='listes_dirigees',
        verbose_name="Directeur de campagne",
        limit_choices_to={'role': 'directeur'},
        help_text="Utilisateur ayant le rôle « Directeur de campagne ».",
    )

    nom = models.CharField(
        max_length=100,
        verbose_name="Nom de la liste",
    )

    slogan = models.CharField(
        max_length=200,
        blank=True,
        verbose_name="Slogan",
    )

    statut = models.CharField(
        max_length=20,
        choices=Statut.choices,
        default=Statut.BROUILLON,
        verbose_name="Statut",
    )

    motif_rejet = models.TextField(
        blank=True,
        verbose_name="Motif de rejet",
        help_text="À remplir uniquement si le statut est « Rejetée ».",
    )

    cree_le = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Créée le"
    )

    modifie_le = models.DateTimeField(
        auto_now=True,
        verbose_name="Modifiée le"
    )

    class Meta:
        verbose_name = "Liste candidate"
        verbose_name_plural = "Listes candidates"
        ordering = ['election', 'nom']
        constraints = [
            models.UniqueConstraint(
                fields=['election', 'nom'],
                name='unique_nom_liste_par_election',
            ),
            models.UniqueConstraint(
                fields=['election', 'directeur'],
                name='unique_directeur_par_election',
            ),
        ]

    def __str__(self):
        return f"{self.nom} — {self.election.titre}"

    def clean(self):
        """Validation métier."""

        if self.statut == self.Statut.REJETEE and not self.motif_rejet.strip():
            raise ValidationError({
                'motif_rejet':
                "Un motif est obligatoire lorsqu'une liste est rejetée."
            })

        # Un directeur ne peut pas être membre d'une autre liste
        # de la même élection.
        if self.pk and self.directeur_id:
            autres = MembreListe.objects.filter(
                liste__election=self.election,
                utilisateur=self.directeur,
            ).exclude(liste=self)

            if autres.exists():
                raise ValidationError({
                    'directeur':
                    "Ce directeur est déjà membre d'une autre liste pour cette élection."
                })

    @property
    def est_validee(self) -> bool:
        return self.statut == self.Statut.VALIDEE

    @property
    def peut_etre_modifiee(self) -> bool:
        """Modifiable uniquement en brouillon ou si rejetée."""

        return self.statut in (
            self.Statut.BROUILLON,
            self.Statut.REJETEE
        )

    @property
    def peut_etre_soumise(self) -> bool:
        """Soumissible si brouillon, complète et campagne ouverte."""

        if self.statut != self.Statut.BROUILLON:
            return False

        if not self.election.est_ouverte_aux_candidatures:
            return False

        return self.membres.exists() and hasattr(self, 'programme')

    @property
    def nombre_membres(self) -> int:
        return self.membres.count()


class Programme(models.Model):
    """Programme électoral d'une liste candidate."""

    class Statut(models.TextChoices):
        BROUILLON = 'brouillon', 'Brouillon'
        SOUMIS = 'soumis', 'Soumis à validation'
        VALIDE = 'valide', 'Validé'
        A_CORRIGER = 'a_corriger', 'À corriger'

    liste = models.OneToOneField(
        ListeCandidate,
        on_delete=models.CASCADE,
        related_name='programme'
    )

    resume = models.TextField(
        verbose_name="Résumé",
        blank=True
    )

    axes = models.TextField(
        verbose_name="Axes principaux",
        blank=True
    )

    document_pdf = models.FileField(
        upload_to='programmes/',
        blank=True,
        null=True,
        verbose_name="Document PDF"
    )

    statut = models.CharField(
        max_length=20,
        choices=Statut.choices,
        default=Statut.BROUILLON
    )

    commentaire_admin = models.TextField(
        blank=True
    )

    cree_le = models.DateTimeField(
        auto_now_add=True
    )

    modifie_le = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        verbose_name = "Programme"
        verbose_name_plural = "Programmes"

    def __str__(self):
        return f"Programme — {self.liste.nom}"

    @property
    def est_modifiable(self) -> bool:
        """Modifiable tant que le vote n'a pas commencé."""

        return self.liste.election.statut in (
            Election.Statut.BROUILLON,
            Election.Statut.CAMPAGNE,
        )


class MembreListe(models.Model):
    """Un membre d'une liste candidate."""

    class Poste(models.TextChoices):
        PRESIDENT = 'president', 'Président'
        VICE_PRESIDENT = 'vice_president', 'Vice-président'
        TRESORIER = 'tresorier', 'Trésorier'
        SECRETAIRE = 'secretaire', 'Secrétaire'
        MEMBRE = 'membre', 'Membre'

    liste = models.ForeignKey(
        ListeCandidate,
        on_delete=models.CASCADE,
        related_name='membres',
        verbose_name="Liste",
    )

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='appartenances_listes',
        verbose_name="Utilisateur",
    )

    poste = models.CharField(
        max_length=20,
        choices=Poste.choices,
        default=Poste.MEMBRE,
        verbose_name="Poste",
    )

    ordre = models.PositiveIntegerField(
        default=0,
        verbose_name="Ordre d'affichage",
    )

    class Meta:
        verbose_name = "Membre de liste"
        verbose_name_plural = "Membres de liste"
        ordering = ['liste', 'ordre', 'utilisateur__username']
        constraints = [
            models.UniqueConstraint(
                fields=['liste', 'utilisateur'],
                name='unique_membre_par_liste',
            ),
            models.UniqueConstraint(
                fields=['liste', 'poste'],
                condition=~models.Q(poste='membre'),
                name='unique_poste_specifique_par_liste',
            ),
        ]

    def __str__(self):
        return (
            f"{self.utilisateur.username} "
            f"({self.get_poste_display()}) — {self.liste.nom}"
        )

    def clean(self):
        """Un utilisateur ne peut être dans qu'une seule liste par élection."""

        if not self.utilisateur_id or not self.liste_id:
            return

        autres = MembreListe.objects.filter(
            liste__election=self.liste.election,
            utilisateur=self.utilisateur,
        ).exclude(pk=self.pk)

        if autres.exists():
            raise ValidationError({
                'utilisateur':
                "Cet utilisateur est déjà membre d'une autre liste pour cette élection."
            })