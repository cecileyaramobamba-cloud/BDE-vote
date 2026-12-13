from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import Utilisateur


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    """Admin personnalisé pour le modèle Utilisateur."""

    list_display = (
        'username',
        'email',
        'matricule',
        'role',
        'filiere',
        'is_staff',
        'is_active',
    )

    list_filter = ('role', 'is_staff', 'is_active')

    search_fields = (
        'username',
        'first_name',
        'last_name',
        'email',
        'matricule',
    )

    ordering = ('username',)

    fieldsets = UserAdmin.fieldsets + (
        ('Informations BDE', {
            'fields': ('matricule', 'role', 'filiere'),
        }),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Informations BDE', {
            'fields': ('matricule', 'role', 'filiere'),
        }),
    )
