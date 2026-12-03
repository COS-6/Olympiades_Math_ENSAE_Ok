"""
Données de démonstration pour le développement local.

    python manage.py seed_demo

Comptes créés (développement uniquement) :
    organisation   : demo-admin   / demo-olympiades
    validateur     : demo-valid   / demo-olympiades
    correcteurs    : demo-corr1…3 / demo-olympiades
    lycées         : codes affichés en fin de commande, mot de passe demo-olympiades

Refusé si DEBUG est désactivé, pour ne jamais toucher la base de production.
"""
import random
from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import Correcteur
from accounts.roles import CORRECTEUR, ORGANISATION, VALIDATEUR
from grading.models import Annee, AssignationCorrecteur, Note
from publications.models import Publication
from schools.models import Ecole, Participation
from students.models import Eleve

MOT_DE_PASSE_DEMO = 'demo-olympiades'

LYCEES = [
    ('Lycée Lamine Guèye', 'Dakar', 'Dakar', 'Plateau'),
    ('Lycée Seydina Limamou Laye', 'Dakar', 'Guédiawaye', 'Guédiawaye'),
    ('Lycée Malick Sy', 'Thiès', 'Thiès', 'Thiès Nord'),
    ('Lycée Ahmadou Bamba', 'Diourbel', 'Diourbel', 'Diourbel'),
    ('Lycée Djignabo Bassène', 'Ziguinchor', 'Ziguinchor', 'Ziguinchor'),
    ('Lycée Charles de Gaulle', 'Saint-Louis', 'Saint-Louis', 'Saint-Louis'),
    ('Lycée Valdiodio Ndiaye', 'Kaolack', 'Kaolack', 'Kaolack'),
]
PRENOMS = ['Awa', 'Moussa', 'Fatou', 'Ibrahima', 'Aminata', 'Cheikh', 'Mariama', 'Ousmane', 'Khady',
           'Abdoulaye', 'Ndeye', 'Mamadou', 'Coumba', 'Alioune', 'Bineta', 'Pape', 'Astou', 'Serigne']
NOMS = ['Diop', 'Ndiaye', 'Fall', 'Sow', 'Ba', 'Diallo', 'Faye', 'Sarr', 'Gueye', 'Mbaye', 'Cissé', 'Kane', 'Seck', 'Thiam']


