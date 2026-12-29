import csv

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .decorators import role_requis
from .forms import ImportEtudiantsForm
from .importation import FichierInvalide, importer_etudiants, lire_fichier

CLE_SESSION = "identifiants_import"


@role_requis("admin")
def importer_etudiants_view(request):
    """Page d'import : formulaire, puis rapport sur la même page."""
    rapport = None

    if request.method == "POST":
        form = ImportEtudiantsForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                df = lire_fichier(form.cleaned_data["fichier"])
                rapport = importer_etudiants(df, form.cleaned_data["election"])
            except FichierInvalide as erreur:
                form.add_error("fichier", str(erreur))
            else:
                # Les mots de passe initiaux ne sont affichés nulle part : ils sont gardés
                # en session pour un seul téléchargement (voir telecharger_identifiants).
                nouveaux = rapport.pop("identifiants")
                if nouveaux:
                    request.session[CLE_SESSION] = request.session.get(CLE_SESSION, []) + nouveaux
    else:
        form = ImportEtudiantsForm()

    return render(request, "comptes/import.html", {
        "form": form,
        "rapport": rapport,
        "identifiants_en_attente": len(request.session.get(CLE_SESSION, [])),
    })


@require_POST
@role_requis("admin")
def telecharger_identifiants(request):
    """Télécharge (une seule fois) le CSV des identifiants créés lors des imports."""
    identifiants = request.session.pop(CLE_SESSION, [])
    if not identifiants:
        messages.info(request, "Aucun identifiant en attente de téléchargement.")
        return redirect("importer_etudiants")

    reponse = HttpResponse(content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = 'attachment; filename="identifiants_etudiants.csv"'
    reponse.write("\ufeff")  # BOM : Excel ouvre correctement les accents
    ecrivain = csv.writer(reponse, delimiter=";")
    ecrivain.writerow(["matricule", "nom", "prenom", "identifiant", "mot_de_passe"])
    for i in identifiants:
        ecrivain.writerow([i["matricule"], i["nom"], i["prenom"], i["identifiant"], i["mot_de_passe"]])
    return reponse
