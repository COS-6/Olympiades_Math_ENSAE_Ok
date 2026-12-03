from datetime import date

from django.contrib.auth.models import Group, User
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.models import Correcteur
from accounts.roles import ORGANISATION
from grading.models import Annee
from schools.models import Ecole, Participation
from students.models import Eleve


@override_settings(SECURE_SSL_REDIRECT=False, ALLOWED_HOSTS=['testserver'])
class ControleAccesElevesTests(TestCase):
    """Vérifie qui peut consulter, modifier, valider et exporter les élèves."""

    def setUp(self):
        self.annee = Annee.objects.create(annee=2026, date_debut=date(2026, 1, 1), date_fin=date(2026, 6, 30), active=True)
        self.a = Ecole.objects.create(nom='A', region='r', departement='d', commune='c', email='a@x.sn', telephone='1')
        self.b = Ecole.objects.create(nom='B', region='r', departement='d', commune='c', email='b@x.sn', telephone='1')
        for e in (self.a, self.b):
            e.creer_ou_synchroniser_compte('pw-12345')
        self.e = Eleve.objects.create(nom='N', prenom='P', date_naissance='2008-01-01', lieu_naissance='Dakar',
                                      classe='Terminale', serie='S1', telephone='1', email='e@x.sn', ecole=self.a,
                                      annee_participation=self.annee)
        self.staff = User.objects.create_user('s', password='p')
        self.staff.groups.add(Group.objects.get_or_create(name=ORGANISATION)[0])
        u = User.objects.create_user('c', password='p')
        Correcteur.objects.create(user=u, nom='C', prenom='C', email='c@x.sn', telephone='1', specialite='m')

    def school(self, ecole):
        c = Client()
        c.force_login(ecole.user)
        return c

    def test_anon(self):
        c = Client()
        for u in ['', 'edit/', 'delete/']:
            r = c.get(f'/students/{self.e.pk}/{u}')
            self.assertEqual(r.status_code, 302, u)
        c.post(f'/students/{self.e.pk}/delete/')
        self.assertTrue(Eleve.objects.filter(pk=self.e.pk).exists())

    def test_other_school(self):
        c = self.school(self.b)
        self.assertEqual(c.get(f'/students/{self.e.pk}/').status_code, 302)
        c.post(f'/students/{self.e.pk}/delete/')
        self.assertTrue(Eleve.objects.filter(pk=self.e.pk).exists())

    def test_own_school(self):
        c = self.school(self.a)
        self.assertEqual(c.get(f'/students/{self.e.pk}/').status_code, 200)
        self.assertEqual(c.get(f'/students/{self.e.pk}/edit/').status_code, 200)
        c.post(f'/students/{self.e.pk}/delete/')
        self.assertFalse(Eleve.objects.filter(pk=self.e.pk).exists())

    def test_correcteur(self):
        c = Client()
        c.login(username='c', password='p')
        self.assertEqual(c.get(f'/students/{self.e.pk}/').status_code, 302)   # anonymat
        self.assertEqual(c.get(f'/students/{self.e.pk}/edit/').status_code, 302)
        self.assertEqual(c.get('/students/list/').status_code, 302)
        self.assertEqual(c.get(reverse('dashboard:export_excel')).status_code, 302)
        c.post(f'/students/{self.e.pk}/validate/')
        self.e.refresh_from_db()
        self.assertEqual(self.e.statut_validation, 'en_attente')

    def test_staff(self):
        c = Client()
        c.login(username='s', password='p')
        self.assertEqual(c.get(f'/students/{self.e.pk}/validate/').status_code, 405)
        self.assertEqual(c.get('/students/list/').status_code, 200)
        self.assertEqual(c.get(reverse('dashboard:export_excel')).status_code, 200)
        c.post(f'/students/{self.e.pk}/validate/')
        self.e.refresh_from_db()
        self.assertEqual(self.e.statut_validation, 'valide')
        self.assertEqual(self.e.valide_par, self.staff)


@override_settings(SECURE_SSL_REDIRECT=False, ALLOWED_HOSTS=['testserver'])
class QuotaEtCodesTests(TestCase):
    def setUp(self):
        self.y25 = Annee.objects.create(annee=2025, date_debut=date(2025, 1, 1), date_fin=date(2025, 6, 30))
        self.y26 = Annee.objects.create(annee=2026, date_debut=date(2026, 1, 1), date_fin=date(2026, 6, 30),
                                        active=True, quota_par_niveau=2)
        self.ecole = Ecole.objects.create(nom='A', region='r', departement='d', commune='c', email='a@x.sn', telephone='1')
        self.ecole.creer_ou_synchroniser_compte('pw-12345')
        Participation.objects.create(ecole=self.ecole, annee=self.y26)
        self.client.force_login(self.ecole.user)
        self.n = 0

    def eleve(self, annee, classe='Terminale'):
        self.n += 1
        return Eleve.objects.create(nom='N', prenom='P', date_naissance='2008-01-01', lieu_naissance='D',
                                    classe=classe, serie='S1', telephone='1', email=f'e{self.n}@x.sn',
                                    ecole=self.ecole, annee_participation=annee)

    def poster(self, classe='Terminale', consentement=True):
        self.n += 1
        donnees = {'nom': 'Ba', 'prenom': 'Ali', 'date_naissance': '2008-02-02', 'lieu_naissance': 'Dakar',
                   'classe': classe, 'serie': 'S2', 'telephone': '77', 'email': f'p{self.n}@x.sn'}
        if consentement:
            donnees['consentement'] = '1'
        return self.client.post(reverse('students:add'), donnees)

    def test_quota_compte_seulement_l_edition_en_cours(self):
        for _ in range(5):
            self.eleve(self.y25)            # anciens élèves : ne comptent pas
        self.assertEqual(self.ecole.places_restantes('Terminale', self.y26), 2)
        self.poster()
        self.poster()
        self.assertEqual(self.ecole.eleves_de(self.y26).count(), 2)
        r = self.poster()                   # quota (2) atteint
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.ecole.eleves_de(self.y26).count(), 2)
        self.poster(classe='Première')      # l'autre niveau reste ouvert
        self.assertEqual(self.ecole.eleves_de(self.y26).count(), 3)

    def test_consentement_obligatoire(self):
        r = self.poster(consentement=False)
        self.assertEqual(r.status_code, 200)
        self.assertIn('consentement', r.context['erreurs'])
        self.assertFalse(self.ecole.eleves.exists())

    def test_lycee_non_inscrit_a_l_edition(self):
        Participation.objects.all().delete()
        r = self.poster()
        self.assertRedirects(r, reverse('schools:dashboard'))
        self.assertFalse(self.ecole.eleves.exists())

    def test_code_candidat_derive_de_l_identifiant(self):
        e = self.eleve(self.y26)
        self.assertEqual(e.code_eleve, f'OLYM-26-{e.pk:04d}')
        self.assertNotEqual(self.eleve(self.y26).code_eleve, e.code_eleve)
