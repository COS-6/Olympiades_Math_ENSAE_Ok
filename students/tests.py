from django.test import TestCase, Client, override_settings
from django.contrib.auth.models import User
from schools.models import Ecole
from students.models import Eleve
from accounts.models import Correcteur

@override_settings(SECURE_SSL_REDIRECT=False, ALLOWED_HOSTS=['testserver'])
class ControleAccesElevesTests(TestCase):
    """Vérifie qui peut consulter, modifier, valider et exporter les élèves."""
    def setUp(self):
        self.a = Ecole.objects.create(nom='A', region='r', departement='d', commune='c', email='a@x.sn', telephone='1', mot_de_passe='pwA12345', annee_participation=2026)
        self.b = Ecole.objects.create(nom='B', region='r', departement='d', commune='c', email='b@x.sn', telephone='1', mot_de_passe='pwB12345', annee_participation=2026)
        self.e = Eleve.objects.create(nom='N', prenom='P', date_naissance='2008-01-01', lieu_naissance='Dakar', classe='Terminale', serie='S1', telephone='1', email='e@x.sn', ecole=self.a, annee_participation=2026)
        self.staff = User.objects.create_user('s', password='p', is_staff=True)
        u = User.objects.create_user('c', password='p')
        Correcteur.objects.create(user=u, nom='C', prenom='C', email='c@x.sn', telephone='1', specialite='m')
    def school(self, ecole):
        c = Client(); s = c.session; s['ecole_id'] = ecole.id; s.save(); return c
    def test_anon(self):
        c = Client()
        for u in ['', 'edit/', 'delete/']:
            r = c.get(f'/students/{self.e.pk}/{u}'); self.assertEqual(r.status_code, 302, u)
        r = c.post(f'/students/{self.e.pk}/delete/'); self.assertTrue(Eleve.objects.filter(pk=self.e.pk).exists())
    def test_other_school(self):
        c = self.school(self.b)
        self.assertEqual(c.get(f'/students/{self.e.pk}/').status_code, 302)
        c.post(f'/students/{self.e.pk}/delete/'); self.assertTrue(Eleve.objects.filter(pk=self.e.pk).exists())
    def test_own_school(self):
        c = self.school(self.a)
        self.assertEqual(c.get(f'/students/{self.e.pk}/').status_code, 200)
        self.assertEqual(c.get(f'/students/{self.e.pk}/edit/').status_code, 200)
        c.post(f'/students/{self.e.pk}/delete/'); self.assertFalse(Eleve.objects.filter(pk=self.e.pk).exists())
    def test_correcteur(self):
        c = Client(); c.login(username='c', password='p')
        self.assertEqual(c.get(f'/students/{self.e.pk}/').status_code, 200)
        self.assertEqual(c.get(f'/students/{self.e.pk}/edit/').status_code, 302)
        r = c.get('/students/list/'); self.assertNotContains(r, 'e@x.sn')
        self.assertEqual(c.get('/export-excel/').status_code, 302)
        c.post(f'/students/{self.e.pk}/validate/'); self.e.refresh_from_db(); self.assertEqual(self.e.statut_validation, 'en_attente')
    def test_staff(self):
        c = Client(); c.login(username='s', password='p')
        self.assertEqual(c.get(f'/students/{self.e.pk}/validate/').status_code, 405)
        self.assertEqual(c.get('/students/list/').status_code, 200)
        # Les exports staff (200) ne sont pas testés ici : ils lisent le modèle
        # Annee, dont la table n'a pas encore de migration (créée à la main en prod).
        c.post(f'/students/{self.e.pk}/validate/'); self.e.refresh_from_db(); self.assertEqual(self.e.statut_validation, 'valide')
