from django.test import TestCase

# Create your tests here.


"""
Commande Django pour générer des données de test
Usage: python manage.py generate_test_data
"""
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from schools.models import Ecole
from students.models import Eleve
from accounts.models import Correcteur, Profile
from grading.models import Note
import random
from datetime import datetime, timedelta

class Command(BaseCommand):
    help = 'Génère des données de test pour l\'application Olympiades'

    def add_arguments(self, parser):
        parser.add_argument(
            '--schools',
            type=int,
            default=10,
            help='Nombre de lycées à créer (défaut: 10)'
        )
        parser.add_argument(
            '--students-per-school',
            type=int,
            default=8,
            help='Nombre d\'élèves par lycée (max 10, défaut: 8)'
        )
        parser.add_argument(
            '--correctors',
            type=int,
            default=5,
            help='Nombre de correcteurs à créer (défaut: 5)'
        )
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Supprimer toutes les données existantes avant génération'
        )

    def handle(self, *args, **options):
        if options['clear']:
            self.stdout.write(self.style.WARNING('Suppression des données existantes...'))
            Note.objects.all().delete()
            Eleve.objects.all().delete()
            Correcteur.objects.all().delete()
            Ecole.objects.all().delete()
            User.objects.filter(is_superuser=False).delete()
            self.stdout.write(self.style.SUCCESS('✓ Données supprimées'))

        # Données pour la génération
        regions = ['Dakar', 'Thiès', 'Saint-Louis', 'Kaolack', 'Ziguinchor', 'Diourbel', 'Louga', 'Fatick']
        departements = ['Dakar', 'Pikine', 'Rufisque', 'Thiès', 'Mbour', 'Saint-Louis', 'Kaolack']
        communes = ['Dakar', 'Pikine', 'Guédiawaye', 'Thiès', 'Mbour', 'Tivaouane', 'Saint-Louis']
        prenoms = ['Amadou', 'Fatou', 'Moussa', 'Aïssatou', 'Ibrahima', 'Mariama', 'Ousmane', 'Khady', 
                   'Cheikh', 'Aïda', 'Mamadou', 'Coumba', 'Abdou', 'Seynabou', 'Saliou', 'Ndèye']
        noms = ['Diop', 'Fall', 'Ndiaye', 'Sow', 'Sy', 'Ba', 'Diallo', 'Sarr', 'Kane', 'Faye', 
                'Gueye', 'Seck', 'Diouf', 'Mbaye', 'Cissé', 'Dieng']
        specialites = ['Mathématiques', 'Physique', 'Informatique', 'Sciences Générales']

        current_year = timezone.now().year

        # Créer un superutilisateur si nécessaire
        if not User.objects.filter(is_superuser=True).exists():
            self.stdout.write('Création du superutilisateur...')
            User.objects.create_superuser(
                username='admin',
                email='admin@olympiades.sn',
                password='admin123',
                first_name='Admin',
                last_name='Principal'
            )
            self.stdout.write(self.style.SUCCESS('✓ Superutilisateur créé (admin/admin123)'))

        # Créer des administrateurs
        self.stdout.write('Création des administrateurs...')
        for i in range(2):
            user = User.objects.create_user(
                username=f'admin{i+1}',
                email=f'admin{i+1}@olympiades.sn',
                password='password123',
                first_name=f'Admin{i+1}',
                last_name='Olympiades',
                is_staff=True
            )
            Profile.objects.create(
                user=user,
                role='admin',
                telephone=f'77{random.randint(100, 999)}{random.randint(1000, 9999)}'
            )
        self.stdout.write(self.style.SUCCESS(f'✓ 2 administrateurs créés'))

        # Créer des correcteurs
        self.stdout.write(f'Création de {options["correctors"]} correcteurs...')
        correcteurs = []
        for i in range(options['correctors']):
            user = User.objects.create_user(
                username=f'correcteur{i+1}',
                email=f'correcteur{i+1}@olympiades.sn',
                password='password123',
                first_name=random.choice(prenoms),
                last_name=random.choice(noms)
            )
            correcteur = Correcteur.objects.create(
                user=user,
                nom=user.last_name,
                prenom=user.first_name,
                email=user.email,
                telephone=f'77{random.randint(100, 999)}{random.randint(1000, 9999)}',
                specialite=random.choice(specialites)
            )
            correcteurs.append(correcteur)
        self.stdout.write(self.style.SUCCESS(f'✓ {len(correcteurs)} correcteurs créés'))

        # Créer des lycées
        self.stdout.write(f'Création de {options["schools"]} lycées...')
        ecoles = []
        for i in range(options['schools']):
            region = random.choice(regions)
            ecole = Ecole.objects.create(
                nom=f'Lycée {random.choice(["Mixte", "Technique", "Scientifique"])} de {random.choice(communes)}',
                region=region,
                departement=random.choice(departements),
                commune=random.choice(communes),
                email=f'lycee{i+1}@education.sn',
                telephone=f'33{random.randint(800, 899)}{random.randint(1000, 9999)}',
                mot_de_passe='password123',  # Sera hashé automatiquement
                statut='actif',
                annee_participation=current_year
            )
            ecoles.append(ecole)
        self.stdout.write(self.style.SUCCESS(f'✓ {len(ecoles)} lycées créés'))

        # Afficher les codes de connexion
        self.stdout.write(self.style.WARNING('\n📋 CODES DE CONNEXION LYCÉES:'))
        for ecole in ecoles:
            self.stdout.write(f'  {ecole.nom}')
            self.stdout.write(f'    Code: {ecole.code_unique}')
            self.stdout.write(f'    Pass: password123\n')

        # Créer des élèves
        self.stdout.write(f'Création des élèves ({options["students_per_school"]} par lycée)...')
        eleves = []
        total_eleves = 0
        
        for ecole in ecoles:
            nb_eleves = min(options['students_per_school'], 10)
            nb_premiere = min(nb_eleves // 2, 5)
            nb_terminale = min(nb_eleves - nb_premiere, 5)
            
            # Élèves de Première
            for i in range(nb_premiere):
                age = random.randint(16, 18)
                date_naissance = datetime.now().date() - timedelta(days=age*365 + random.randint(0, 365))
                
                eleve = Eleve.objects.create(
                    nom=random.choice(noms),
                    prenom=random.choice(prenoms),
                    date_naissance=date_naissance,
                    lieu_naissance=random.choice(communes),
                    classe='Première',
                    serie=random.choice(['S1', 'S2']),
                    telephone=f'77{random.randint(100, 999)}{random.randint(1000, 9999)}',
                    email=f'eleve{total_eleves+i+1}@gmail.com',
                    ecole=ecole,
                    annee_participation=current_year,
                    statut_validation=random.choice(['en_attente', 'valide', 'valide', 'valide'])
                )
                if eleve.statut_validation == 'valide':
                    eleve.date_validation = timezone.now() - timedelta(days=random.randint(1, 30))
                    eleve.save()
                eleves.append(eleve)
            
            # Élèves de Terminale
            for i in range(nb_terminale):
                age = random.randint(17, 19)
                date_naissance = datetime.now().date() - timedelta(days=age*365 + random.randint(0, 365))
                
                eleve = Eleve.objects.create(
                    nom=random.choice(noms),
                    prenom=random.choice(prenoms),
                    date_naissance=date_naissance,
                    lieu_naissance=random.choice(communes),
                    classe='Terminale',
                    serie=random.choice(['S1', 'S2']),
                    telephone=f'77{random.randint(100, 999)}{random.randint(1000, 9999)}',
                    email=f'eleve{total_eleves+nb_premiere+i+1}@gmail.com',
                    ecole=ecole,
                    annee_participation=current_year,
                    statut_validation=random.choice(['en_attente', 'valide', 'valide', 'valide'])
                )
                if eleve.statut_validation == 'valide':
                    eleve.date_validation = timezone.now() - timedelta(days=random.randint(1, 30))
                    eleve.save()
                eleves.append(eleve)
            
            total_eleves += nb_eleves

        self.stdout.write(self.style.SUCCESS(f'✓ {len(eleves)} élèves créés'))

        # Créer des notes pour les élèves validés
        self.stdout.write('Génération des notes...')
        notes_created = 0
        eleves_valides = [e for e in eleves if e.statut_validation == 'valide']
        
        for eleve in eleves_valides:
            correcteur = random.choice(correcteurs)
            # Note plus élevée pour simuler des bons élèves
            note_value = round(random.uniform(8, 20), 2)
            
            note = Note.objects.create(
                eleve=eleve,
                note=note_value,
                correcteur=correcteur,
                classe=eleve.classe,
                annee=current_year,
                commentaire=random.choice([
                    'Excellent travail',
                    'Très bon raisonnement',
                    'Bon niveau',
                    'Peut mieux faire',
                    'Travail satisfaisant',
                    ''
                ])
            )
            notes_created += 1

        # Calculer les rangs
        Note.calculer_rang('Première', current_year)
        Note.calculer_rang('Terminale', current_year)
        
        self.stdout.write(self.style.SUCCESS(f'✓ {notes_created} notes créées et rangs calculés'))

        # Statistiques finales
        self.stdout.write(self.style.SUCCESS('\n' + '='*60))
        self.stdout.write(self.style.SUCCESS('✓ GÉNÉRATION TERMINÉE !'))
        self.stdout.write(self.style.SUCCESS('='*60))
        self.stdout.write(f'\n📊 STATISTIQUES:')
        self.stdout.write(f'  • Lycées: {len(ecoles)}')
        self.stdout.write(f'  • Élèves: {len(eleves)}')
        self.stdout.write(f'    - Première: {len([e for e in eleves if e.classe == "Première"])}')
        self.stdout.write(f'    - Terminale: {len([e for e in eleves if e.classe == "Terminale"])}')
        self.stdout.write(f'    - Validés: {len(eleves_valides)}')
        self.stdout.write(f'    - En attente: {len([e for e in eleves if e.statut_validation == "en_attente"])}')
        self.stdout.write(f'  • Correcteurs: {len(correcteurs)}')
        self.stdout.write(f'  • Notes: {notes_created}')
        
        self.stdout.write(f'\n🔐 COMPTES DE TEST:')
        self.stdout.write(f'  • Superadmin: admin / admin123')
        self.stdout.write(f'  • Admin: admin1 / password123')
        self.stdout.write(f'  • Correcteur: correcteur1 / password123')
        self.stdout.write(f'  • Lycée: {ecoles[0].code_unique} / password123')
        
        self.stdout.write(self.style.SUCCESS('\n✨ Vous pouvez maintenant tester l\'application !'))