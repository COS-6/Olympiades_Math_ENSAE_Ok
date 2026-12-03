from datetime import date
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase, override_settings

from accounts.models import Correcteur
from schools.models import Ecole
from students.models import Eleve

from .models import Annee, Note


class RangTests(TestCase):
    def test_ex_aequo_partagent_le_rang(self):
        annee = Annee.objects.create(annee=2026, date_debut=date(2026, 1, 1), date_fin=date(2026, 6, 30), active=True)
        ecole = Ecole.objects.create(nom='A', region='r', departement='d', commune='c', email='a@x.sn', telephone='1')
        user = User.objects.create_user('c', password='x')
        correcteur = Correcteur.objects.create(user=user, nom='C', prenom='C', email='c@x.sn', telephone='1', specialite='m')
        notes = []
        for i, valeur in enumerate([15, 18, 15, 12]):
            eleve = Eleve.objects.create(nom='N', prenom='P', date_naissance='2008-01-01', lieu_naissance='D',
                                         classe='Terminale', serie='S1', telephone='1', email=f'e{i}@x.sn',
                                         ecole=ecole, annee_participation=annee)
            notes.append(Note.objects.create(eleve=eleve, correcteur=correcteur, note=valeur))
        Note.calculer_rang('Terminale', 2026)
        rangs = [Note.objects.get(pk=n.pk).rang_niveau for n in notes]
        self.assertEqual(rangs, [2, 1, 2, 4])
        # La classe et l'édition de la note viennent toujours de l'élève
        self.assertEqual(notes[0].classe, 'Terminale')
        self.assertEqual(notes[0].annee_id, 2026)


class CommandesTests(TestCase):
    def setUp(self):
        self.ancienne = Annee.objects.create(annee=2019, date_debut=date(2019, 1, 1), date_fin=date(2019, 6, 30))
        Annee.objects.create(annee=2026, date_debut=date(2026, 1, 1), date_fin=date(2026, 6, 30), active=True)
        ecole = Ecole.objects.create(nom='A', region='r', departement='d', commune='c', email='a@x.sn', telephone='1')
        self.vieux = Eleve.objects.create(nom='Diop', prenom='Awa', date_naissance='2001-05-05', lieu_naissance='Dakar',
                                          classe='Terminale', serie='S1', telephone='77', email='awa@x.sn',
                                          ecole=ecole, annee_participation=self.ancienne)
        self.recent = Eleve.objects.create(nom='Fall', prenom='Ali', date_naissance='2008-05-05', lieu_naissance='Thiès',
                                           classe='Terminale', serie='S1', telephone='77', email='ali@x.sn',
                                           ecole=ecole, annee_participation_id=2026)

    def test_anonymisation_simulation_puis_application(self):
        call_command('anonymiser_donnees', stdout=StringIO())
        self.vieux.refresh_from_db()
        self.assertEqual(self.vieux.nom, 'Diop')                    # simulation : rien ne change

        call_command('anonymiser_donnees', '--appliquer', stdout=StringIO())
        self.vieux.refresh_from_db()
        self.recent.refresh_from_db()
        self.assertEqual(self.vieux.nom, 'ANONYME')
        self.assertEqual(self.vieux.prenom, self.vieux.code_eleve)
        self.assertEqual(self.vieux.telephone, '')
        self.assertNotIn('awa', self.vieux.email)
        self.assertEqual(self.recent.nom, 'Fall')                   # édition récente conservée

    def test_sauvegarde_sqlite(self):
        if connection.vendor != 'sqlite':
            self.skipTest("Test prévu pour SQLite")
        with TemporaryDirectory() as dossier, override_settings(MEDIA_ROOT=Path(dossier) / 'vide'):
            call_command('sauvegarder_base', '--dossier', dossier, stdout=StringIO())
            fichiers = list(Path(dossier).glob('base-*.sqlite3'))
            self.assertEqual(len(fichiers), 1)
            self.assertGreater(fichiers[0].stat().st_size, 0)


class MigrationDonneesTests(TransactionTestCase):
    """Rejoue les migrations sur des données au format de la production."""

    avant = [('schools', '0001_initial'), ('students', '0001_initial'),
             ('grading', '0003_annee_et_assignations'), ('accounts', '0001_initial')]
    apres = [('schools', '0003_retirer_anciens_champs'), ('students', '0003_suivi_des_decisions'),
             ('grading', '0005_annee_cles_etrangeres'), ('accounts', '0002_roles_et_echecs_connexion')]

    def test_comptes_lycees_participations_et_editions(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.avant)
        anciens = executor.loader.project_state(self.avant).apps
        AncienneEcole = anciens.get_model('schools', 'Ecole')
        AncienEleve = anciens.get_model('students', 'Eleve')
        AncienUser = anciens.get_model('auth', 'User')

        ecole = AncienneEcole.objects.create(
            nom='Lycée historique', region='r', departement='d', commune='c', email='h@x.sn', telephone='1',
            code_unique='HISTO12345', mot_de_passe=make_password('ancien-mdp'), annee_participation=2024)
        AncienEleve.objects.create(
            code_eleve='OLYM-0007', nom='N', prenom='P', date_naissance='2007-01-01', lieu_naissance='D',
            classe='Terminale', serie='S1', telephone='1', email='e@x.sn', ecole=ecole, annee_participation=2024)
        AncienUser.objects.create(username='chef', is_staff=True, password=make_password('x'))

        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(self.apres)

        nouvelle = Ecole.objects.get(code_unique='HISTO12345')
        self.assertTrue(nouvelle.user.check_password('ancien-mdp'))   # mot de passe repris tel quel
        self.assertEqual(nouvelle.user.username, 'HISTO12345')
        self.assertTrue(nouvelle.participe_a(2024))
        self.assertTrue(Annee.objects.filter(annee=2024, active=False).exists())
        self.assertEqual(Eleve.objects.get(code_eleve='OLYM-0007').annee_participation_id, 2024)
        self.assertTrue(User.objects.get(username='chef').groups.filter(name='Organisation').exists())

    def test_annee_aberrante_puis_reprise(self):
        """Scénario de la production : arrêt sur une année invalide, correction, reprise."""
        executor = MigrationExecutor(connection)
        executor.migrate(self.avant)
        anciens = executor.loader.project_state(self.avant).apps
        AncienneEcole = anciens.get_model('schools', 'Ecole')
        ecole = AncienneEcole.objects.create(
            nom='L', region='r', departement='d', commune='c', email='l@x.sn', telephone='1',
            code_unique='ABERRANT01', mot_de_passe=make_password('m'), annee_participation=775164076)

        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        with self.assertRaisesMessage(RuntimeError, 'schools_ecole id=%d' % ecole.pk):
            executor.migrate([('grading', '0004_editions')])

        AncienneEcole.objects.filter(pk=ecole.pk).update(annee_participation=2025)
        # MySQL ne sait pas annuler un ajout de colonne : on reproduit cet état.
        with connection.cursor() as cursor:
            colonnes = [c.name for c in connection.introspection.get_table_description(cursor, 'gestion_annee')]
            if 'quota_par_niveau' not in colonnes:
                cursor.execute("ALTER TABLE gestion_annee ADD COLUMN quota_par_niveau smallint NOT NULL DEFAULT 5")
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(self.apres)          # la colonne quota existe déjà : pas d'erreur
        self.assertTrue(Ecole.objects.get(code_unique='ABERRANT01').participe_a(2025))
