"""
Import des étudiants depuis un fichier CSV ou Excel.

Deux étapes, volontairement séparées :
  1. lire_fichier()        : transforme le fichier en tableau pandas (DataFrame)
  2. importer_etudiants()  : crée les comptes et les inscriptions, et renvoie un rapport

Colonnes attendues (l'ordre n'a pas d'importance, les accents et majuscules non plus) :
  matricule (obligatoire), nom (obligatoire), prenom, email, filiere
"""
import io
import re
import unicodedata

import pandas as pd
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.utils.crypto import get_random_string

from elections.models import InscriptionElectorale
from .models import Utilisateur

# Caractères sans ambiguïté (pas de 0/O, 1/l/I) pour les mots de passe initiaux
ALPHABET_MDP = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"

# Noms de colonnes acceptés pour chaque information
SYNONYMES = {
    "matricule": {"matricule", "mat", "numero_etudiant", "n_etudiant"},
    "nom": {"nom", "last_name", "nom_de_famille"},
    "prenom": {"prenom", "prenoms", "first_name"},
    "email": {"email", "mail", "e_mail", "courriel"},
    "filiere": {"filiere", "classe", "promotion", "formation"},
}

REGEX_MATRICULE = re.compile(r"^[A-Z0-9]+$")  # même règle que le modèle Utilisateur


class FichierInvalide(Exception):
    """Le fichier ne peut pas être lu ou n'a pas les bonnes colonnes."""


class LigneInvalide(Exception):
    """Une ligne précise est refusée (le message explique pourquoi)."""


def _normaliser(nom_colonne):
    """' Prénom ' -> 'prenom' ; 'E-mail' -> 'e_mail'."""
    texte = unicodedata.normalize("NFKD", str(nom_colonne))
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "_", texte.lower()).strip("_")


def lire_fichier(fichier):
    """Lit un fichier .csv ou .xlsx et renvoie un DataFrame avec les colonnes renommées."""
    nom = fichier.name.lower()
    contenu = fichier.read()
    try:
        if nom.endswith(".csv"):
            try:
                texte = contenu.decode("utf-8-sig")
            except UnicodeDecodeError:
                texte = contenu.decode("latin-1")  # CSV enregistré par Excel
            # sep=None : pandas devine le séparateur (virgule ou point-virgule)
            df = pd.read_csv(
                io.StringIO(texte), sep=None, engine="python",
                dtype=str, keep_default_na=False,
            )
        else:
            df = pd.read_excel(io.BytesIO(contenu), dtype=str, keep_default_na=False)
    except Exception as erreur:
        raise FichierInvalide(f"Fichier illisible : {erreur}")

    df.columns = [_normaliser(c) for c in df.columns]

    # Renomme les colonnes reconnues vers leur nom officiel
    renommage = {}
    for officiel, variantes in SYNONYMES.items():
        for colonne in df.columns:
            if colonne in variantes and officiel not in renommage.values():
                renommage[colonne] = officiel
    df = df.rename(columns=renommage)

    manquantes = [c for c in ("matricule", "nom") if c not in df.columns]
    if manquantes:
        raise FichierInvalide(
            "Colonnes obligatoires manquantes : " + ", ".join(manquantes)
            + ". Colonnes trouvées : " + ", ".join(df.columns)
        )
    return df


def importer_etudiants(df, election=None):
    """
    Crée les comptes étudiants (rôle « étudiant ») et, si une élection est donnée,
    les inscrit sur sa liste électorale. Un étudiant déjà existant (même matricule)
    n'est jamais dupliqué : on l'inscrit seulement.

    Renvoie un rapport (dictionnaire) pour l'affichage.
    """
    rapport = {
        "lignes": len(df),
        "crees": 0,
        "existants": 0,
        "inscrits": 0,
        "deja_inscrits": 0,
        "erreurs": [],       # liste de (numéro de ligne, matricule, message)
        "identifiants": [],  # mots de passe initiaux, à remettre aux étudiants
    }
    vus = set()  # matricules déjà rencontrés dans CE fichier

    # start=2 : la ligne 1 du fichier est l'en-tête
    for numero, ligne in enumerate(df.to_dict("records"), start=2):
        matricule = (ligne.get("matricule") or "").strip().upper()
        matricule = re.sub(r"\.0$", "", matricule)  # Excel : 2024001.0 -> 2024001
        nom = (ligne.get("nom") or "").strip()
        prenom = (ligne.get("prenom") or "").strip()
        email = (ligne.get("email") or "").strip()
        filiere = (ligne.get("filiere") or "").strip()

        try:
            # ---- Vérifications de la ligne ----
            if not matricule:
                raise LigneInvalide("matricule vide")
            if len(matricule) > 20 or not REGEX_MATRICULE.match(matricule):
                raise LigneInvalide("matricule invalide (lettres majuscules et chiffres seulement, 20 max)")
            if matricule in vus:
                raise LigneInvalide("matricule en double dans le fichier")
            if not nom:
                raise LigneInvalide("nom vide")
            if email:
                try:
                    validate_email(email)
                except ValidationError:
                    raise LigneInvalide(f"e-mail invalide : {email}")
            vus.add(matricule)

            # ---- Écriture en base (une transaction par ligne) ----
            with transaction.atomic():
                utilisateur = Utilisateur.objects.filter(matricule=matricule).first()
                cree = utilisateur is None
                if cree:
                    mot_de_passe = get_random_string(10, ALPHABET_MDP)
                    utilisateur = Utilisateur(
                        username=matricule,
                        matricule=matricule,
                        first_name=prenom,
                        last_name=nom,
                        email=email,
                        filiere=filiere,
                        role=Utilisateur.Role.ETUDIANT,
                    )
                    utilisateur.set_password(mot_de_passe)
                    utilisateur.save()

                nouvelle_inscription = None
                if election is not None:
                    if utilisateur.role != Utilisateur.Role.ETUDIANT:
                        raise LigneInvalide(
                            f"{matricule} n'est pas un étudiant (rôle : {utilisateur.get_role_display()})"
                        )
                    _, nouvelle_inscription = InscriptionElectorale.objects.get_or_create(
                        election=election, etudiant=utilisateur
                    )

        except LigneInvalide as erreur:
            rapport["erreurs"].append((numero, matricule, str(erreur)))
            continue
        except IntegrityError:
            rapport["erreurs"].append((numero, matricule, "nom d'utilisateur déjà pris"))
            continue

        # Les compteurs ne changent qu'après la réussite de la ligne
        if cree:
            rapport["crees"] += 1
            rapport["identifiants"].append({
                "matricule": matricule,
                "nom": nom,
                "prenom": prenom,
                "identifiant": utilisateur.username,
                "mot_de_passe": mot_de_passe,
            })
        else:
            rapport["existants"] += 1
        if election is not None:
            if nouvelle_inscription:
                rapport["inscrits"] += 1
            else:
                rapport["deja_inscrits"] += 1

    return rapport
