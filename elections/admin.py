from django.contrib import admin
from django.utils.html import format_html
from .models import Election, InscriptionElectorale


class InscriptionElectoraleInline(admin.TabularInline):
    """Affiche les inscrits directement dans la fiche de l'élection."""
    model = InscriptionElectorale
    extra = 0
    fields = ('etudiant', 'a_vote', 'inscrit_le')
    readonly_fields = ('inscrit_le',)
    autocomplete_fields = ('etudiant',)
    ordering = ('etudiant__username',)


@admin.register(Election)
class ElectionAdmin(admin.ModelAdmin):
    """Admin de gestion des élections."""

    list_display = (
        'titre',
        'annee_academique',
        'statut_badge',
        'date_debut_vote',
        'date_fin_vote',
        'nombre_electeurs_affiche',
        'cree_le',
    )

    list_filter = ('statut', 'annee_academique')

    search_fields = ('titre', 'annee_academique', 'description')

    ordering = ('-annee_academique', '-date_debut_vote')

    readonly_fields = ('cree_le', 'modifie_le')

    fieldsets = (
        ('Identification', {
            'fields': ('titre', 'description', 'annee_academique'),
        }),
        ('Campagne', {
            'fields': ('date_debut_campagne', 'date_fin_campagne'),
        }),
        ('Vote', {
            'fields': ('date_debut_vote', 'date_fin_vote'),
        }),
        ('Statut', {
            'fields': ('statut',),
        }),
        ('Métadonnées', {
            'fields': ('cree_le', 'modifie_le'),
            'classes': ('collapse',),
        }),
    )

    inlines = [InscriptionElectoraleInline]

    @admin.display(description="Statut", ordering='statut')
    def statut_badge(self, obj):
        """Affiche le statut sous forme de badge coloré."""
        couleurs = {
            'brouillon':   '#9e9e9e',
            'campagne':    '#2196f3',
            'vote_ouvert': '#4caf50',
            'vote_ferme':  '#ff9800',
            'publie':      '#9c27b0',
        }
        couleur = couleurs.get(obj.statut, '#000')
        return format_html(
            '<span style="background:{};color:white;padding:2px 8px;'
            'border-radius:10px;font-size:0.85em;">{}</span>',
            couleur,
            obj.get_statut_display(),
        )

    @admin.display(description="Électeurs")
    def nombre_electeurs_affiche(self, obj):
        return obj.nombre_electeurs


@admin.register(InscriptionElectorale)
class InscriptionElectoraleAdmin(admin.ModelAdmin):
    """Admin autonome pour gérer les inscriptions électorales."""

    list_display = ('etudiant', 'election', 'a_vote', 'inscrit_le')
    list_filter = ('a_vote', 'election')
    search_fields = (
        'etudiant__username',
        'etudiant__matricule',
        'etudiant__last_name',
        'election__titre',
    )
    autocomplete_fields = ('etudiant', 'election')
    readonly_fields = ('inscrit_le',)
    ordering = ('election', 'etudiant__username')