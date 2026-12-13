from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator


class Utilisateur(AbstractUser):
    """Modèle utilisateur personnalisé avec rôles et informations académiques."""

    class Role(models.TextChoices):
        ADMIN = 'admin', 'Administrateur'
        DIRECTEUR = 'directeur', 'Directeur de campagne'
        ETUDIANT = 'etudiant', 'Étudiant'

    matricule = models.CharField(
        max_length=20,
        unique=True,
        null=True,
        blank=True,
        verbose_name="Matricule",
        help_text="Matricule unique de l'étudiant (ex: ETU2024001)",
        validators=[
            RegexValidator(
                regex=r'^[A-Z0-9]+$',
                message="Le matricule doit contenir uniquement des lettres majuscules et des chiffres."
            )
        ],
    )

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.ETUDIANT,
        verbose_name="Rôle",
    )

    filiere = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Filière",
        help_text="Filière de l'étudiant (uniquement pour les étudiants)",
    )

    class Meta:
        verbose_name = "Utilisateur"
        verbose_name_plural = "Utilisateurs"
        ordering = ['username']
        indexes = [
            models.Index(fields=['role']),
        ]

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"

    def save(self, *args, **kwargs):
        """Nettoie et valide les données avant sauvegarde."""
        # Normalise le matricule en majuscules
        if self.matricule:
            self.matricule = self.matricule.upper().strip()
        # Nettoie la filière
        if self.filiere:
            self.filiere = self.filiere.strip()
        super().save(*args, **kwargs)

    @property
    def is_admin(self):
        return self.role == self.Role.ADMIN or self.is_superuser

    @property
    def is_directeur(self):
        return self.role == self.Role.DIRECTEUR

    @property
    def is_etudiant(self):
        return self.role == self.Role.ETUDIANT