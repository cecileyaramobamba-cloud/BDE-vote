from django.urls import path

from . import views

app_name = "campagnes"

urlpatterns = [
    # Public
    path("", views.liste_publiques, name="liste_publiques"),
    path("liste/<int:candidature_id>/", views.detail_liste, name="detail_liste"),
    # Directeur de campagne
    path("directeur/", views.espace_directeur, name="espace_directeur"),
    path(
        "directeur/candidature/<int:candidature_id>/fiche/",
        views.editer_liste,
        name="editer_liste",
    ),
    path(
        "directeur/candidature/<int:candidature_id>/soumettre/",
        views.soumettre_liste,
        name="soumettre_liste",
    ),
    path(
        "directeur/candidature/<int:candidature_id>/programme/",
        views.editer_programme,
        name="editer_programme",
    ),
    # Administrateur
    path("validation/", views.validation_liste, name="validation_liste"),
    path("validation/nouvelle-liste/", views.creer_liste, name="creer_liste"),
    path(
        "validation/candidature/<int:candidature_id>/",
        views.valider_candidature,
        name="valider_candidature",
    ),
    path(
        "validation/programme/<int:programme_id>/",
        views.valider_programme,
        name="valider_programme",
    ),
]
