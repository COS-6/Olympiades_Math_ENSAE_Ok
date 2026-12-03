from datetime import date

from django.contrib.auth.models import Group, User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from grading.models import Annee
from schools.models import Ecole

from .models import EchecConnexion
from .roles import ORGANISATION, VALIDATEUR
from .securite import MAX_ECHECS


@override_settings(SECURE_SSL_REDIRECT=False, ALLOWED_HOSTS=['testserver'])
class ConnexionTests(TestCase):
    def setUp(self):
        Annee.objects.create(annee=2026, date_debut=date(2026, 1, 1), date_fin=date(2026, 6, 30), active=True)
        self.user = User.objects.create_user('agent', password='bon-mot-de-passe', email='agent@x.sn')
        self.user.groups.add(Group.objects.get_or_create(name=ORGANISATION)[0])
        self.ecole = Ecole.objects.create(nom='A', region='r', departement='d', commune='c',
                                          email='lycee@x.sn', telephone='1')
        self.ecole.creer_ou_synchroniser_compte('mdp-lycee-1')

    def test_blocage_apres_echecs_repetes(self):
        url = reverse('accounts:login')
        for _ in range(MAX_ECHECS):
            self.client.post(url, {'username': 'agent', 'password': 'faux'})
        r = self.client.post(url, {'username': 'agent', 'password': 'bon-mot-de-passe'})
        self.assertEqual(r.status_code, 200)                    # même le bon mot de passe est refusé
        self.assertContains(r, 'Trop de tentatives')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_succes_efface_les_echecs(self):
        url = reverse('accounts:login')
        self.client.post(url, {'username': 'agent', 'password': 'faux'})
        self.client.post(url, {'username': 'agent', 'password': 'bon-mot-de-passe'})
        self.assertFalse(EchecConnexion.objects.filter(identifiant='agent').exists())

    def test_blocage_connexion_lycee(self):
        url = reverse('accounts:school_login')
        for _ in range(MAX_ECHECS):
            self.client.post(url, {'code_unique': self.ecole.code_unique, 'mot_de_passe': 'faux'})
        r = self.client.post(url, {'code_unique': self.ecole.code_unique, 'mot_de_passe': 'mdp-lycee-1'})
        self.assertContains(r, 'Trop de tentatives')

    def test_lycee_desactive_ne_peut_pas_se_connecter(self):
        self.ecole.statut = 'desactive'
        self.ecole.save()
        self.ecole.creer_ou_synchroniser_compte()
        r = self.client.post(reverse('accounts:school_login'),
                             {'code_unique': self.ecole.code_unique, 'mot_de_passe': 'mdp-lycee-1'})
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertEqual(r.status_code, 200)

    def test_deconnexion_en_post_uniquement(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse('accounts:logout')).status_code, 405)
        self.assertIn('_auth_user_id', self.client.session)
        self.client.post(reverse('accounts:logout'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_mot_de_passe_oublie_lycee(self):
        self.client.post(reverse('accounts:password_reset'), {'email': 'lycee@x.sn'})
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(self.ecole.code_unique, mail.outbox[0].body)
        self.assertIn('/accounts/reinitialiser/', mail.outbox[0].body)

    def test_lycee_peut_changer_son_mot_de_passe(self):
        self.client.force_login(self.ecole.user)
        r = self.client.post(reverse('accounts:change_password'), {
            'old_password': 'mdp-lycee-1', 'new_password1': 'Nouveau-Mdp-2026', 'new_password2': 'Nouveau-Mdp-2026'})
        self.assertRedirects(r, reverse('schools:dashboard'))
        self.ecole.user.refresh_from_db()
        self.assertTrue(self.ecole.user.check_password('Nouveau-Mdp-2026'))


@override_settings(SECURE_SSL_REDIRECT=False, ALLOWED_HOSTS=['testserver'])
class RolesTests(TestCase):
    def setUp(self):
        Annee.objects.create(annee=2026, date_debut=date(2026, 1, 1), date_fin=date(2026, 6, 30), active=True)
        self.valid = User.objects.create_user('valid', password='x')
        self.valid.groups.add(Group.objects.get_or_create(name=VALIDATEUR)[0])

    def test_validateur_voit_les_candidatures_mais_pas_le_reste(self):
        self.client.force_login(self.valid)
        self.assertEqual(self.client.get(reverse('administration:eleves')).status_code, 200)
        self.assertEqual(self.client.get(reverse('dashboard:stats')).status_code, 200)
        for nom in ['administration:dashboard', 'administration:ecoles', 'administration:correcteurs',
                    'administration:equipe', 'administration:annees']:
            with self.subTest(nom):
                self.assertEqual(self.client.get(reverse(nom)).status_code, 302)
        self.assertEqual(self.client.get(reverse('dashboard:export_excel')).status_code, 302)

    def test_is_staff_seul_ne_donne_plus_acces(self):
        staff = User.objects.create_user('ancien', password='x', is_staff=True)
        self.client.force_login(staff)
        self.assertEqual(self.client.get(reverse('administration:dashboard')).status_code, 302)

    def test_creation_d_un_membre_validateur(self):
        admin = User.objects.create_user('chef', password='x')
        admin.groups.add(Group.objects.get_or_create(name=ORGANISATION)[0])
        self.client.force_login(admin)
        self.client.post(reverse('administration:membre_create'), {
            'first_name': 'Awa', 'last_name': 'Sy', 'username': 'a.sy', 'email': 'a@x.sn', 'role': VALIDATEUR})
        membre = User.objects.get(username='a.sy')
        self.assertEqual(list(membre.groups.values_list('name', flat=True)), [VALIDATEUR])
        self.assertEqual(self.client.get(reverse('administration:equipe')).status_code, 200)
