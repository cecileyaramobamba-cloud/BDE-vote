from django.contrib import admin

from .models import Candidature, MembreListe, Programme


class MembreListeInline(admin.TabularInline):
    model = MembreListe
    extra = 0


@admin.register(Candidature)
class CandidatureAdmin(admin.ModelAdmin):
    list_display = ("nom_liste", "election", "directeur", "statut")
    list_filter = ("statut", "election")
    search_fields = ("nom_liste",)
    inlines = [MembreListeInline]


@admin.register(Programme)
class ProgrammeAdmin(admin.ModelAdmin):
    list_display = ("candidature", "statut", "mis_a_jour_le")
    list_filter = ("statut",)
