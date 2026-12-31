from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from campagnes.models import Candidature, MembreListe, Programme
from elections.models import Election


class Command(BaseCommand):
    help = "Crée des comptes et des listes de démonstration (développement uniquement)."

    def add_arguments(self, parser):
        parser.add_argument("--mot-de-passe", default="Demo-BDE-2027")

    def handle(self, *args, **options):
        User = get_user_model()
        mdp = options["mot_de_passe"]

        def compte(username, role, prenom, nom, **extra):
            user, cree = User.objects.get_or_create(
                username=username,
                defaults={"role": role, "first_name": prenom, "last_name": nom, **extra},
            )
            if cree:
                user.set_password(mdp)
                user.save()
            return user

        compte("admin_demo", "admin", "Aminata", "Diop", is_staff=True, is_superuser=True)
        dir1 = compte("directeur1", "directeur", "Moussa", "Ndiaye")
        dir2 = compte("directeur2", "directeur", "Awa", "Fall")
        compte("etudiant1", "etudiant", "Cheikh", "Sow", matricule="L1-0001")

        election, _ = Election.objects.get_or_create(
            titre="Élection du BDE 2027",
            defaults={"annee_universitaire": "2026-2027", "statut": "campagne"},
        )

        horizon, cree = Candidature.objects.get_or_create(
            election=election,
            nom_liste="Liste Horizon",
            defaults={
                "directeur": dir1,
                "slogan": "Un campus qui avance ensemble",
                "statut": Candidature.Statut.VALIDEE,
            },
        )
        if cree:
            MembreListe.objects.create(candidature=horizon, nom="Moussa Ndiaye", role_liste="Président")
            MembreListe.objects.create(candidature=horizon, nom="Fatou Ba", role_liste="Trésorière")
            Programme.objects.create(
                candidature=horizon,
                resume="Améliorer la vie étudiante au quotidien.",
                axes="Wifi gratuit sur le campus\nAide aux projets étudiants\nSoirées culturelles",
                statut=Programme.StatutValidation.VALIDE,
            )

        avenir, cree = Candidature.objects.get_or_create(
            election=election,
            nom_liste="Liste Avenir",
            defaults={
                "directeur": dir2,
                "slogan": "Pensons demain",
                "statut": Candidature.Statut.SOUMISE,
            },
        )
        if cree:
            MembreListe.objects.create(candidature=avenir, nom="Awa Fall", role_liste="Présidente")
            Programme.objects.create(
                candidature=avenir,
                resume="Préparer les étudiants au monde professionnel.",
                axes="Forum des entreprises\nAteliers CV et entretiens",
                statut=Programme.StatutValidation.SOUMIS,
            )

        self.stdout.write(self.style.SUCCESS("Données de démonstration prêtes."))
        self.stdout.write(f"Mot de passe de tous les comptes : {mdp}")
        self.stdout.write("Comptes : admin_demo, directeur1, directeur2, etudiant1")
