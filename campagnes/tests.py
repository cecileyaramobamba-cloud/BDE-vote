import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from elections.models import Election

from .models import Candidature, MembreListe, Programme

MEDIA_TEST = tempfile.mkdtemp()


def creer_election(statut="campagne"):
    # À adapter aux champs réellement obligatoires du modèle Election du groupe.
    return Election.objects.create(titre="BDE 2027", annee_universitaire="2026-2027", statut=statut)


def creer_utilisateur(nom, role):
    return get_user_model().objects.create_user(username=nom, password="mdp-test-123", role=role)


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class CampagnesTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TEST, ignore_errors=True)

    def setUp(self):
        self.election = creer_election()
        self.admin = creer_utilisateur("admin1", "admin")
        self.directeur = creer_utilisateur("dir1", "directeur")
        self.autre_directeur = creer_utilisateur("dir2", "directeur")
        self.etudiant = creer_utilisateur("etu1", "etudiant")
        self.candidature = Candidature.objects.create(
            election=self.election, directeur=self.directeur, nom_liste="Liste Alpha"
        )
        self.programme = Programme.objects.create(
            candidature=self.candidature, resume="Résumé", axes="Axe un\nAxe deux"
        )

    # ----- visibilité -----
    def test_liste_non_validee_invisible(self):
        rep = self.client.get(reverse("campagnes:liste_publiques"))
        self.assertNotContains(rep, "Liste Alpha")
        rep = self.client.get(reverse("campagnes:detail_liste", args=[self.candidature.pk]))
        self.assertEqual(rep.status_code, 404)

    def test_programme_non_valide_invisible(self):
        self.candidature.statut = Candidature.Statut.VALIDEE
        self.candidature.save()
        rep = self.client.get(reverse("campagnes:detail_liste", args=[self.candidature.pk]))
        self.assertContains(rep, "Liste Alpha")
        self.assertNotContains(rep, "Axe un")
        rep = self.client.get(reverse("campagnes:liste_publiques"))
        self.assertNotContains(rep, "Résumé")
        self.programme.statut = Programme.StatutValidation.VALIDE
        self.programme.save()
        rep = self.client.get(reverse("campagnes:detail_liste", args=[self.candidature.pk]))
        self.assertContains(rep, "Axe un")

    # ----- rôles -----
    def test_etudiant_refuse_sur_pages_directeur_et_admin(self):
        self.client.force_login(self.etudiant)
        urls = [
            reverse("campagnes:espace_directeur"),
            reverse("campagnes:editer_liste", args=[self.candidature.pk]),
            reverse("campagnes:editer_programme", args=[self.candidature.pk]),
            reverse("campagnes:validation_liste"),
            reverse("campagnes:creer_liste"),
            reverse("campagnes:valider_programme", args=[self.programme.pk]),
        ]
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_directeur_refuse_sur_pages_admin(self):
        self.client.force_login(self.directeur)
        self.assertEqual(self.client.get(reverse("campagnes:validation_liste")).status_code, 403)

    def test_directeur_ne_touche_pas_la_liste_d_un_autre(self):
        self.client.force_login(self.autre_directeur)
        url = reverse("campagnes:editer_programme", args=[self.candidature.pk])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_anonyme_redirige_vers_connexion(self):
        rep = self.client.get(reverse("campagnes:espace_directeur"))
        self.assertEqual(rep.status_code, 302)
        self.assertIn("login", rep.url)

    # ----- directeur : fiche et programme -----
    def test_fiche_et_membres_enregistres(self):
        self.client.force_login(self.directeur)
        donnees = {
            "nom_liste": "Liste Alpha 2",
            "slogan": "Ensemble",
            "membres-TOTAL_FORMS": "2",
            "membres-INITIAL_FORMS": "0",
            "membres-MIN_NUM_FORMS": "0",
            "membres-MAX_NUM_FORMS": "1000",
            "membres-0-nom": "Awa Diallo",
            "membres-0-role_liste": "Présidente",
            "membres-1-nom": "",
            "membres-1-role_liste": "",
        }
        self.client.post(reverse("campagnes:editer_liste", args=[self.candidature.pk]), donnees)
        self.candidature.refresh_from_db()
        self.assertEqual(self.candidature.nom_liste, "Liste Alpha 2")
        self.assertEqual(MembreListe.objects.filter(candidature=self.candidature).count(), 1)

    def test_programme_enregistre_puis_soumis(self):
        self.client.force_login(self.directeur)
        url = reverse("campagnes:editer_programme", args=[self.candidature.pk])
        self.client.post(url, {"resume": "Nouveau", "axes": "A\nB", "action": "save"})
        self.programme.refresh_from_db()
        self.assertEqual(self.programme.resume, "Nouveau")
        self.assertEqual(self.programme.statut, Programme.StatutValidation.BROUILLON)
        self.client.post(url, {"resume": "Nouveau", "axes": "A\nB", "action": "submit"})
        self.programme.refresh_from_db()
        self.assertEqual(self.programme.statut, Programme.StatutValidation.SOUMIS)

    def test_programme_valide_modifie_redevient_brouillon(self):
        self.programme.statut = Programme.StatutValidation.VALIDE
        self.programme.save()
        self.client.force_login(self.directeur)
        self.client.post(
            reverse("campagnes:editer_programme", args=[self.candidature.pk]),
            {"resume": "Modifié", "axes": "X", "action": "save"},
        )
        self.programme.refresh_from_db()
        self.assertEqual(self.programme.statut, Programme.StatutValidation.BROUILLON)

    def test_soumission_de_la_liste(self):
        self.client.force_login(self.directeur)
        self.client.post(reverse("campagnes:soumettre_liste", args=[self.candidature.pk]))
        self.candidature.refresh_from_db()
        self.assertEqual(self.candidature.statut, Candidature.Statut.SOUMISE)

    # ----- verrouillage -----
    def test_verrouillage_quand_vote_ouvert_ou_termine(self):
        self.client.force_login(self.directeur)
        url = reverse("campagnes:editer_programme", args=[self.candidature.pk])
        for statut in ("vote_ouvert", "clos", "publie"):
            self.election.statut = statut
            self.election.save()
            rep = self.client.post(url, {"resume": "Piraté", "axes": "x", "action": "submit"})
            self.assertEqual(rep.status_code, 302)
            self.programme.refresh_from_db()
            self.assertEqual(self.programme.resume, "Résumé", statut)
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_verrouillage_dans_le_formulaire(self):
        from .forms import ProgrammeForm

        self.election.statut = "vote_ouvert"
        self.election.save()
        form = ProgrammeForm({"resume": "X", "axes": "Y"}, instance=self.programme)
        self.assertFalse(form.is_valid())

    def test_fiche_verrouillee_quand_vote_ouvert(self):
        self.election.statut = "vote_ouvert"
        self.election.save()
        self.client.force_login(self.directeur)
        self.client.post(
            reverse("campagnes:editer_liste", args=[self.candidature.pk]),
            {"nom_liste": "Piratée", "slogan": "", "membres-TOTAL_FORMS": "0",
             "membres-INITIAL_FORMS": "0", "membres-MIN_NUM_FORMS": "0",
             "membres-MAX_NUM_FORMS": "1000"},
        )
        self.candidature.refresh_from_db()
        self.assertEqual(self.candidature.nom_liste, "Liste Alpha")

    # ----- fichiers -----
    def test_seul_le_pdf_est_accepte(self):
        self.client.force_login(self.directeur)
        faux = SimpleUploadedFile("virus.exe", b"MZ", content_type="application/octet-stream")
        self.client.post(
            reverse("campagnes:editer_programme", args=[self.candidature.pk]),
            {"resume": "R", "axes": "A", "document_pdf": faux, "action": "save"},
        )
        self.programme.refresh_from_db()
        self.assertFalse(self.programme.document_pdf)

    def test_pdf_accepte(self):
        self.client.force_login(self.directeur)
        pdf = SimpleUploadedFile("programme.pdf", b"%PDF-1.4 test", content_type="application/pdf")
        self.client.post(
            reverse("campagnes:editer_programme", args=[self.candidature.pk]),
            {"resume": "R", "axes": "A", "document_pdf": pdf, "action": "save"},
        )
        self.programme.refresh_from_db()
        self.assertTrue(self.programme.document_pdf)

    # ----- administrateur -----
    def test_admin_cree_une_liste(self):
        self.client.force_login(self.admin)
        self.client.post(
            reverse("campagnes:creer_liste"),
            {"election": self.election.pk, "directeur": self.autre_directeur.pk, "nom_liste": "Liste Beta"},
        )
        self.assertTrue(Candidature.objects.filter(nom_liste="Liste Beta").exists())

    def test_admin_valide_la_liste_et_le_programme(self):
        self.candidature.statut = Candidature.Statut.SOUMISE
        self.candidature.save()
        self.programme.statut = Programme.StatutValidation.SOUMIS
        self.programme.save()
        self.client.force_login(self.admin)
        self.client.post(
            reverse("campagnes:valider_candidature", args=[self.candidature.pk]),
            {"statut": "validee", "commentaire_admin": ""},
        )
        self.client.post(
            reverse("campagnes:valider_programme", args=[self.programme.pk]),
            {"statut": "valide", "commentaire_admin": ""},
        )
        self.candidature.refresh_from_db()
        self.programme.refresh_from_db()
        self.assertEqual(self.candidature.statut, Candidature.Statut.VALIDEE)
        self.assertEqual(self.programme.statut, Programme.StatutValidation.VALIDE)
        rep = self.client.get(reverse("campagnes:liste_publiques"))
        self.assertContains(rep, "Liste Alpha")

    def test_correction_exige_un_commentaire(self):
        self.programme.statut = Programme.StatutValidation.SOUMIS
        self.programme.save()
        self.client.force_login(self.admin)
        url = reverse("campagnes:valider_programme", args=[self.programme.pk])
        self.client.post(url, {"statut": "a_corriger", "commentaire_admin": ""})
        self.programme.refresh_from_db()
        self.assertEqual(self.programme.statut, Programme.StatutValidation.SOUMIS)
        self.client.post(url, {"statut": "a_corriger", "commentaire_admin": "Précisez l'axe 2"})
        self.programme.refresh_from_db()
        self.assertEqual(self.programme.statut, Programme.StatutValidation.A_CORRIGER)
        self.assertEqual(self.programme.commentaire_admin, "Précisez l'axe 2")

    def test_statut_libre_refuse_pour_l_admin(self):
        self.programme.statut = Programme.StatutValidation.SOUMIS
        self.programme.save()
        self.client.force_login(self.admin)
        self.client.post(
            reverse("campagnes:valider_programme", args=[self.programme.pk]),
            {"statut": "brouillon", "commentaire_admin": ""},
        )
        self.programme.refresh_from_db()
        self.assertEqual(self.programme.statut, Programme.StatutValidation.SOUMIS)

    def test_brouillon_non_validable(self):
        self.client.force_login(self.admin)
        rep = self.client.post(
            reverse("campagnes:valider_candidature", args=[self.candidature.pk]),
            {"statut": "validee", "commentaire_admin": ""},
        )
        self.assertEqual(rep.status_code, 302)
        self.candidature.refresh_from_db()
        self.assertEqual(self.candidature.statut, Candidature.Statut.BROUILLON)

    # ----- pages et données de démo -----
    def test_toutes_les_pages_s_affichent(self):
        cas = [
            (self.admin, ["accueil", "campagnes:validation_liste", "campagnes:creer_liste"]),
            (self.directeur, ["campagnes:espace_directeur"]),
            (self.etudiant, ["accueil", "campagnes:liste_publiques"]),
        ]
        for user, noms in cas:
            self.client.force_login(user)
            for nom in noms:
                self.assertEqual(self.client.get(reverse(nom)).status_code, 200, nom)
        self.client.force_login(self.directeur)
        for nom in ("campagnes:editer_liste", "campagnes:editer_programme"):
            self.assertEqual(self.client.get(reverse(nom, args=[self.candidature.pk])).status_code, 200)
        self.client.force_login(self.admin)
        self.candidature.statut = Candidature.Statut.SOUMISE
        self.candidature.save()
        self.programme.statut = Programme.StatutValidation.SOUMIS
        self.programme.save()
        self.assertEqual(self.client.get(reverse("campagnes:valider_candidature", args=[self.candidature.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("campagnes:valider_programme", args=[self.programme.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)

    def test_commande_de_demo(self):
        call_command("creer_donnees_demo", verbosity=0)
        call_command("creer_donnees_demo", verbosity=0)  # relançable sans doublon
        self.assertEqual(Candidature.objects.filter(nom_liste="Liste Horizon").count(), 1)
