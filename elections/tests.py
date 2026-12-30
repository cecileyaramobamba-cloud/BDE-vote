from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from campagnes.models import ListeCandidate
from comptes.models import Utilisateur
from .models import Election, InscriptionElectorale

S = Election.Statut


def creer_election(statut=S.BROUILLON, debut_vote=None):
    maintenant = timezone.now()
    return Election.objects.create(
        titre=f"BDE {Election.objects.count() + 1}", annee_academique="2026-2027",
        date_debut_campagne=maintenant - timedelta(days=10),
        date_fin_campagne=maintenant - timedelta(days=5),
        date_debut_vote=debut_vote or maintenant - timedelta(hours=1),
        date_fin_vote=maintenant + timedelta(hours=5),
        statut=statut,
    )


class GestionStatutTests(TestCase):
    def setUp(self):
        self.admin = Utilisateur.objects.create_user("admin1", password="x", role="admin")
        self.client.force_login(self.admin)

    def agir(self, election, action):
        return self.client.post(reverse("elections:changer_statut", args=[election.pk, action]), follow=True)

    def preparer_vote(self, election):
        """Une liste validée et un électeur inscrit : les conditions pour ouvrir le vote."""
        directeur = Utilisateur.objects.create_user("dir", password="x", role="directeur")
        ListeCandidate.objects.create(election=election, directeur=directeur, nom="Liste A", statut="validee")
        etudiant = Utilisateur.objects.create_user("etu", password="x", matricule="E1")
        InscriptionElectorale.objects.create(election=election, etudiant=etudiant)

    def test_page_de_gestion(self):
        creer_election()
        r = self.client.get(reverse("elections:gestion"))
        self.assertContains(r, "Ouvrir la campagne")

    def test_cycle_complet(self):
        e = creer_election()
        self.preparer_vote(e)
        for action, statut in [("ouvrir_campagne", S.CAMPAGNE), ("ouvrir_vote", S.VOTE_OUVERT),
                               ("cloturer", S.VOTE_FERME), ("publier", S.PUBLIE)]:
            self.agir(e, action)
            e.refresh_from_db()
            self.assertEqual(e.statut, statut, action)

    def test_impossible_de_sauter_une_etape_ou_de_revenir_en_arriere(self):
        e = creer_election(S.BROUILLON)
        self.agir(e, "ouvrir_vote")
        e.refresh_from_db()
        self.assertEqual(e.statut, S.BROUILLON)
        e2 = creer_election(S.VOTE_FERME)
        self.agir(e2, "ouvrir_vote")
        e2.refresh_from_db()
        self.assertEqual(e2.statut, S.VOTE_FERME)

    def test_ouvrir_le_vote_exige_electeurs_et_liste_validee(self):
        e = creer_election(S.CAMPAGNE)
        r = self.agir(e, "ouvrir_vote")
        self.assertContains(r, "aucun électeur")
        etudiant = Utilisateur.objects.create_user("etu", password="x", matricule="E1")
        InscriptionElectorale.objects.create(election=e, etudiant=etudiant)
        r = self.agir(e, "ouvrir_vote")
        self.assertContains(r, "aucune liste candidate")
        e.refresh_from_db()
        self.assertEqual(e.statut, S.CAMPAGNE)

    def test_avertit_si_le_vote_ne_commence_que_plus_tard(self):
        e = creer_election(S.CAMPAGNE, debut_vote=timezone.now() + timedelta(days=2))
        e.date_fin_vote = timezone.now() + timedelta(days=3)
        e.save()
        self.preparer_vote(e)
        r = self.agir(e, "ouvrir_vote")
        self.assertContains(r, "pourront voter à partir du")

    def test_action_inconnue_404(self):
        e = creer_election()
        r = self.client.post(reverse("elections:changer_statut", args=[e.pk, "nimporte"]))
        self.assertEqual(r.status_code, 404)

    def test_get_interdit(self):
        e = creer_election()
        r = self.client.get(reverse("elections:changer_statut", args=[e.pk, "ouvrir_campagne"]))
        self.assertEqual(r.status_code, 405)

    def test_reserve_a_ladmin(self):
        e = creer_election()
        for role in ("etudiant", "directeur"):
            u = Utilisateur.objects.create_user("u_" + role, password="x", role=role)
            self.client.force_login(u)
            self.assertEqual(self.client.get(reverse("elections:gestion")).status_code, 403)
            r = self.client.post(reverse("elections:changer_statut", args=[e.pk, "ouvrir_campagne"]))
            self.assertEqual(r.status_code, 403)
        e.refresh_from_db()
        self.assertEqual(e.statut, S.BROUILLON)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("elections:gestion")).status_code, 302)
