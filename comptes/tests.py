import io

import openpyxl
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta

from elections.models import Election, InscriptionElectorale
from .models import Utilisateur

CSV_OK = (
    "matricule;nom;prenom;email;filiere\n"
    "ETU001;Diallo;Awa;awa@exemple.sn;Big Data\n"
    "ETU002;Ndiaye;Moussa;moussa@exemple.sn;Big Data\n"
    "ETU003;Sow;Fatou;;Genie Logiciel\n"
)


def creer_election(statut=Election.Statut.BROUILLON):
    maintenant = timezone.now()
    return Election.objects.create(
        titre=f"BDE {Election.objects.count() + 1}", annee_academique="2026-2027",
        date_debut_campagne=maintenant - timedelta(days=10),
        date_fin_campagne=maintenant - timedelta(days=5),
        date_debut_vote=maintenant - timedelta(hours=1),
        date_fin_vote=maintenant + timedelta(hours=5),
        statut=statut,
    )


def fichier_csv(texte, nom="etudiants.csv"):
    return SimpleUploadedFile(nom, texte.encode("utf-8"), content_type="text/csv")


class ImportEtudiantsTests(TestCase):
    def setUp(self):
        self.admin = Utilisateur.objects.create_user("admin1", password="x", role="admin")
        self.client.force_login(self.admin)
        self.url = reverse("importer_etudiants")
        self.election = creer_election(Election.Statut.CAMPAGNE)

    def importer(self, fichier, election=None):
        donnees = {"fichier": fichier}
        if election:
            donnees["election"] = election.pk
        return self.client.post(self.url, donnees)

    def test_import_csv_cree_comptes_et_inscriptions(self):
        r = self.importer(fichier_csv(CSV_OK), self.election)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["rapport"]["crees"], 3)
        self.assertEqual(r.context["rapport"]["inscrits"], 3)
        self.assertEqual(Utilisateur.objects.filter(role="etudiant").count(), 3)
        self.assertEqual(InscriptionElectorale.objects.filter(election=self.election).count(), 3)
        awa = Utilisateur.objects.get(matricule="ETU001")
        self.assertEqual((awa.username, awa.last_name, awa.first_name, awa.filiere), ("ETU001", "Diallo", "Awa", "Big Data"))
        self.assertFalse(awa.has_usable_password() is False)

    def test_deuxieme_import_ne_cree_pas_de_doublons(self):
        self.importer(fichier_csv(CSV_OK), self.election)
        r = self.importer(fichier_csv(CSV_OK), self.election)
        rapport = r.context["rapport"]
        self.assertEqual((rapport["crees"], rapport["existants"], rapport["inscrits"], rapport["deja_inscrits"]), (0, 3, 0, 3))
        self.assertEqual(Utilisateur.objects.filter(role="etudiant").count(), 3)
        self.assertEqual(InscriptionElectorale.objects.count(), 3)

    def test_lignes_invalides_signalees_les_autres_importees(self):
        texte = (
            "matricule;nom;prenom;email\n"
            "ETU001;Diallo;Awa;awa@exemple.sn\n"
            "etu 002;Ndiaye;Moussa;\n"          # matricule invalide (espace)
            "ETU003;;Fatou;\n"                   # nom vide
            "ETU004;Sow;Ali;pas-un-email\n"      # e-mail invalide
            "ETU001;Diallo;Awa;\n"               # doublon dans le fichier
            ";Ba;Omar;\n"                        # matricule vide
        )
        r = self.importer(fichier_csv(texte))
        rapport = r.context["rapport"]
        self.assertEqual(rapport["crees"], 1)
        self.assertEqual(len(rapport["erreurs"]), 5)
        self.assertEqual({e[0] for e in rapport["erreurs"]}, {3, 4, 5, 6, 7})
        self.assertEqual(Utilisateur.objects.filter(role="etudiant").count(), 1)

    def test_colonne_obligatoire_manquante(self):
        r = self.importer(fichier_csv("nom;prenom\nDiallo;Awa\n"))
        self.assertIn("Colonnes obligatoires manquantes", str(r.context["form"].errors))
        self.assertEqual(Utilisateur.objects.filter(role="etudiant").count(), 0)

    def test_colonnes_avec_accents_et_majuscules_et_virgule(self):
        r = self.importer(fichier_csv("Matricule,Nom,Prénom,E-mail,Filière\nETU010,Sy,Aïcha,a@x.sn,Big Data\n"))
        self.assertEqual(r.context["rapport"]["crees"], 1)
        self.assertEqual(Utilisateur.objects.get(matricule="ETU010").first_name, "Aïcha")

    def test_import_excel(self):
        classeur = openpyxl.Workbook()
        feuille = classeur.active
        feuille.append(["matricule", "nom", "prenom", "email", "filiere"])
        feuille.append(["ETU020", "Fall", "Khady", "k@x.sn", "Big Data"])
        feuille.append([2024001, "Camara", "Ibrahima", None, "Big Data"])  # matricule numérique
        flux = io.BytesIO()
        classeur.save(flux)
        fichier = SimpleUploadedFile("etudiants.xlsx", flux.getvalue())
        r = self.importer(fichier, self.election)
        self.assertEqual(r.context["rapport"]["crees"], 2)
        self.assertTrue(Utilisateur.objects.filter(matricule="2024001").exists())

    def test_election_dont_le_vote_est_ouvert_refusee(self):
        ouverte = creer_election(Election.Statut.VOTE_OUVERT)
        r = self.client.post(self.url, {"fichier": fichier_csv(CSV_OK), "election": ouverte.pk})
        self.assertTrue(r.context["form"].errors.get("election"))
        self.assertEqual(Utilisateur.objects.filter(role="etudiant").count(), 0)

    def test_utilisateur_non_etudiant_pas_inscrit(self):
        Utilisateur.objects.create_user("dir", password="x", role="directeur", matricule="DIR1")
        r = self.importer(fichier_csv("matricule;nom\nDIR1;Directeur\n"), self.election)
        self.assertEqual(len(r.context["rapport"]["erreurs"]), 1)
        self.assertEqual(InscriptionElectorale.objects.count(), 0)

    def test_mot_de_passe_initial_permet_la_connexion_et_se_telecharge_une_fois(self):
        self.importer(fichier_csv(CSV_OK))
        r = self.client.post(reverse("telecharger_identifiants"))
        self.assertEqual(r.status_code, 200)
        lignes = r.content.decode("utf-8-sig").strip().splitlines()
        self.assertEqual(len(lignes), 4)  # en-tête + 3 étudiants
        identifiant, mot_de_passe = lignes[1].split(";")[3:5]
        self.assertTrue(self.client_class().login(username=identifiant, password=mot_de_passe))
        # second téléchargement : plus rien
        r2 = self.client.post(reverse("telecharger_identifiants"))
        self.assertEqual(r2.status_code, 302)

    def test_acces_reserve_a_ladmin(self):
        etudiant = Utilisateur.objects.create_user("etu", password="x", role="etudiant")
        self.client.force_login(etudiant)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, {"fichier": fichier_csv(CSV_OK)}).status_code, 403)
        self.client.logout()
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login/", r.url)


class AccueilTests(TestCase):
    def test_accueil_liste_les_elections_visibles(self):
        creer_election(Election.Statut.VOTE_OUVERT)
        etudiant = Utilisateur.objects.create_user("etu", password="x")
        self.client.force_login(etudiant)
        self.assertContains(self.client.get("/"), "Voter")

    def test_brouillon_cache_aux_etudiants_visible_pour_ladmin(self):
        creer_election(Election.Statut.BROUILLON)
        etudiant = Utilisateur.objects.create_user("etu", password="x")
        self.client.force_login(etudiant)
        self.assertContains(self.client.get("/"), "Aucune élection")
        admin = Utilisateur.objects.create_user("adm", password="x", role="admin")
        self.client.force_login(admin)
        r = self.client.get("/")
        self.assertContains(r, "BDE 1")
        self.assertContains(r, "Gérer les élections")
