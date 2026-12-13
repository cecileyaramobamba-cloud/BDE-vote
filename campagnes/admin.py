from django.contrib import admin
from django.utils.html import format_html
from .models import ListeCandidate, Programme, MembreListe


class MembreListeInline(admin.TabularInline):
    model = MembreListe
    extra = 1
    autocomplete_fields = ('utilisateur',)
    fields = ('utilisateur', 'poste', 'ordre')
    ordering = ('ordre',)


class ProgrammeInline(admin.StackedInline):
    model = Programme
    extra = 0
    max_num = 1
    fields = ('contenu',)


@admin.register(ListeCandidate)
class ListeCandidateAdmin(admin.ModelAdmin):
    list_display = (
        'nom',
        'election',
        'directeur',
        'statut_badge',
        'nombre_membres_affiche',
        'cree_le',
    )
    list_filter = ('statut', 'election')
    search_fields = ('nom', 'slogan', 'directeur__username', 'directeur__matricule')
    autocomplete_fields = ('election', 'directeur')
    readonly_fields = ('cree_le', 'modifie_le')

    fieldsets = (
        ('Identification', {
            'fields': ('election', 'nom', 'slogan'),
        }),
        ('Directeur de campagne', {
            'fields': ('directeur',),
        }),
        ('Validation', {
            'fields': ('statut', 'motif_rejet'),
        }),
        ('Métadonnées', {
            'fields': ('cree_le', 'modifie_le'),
            'classes': ('collapse',),
        }),
    )

    inlines = [ProgrammeInline, MembreListeInline]

    @admin.display(description="Statut", ordering='statut')
    def statut_badge(self, obj):
        couleurs = {
            'brouillon': '#9e9e9e',
            'soumise':   '#2196f3',
            'validee':   '#4caf50',
            'rejetee':   '#f44336',
        }
        couleur = couleurs.get(obj.statut, '#000')
        return format_html(
            '<span style="background:{};color:white;padding:2px 8px;'
            'border-radius:10px;font-size:0.85em;">{}</span>',
            couleur,
            obj.get_statut_display(),
        )

    @admin.display(description="Membres")
    def nombre_membres_affiche(self, obj):
        return obj.nombre_membres


@admin.register(Programme)
class ProgrammeAdmin(admin.ModelAdmin):
    list_display = ('liste', 'cree_le', 'modifie_le')
    search_fields = ('liste__nom', 'contenu')
    autocomplete_fields = ('liste',)
    readonly_fields = ('cree_le', 'modifie_le')


@admin.register(MembreListe)
class MembreListeAdmin(admin.ModelAdmin):
    list_display = ('utilisateur', 'poste', 'liste', 'ordre')
    list_filter = ('poste', 'liste__election')
    search_fields = ('utilisateur__username', 'utilisateur__matricule', 'liste__nom')
    autocomplete_fields = ('utilisateur', 'liste')
    ordering = ('liste', 'ordre')