class Command(BaseCommand):
    help = "Remplit la base locale avec des données de démonstration (DEBUG uniquement)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Refusé : seed_demo ne s'exécute qu'avec DJANGO_DEBUG=True (base locale).")
        if Ecole.objects.exists():
            raise CommandError("La base contient déjà des lycées : seed_demo ne s'exécute que sur une base vide.")

        random.seed(42)
        annee_num = timezone.localdate().year
        with transaction.atomic():
            annee, _ = Annee.objects.get_or_create(
                annee=annee_num,
                defaults={'date_debut': date(annee_num, 1, 15), 'date_fin': date(annee_num, 6, 30), 'active': True},
            )

            admin, _ = User.objects.get_or_create(
                username='demo-admin',
                defaults={'first_name': 'Aïssatou', 'last_name': 'Diagne', 'is_staff': True, 'is_superuser': True},
            )
            admin.set_password(MOT_DE_PASSE_DEMO)
            admin.save()
            admin.groups.add(Group.objects.get_or_create(name=ORGANISATION)[0])

            valid = User.objects.create_user('demo-valid', password=MOT_DE_PASSE_DEMO,
                                             first_name='Ousmane', last_name='Faye', email='valid@demo.local')
            valid.groups.add(Group.objects.get_or_create(name=VALIDATEUR)[0])
            groupe_correcteur = Group.objects.get_or_create(name=CORRECTEUR)[0]

            correcteurs = []
            for i, (prenom, nom, spe) in enumerate([
                ('Babacar', 'Ndour', 'Analyse'), ('Mame Diarra', 'Sène', 'Algèbre'), ('Lamine', 'Touré', 'Géométrie'),
            ], start=1):
                user = User.objects.create_user(f'demo-corr{i}', password=MOT_DE_PASSE_DEMO,
                                                first_name=prenom, last_name=nom)
                user.groups.add(groupe_correcteur)
                correcteurs.append(Correcteur.objects.create(
                    user=user, prenom=prenom, nom=nom, email=f'corr{i}@demo.local',
                    telephone=f'77 000 00 0{i}', specialite=spe))

            codes = []
            n = 0
            for nom, region, dep, commune in LYCEES:
                ecole = Ecole.objects.create(
                    nom=nom, region=region, departement=dep, commune=commune,
                    email=f'{nom.lower().replace(" ", ".").replace("è", "e").replace("é", "e")}@demo.local',
                    telephone='33 800 00 00')
                ecole.creer_ou_synchroniser_compte(MOT_DE_PASSE_DEMO)
                Participation.objects.create(ecole=ecole, annee=annee)
                codes.append((nom, ecole.code_unique))
                for classe in ('Première', 'Terminale'):
                    for _ in range(random.randint(2, 5)):
                        n += 1
                        statut = random.choices(['valide', 'en_attente', 'rejete'], [6, 3, 1])[0]
                        Eleve.objects.create(
                            nom=random.choice(NOMS), prenom=random.choice(PRENOMS),
                            date_naissance=date(annee_num - (17 if classe == 'Première' else 18), random.randint(1, 12), random.randint(1, 28)),
                            lieu_naissance=commune, classe=classe, serie=random.choice(['S1', 'S2']),
                            telephone=f'77 {random.randint(100, 999)} {random.randint(10, 99)} {random.randint(10, 99)}',
                            email=f'eleve{n}@demo.local', ecole=ecole, annee_participation=annee,
                            statut_validation=statut,
                            date_validation=timezone.now() if statut != 'en_attente' else None,
                            valide_par=admin if statut != 'en_attente' else None,
                            motif_rejet="Élève non inscrit en série scientifique." if statut == 'rejete' else '')

            valides = list(Eleve.objects.filter(statut_validation='valide'))
            for i, eleve in enumerate(valides):
                correcteur = correcteurs[i % len(correcteurs)]
                AssignationCorrecteur.objects.create(eleve=eleve, correcteur=correcteur, annee=annee)
                if random.random() < 0.6:
                    Note.objects.create(eleve=eleve, correcteur=correcteur, note=round(random.uniform(4, 19.5), 2))
            for classe in ('Première', 'Terminale'):
                Note.calculer_rang(classe, annee_num)

            maintenant = timezone.now()
            Publication.objects.create(
                titre=f"Avis de concours — Olympiades de Mathématiques {annee_num}",
                categorie='avis_concours', statut='publie', epingle=True, auteur=admin,
                date_publication=maintenant - timedelta(days=20),
                date_limite=timezone.localdate() + timedelta(days=25),
                resume="Les inscriptions à l'édition sont ouvertes. Chaque lycée peut présenter jusqu'à 5 élèves de Première et 5 de Terminale.",
                contenu=("L'ENSAE organise l'édition des Olympiades de Mathématiques, ouverte aux élèves de Première et de Terminale des séries S1 et S2.\n\n"
                         "Les inscriptions se font exclusivement par les établissements, depuis l'espace lycée de la plateforme, à l'aide du code d'accès transmis par l'organisation.\n\n"
                         "L'épreuve écrite, d'une durée de quatre heures, se déroulera dans les centres régionaux. Les candidats devront se munir de leur convocation et d'une pièce d'identité."))
            Publication.objects.create(
                titre="Calendrier de l'épreuve écrite et centres d'examen",
                categorie='communique', statut='publie', auteur=admin,
                date_publication=maintenant - timedelta(days=6),
                resume="Retrouvez la liste des centres régionaux et les horaires de convocation des candidats.",
                contenu="L'épreuve écrite aura lieu simultanément dans tous les centres régionaux.\n\nLes candidats doivent se présenter trente minutes avant le début de l'épreuve.")
            Publication.objects.create(
                titre="Résultats de l'édition précédente : les lauréats à l'honneur",
                categorie='resultats', statut='publie', auteur=admin,
                date_publication=maintenant - timedelta(days=60),
                resume="Découvrez le palmarès national et les établissements les mieux classés de la dernière édition.",
                contenu="Félicitations à l'ensemble des lauréats et à leurs enseignants.\n\nLa cérémonie de remise des prix s'est tenue en présence des partenaires du concours.")
            Publication.objects.create(
                titre="Préparer les Olympiades : sujets des années précédentes",
                categorie='document', statut='publie', auteur=admin,
                date_publication=maintenant - timedelta(days=3),
                resume="Les sujets des éditions passées sont mis à disposition des élèves et des enseignants pour s'entraîner.",
                contenu="Les sujets sont classés par niveau. Les corrigés détaillés seront publiés à l'issue de l'édition en cours.")
            Publication.objects.create(
                titre="Brouillon : cérémonie de remise des prix",
                categorie='actualite', statut='brouillon', auteur=admin,
                resume="Texte en préparation.", contenu="À compléter.")

        self.stdout.write(self.style.SUCCESS(f"Données de démonstration créées : {len(LYCEES)} lycées, {n} candidats, {len(correcteurs)} correcteurs."))
        self.stdout.write("Comptes : demo-admin (organisation), demo-valid (validateur), demo-corr1…3, mot de passe « %s »." % MOT_DE_PASSE_DEMO)
        for nom, code in codes:
            self.stdout.write(f"  {code}  {nom}")
