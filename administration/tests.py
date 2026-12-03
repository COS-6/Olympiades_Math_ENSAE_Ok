from datetime import date

from django.contrib.auth.models import Group, User
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Correcteur
from accounts.roles import CORRECTEUR, ORGANISATION
from grading.models import Annee
from publications.models import Publication
from schools.models import Ecole, Participation
from students.models import Eleve


@override_settings(SECURE_SSL_REDIRECT=False, ALLOWED_HOSTS=['testserver'])
class BaseCas(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.annee = Annee.objects.create(annee=2026, date_debut=date(2026, 1, 1), date_fin=date(2026, 6, 30), active=True)
        cls.ecole = Ecole.objects.create(nom='Lycée Test', region='Dakar', departement='Dakar', commune='Plateau',
                                         email='lycee@test.sn', telephone='1')
        cls.ecole.creer_ou_synchroniser_compte('motdepasse1')
        Participation.objects.create(ecole=cls.ecole, annee=cls.annee)
        cls.eleve = Eleve.objects.create(nom='Diop', prenom='Awa', date_naissance=date(2008, 1, 1), lieu_naissance='Dakar',
                                         classe='Terminale', serie='S1', telephone='1', email='awa@test.sn',
                                         ecole=cls.ecole, annee_participation=cls.annee)
        cls.admin = User.objects.create_user('admin', password='x')
        cls.admin.groups.add(Group.objects.get_or_create(name=ORGANISATION)[0])
        u = User.objects.create_user('corr', password='x')
        u.groups.add(Group.objects.get_or_create(name=CORRECTEUR)[0])
        cls.correcteur = Correcteur.objects.create(user=u, nom='Ndour', prenom='Babacar', email='c@test.sn',
                                                   telephone='1', specialite='Analyse')
        cls.pub = Publication.objects.create(titre='Avis de concours 2026', categorie='avis_concours',
                                             resume='Résumé', contenu='Contenu', statut='publie')
        cls.brouillon = Publication.objects.create(titre='Brouillon secret', resume='r', contenu='c')

    def client_ecole(self):
        self.client.force_login(self.ecole.user)
        return self.client


class PagesPubliquesTests(BaseCas):
    def test_accueil_sans_connexion(self):
        r = self.client.get(reverse('publications:home'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Avis de concours 2026')
        self.assertNotContains(r, 'Brouillon secret')

    def test_liste_et_detail(self):
        self.assertContains(self.client.get(reverse('publications:liste')), 'Avis de concours 2026')
        self.assertEqual(self.client.get(self.pub.get_absolute_url()).status_code, 200)

    def test_brouillon_invisible_du_public(self):
        self.assertEqual(self.client.get(self.brouillon.get_absolute_url()).status_code, 404)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(self.brouillon.get_absolute_url()).status_code, 200)

    def test_pages_de_connexion(self):
        self.assertEqual(self.client.get(reverse('accounts:login')).status_code, 200)
        self.assertEqual(self.client.get(reverse('accounts:school_login')).status_code, 200)


class AdministrationAccesTests(BaseCas):
    URLS = ['administration:dashboard', 'administration:ecoles', 'administration:ecole_create',
            'administration:eleves', 'administration:correcteurs', 'administration:correcteur_create',
            'administration:publications', 'administration:publication_create', 'administration:annees']

    def test_toutes_les_pages_admin_s_affichent(self):
        self.client.force_login(self.admin)
        for nom in self.URLS:
            with self.subTest(nom):
                self.assertEqual(self.client.get(reverse(nom)).status_code, 200)
        for nom, pk in [('administration:ecole_detail', self.ecole.pk), ('administration:ecole_edit', self.ecole.pk),
                        ('administration:correcteur_edit', self.correcteur.pk),
                        ('administration:publication_edit', self.pub.pk), ('administration:annee_edit', self.annee.pk)]:
            with self.subTest(nom):
                self.assertEqual(self.client.get(reverse(nom, args=[pk])).status_code, 200)

    def test_refuse_aux_correcteurs_lycees_et_anonymes(self):
        url = reverse('administration:dashboard')
        self.assertEqual(self.client.get(url).status_code, 302)          # anonyme
        self.client_ecole()
        self.assertEqual(self.client.get(url).status_code, 302)          # lycée
        self.client.force_login(self.correcteur.user)
        r = self.client.get(url)
        self.assertEqual(r.status_code, 302)
        self.assertNotEqual(r.url, url)

    def test_validation_groupee(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('administration:eleves_action'), {'action': 'valider', 'ids': [self.eleve.pk]})
        self.eleve.refresh_from_db()
        self.assertEqual(self.eleve.statut_validation, 'valide')
        self.assertIsNotNone(self.eleve.date_validation)

    def test_validation_refusee_en_get(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('administration:eleves_action')).status_code, 405)

    def test_redirection_externe_ignoree(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse('administration:eleves_action'),
                             {'action': 'valider', 'ids': [self.eleve.pk], 'next': '//exemple.com/'})
        self.assertEqual(r.url, reverse('administration:eleves'))


class CreationComptesTests(BaseCas):
    def test_creation_lycee_genere_un_acces_affiche_une_fois(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse('administration:ecole_create'), {
            'nom': 'Nouveau lycée', 'region': 'Thiès', 'departement': 'Thiès', 'commune': 'Thiès',
            'email': 'nouveau@test.sn', 'telephone': '2', 'inscrire': 'on'})
        ecole = Ecole.objects.get(email='nouveau@test.sn')
        self.assertRedirects(r, reverse('administration:ecole_detail', args=[ecole.pk]), fetch_redirect_response=False)
        page = self.client.get(r.url)
        secret = page.context['secret']
        self.assertEqual(ecole.user.username, ecole.code_unique)
        self.assertTrue(ecole.user.check_password(secret['mot_de_passe']))
        self.assertNotIn(secret['mot_de_passe'], ecole.user.password)   # stocké haché
        self.assertTrue(ecole.participe_a(self.annee))
        self.assertTrue(ecole.user.groups.filter(name='Lycée').exists())
        self.assertIsNone(self.client.get(r.url).context['secret'])     # plus affiché ensuite

    def test_creation_correcteur_cree_le_compte(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('administration:correcteur_create'), {
            'prenom': 'Mame', 'nom': 'Sène', 'username': 'm.sene', 'email': 'ms@test.sn',
            'telephone': '3', 'specialite': 'Algèbre'})
        user = User.objects.get(username='m.sene')
        self.assertTrue(hasattr(user, 'correcteur'))
        self.assertFalse(user.is_staff)
        self.assertTrue(user.groups.filter(name=CORRECTEUR).exists())

    def test_desactiver_correcteur_bloque_la_connexion(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('administration:correcteur_toggle', args=[self.correcteur.pk]))
        self.correcteur.user.refresh_from_db()
        self.assertFalse(self.correcteur.user.is_active)


class EspacesParRoleTests(BaseCas):
    def test_espace_lycee(self):
        self.client_ecole()
        for nom in ['schools:dashboard', 'schools:profile', 'students:add']:
            with self.subTest(nom):
                self.assertEqual(self.client.get(reverse(nom)).status_code, 200)
        self.assertEqual(self.client.get(reverse('students:detail', args=[self.eleve.pk])).status_code, 200)

    def test_espace_correcteur(self):
        self.client.force_login(self.correcteur.user)
        for nom in ['grading:dashboard', 'grading:mes_eleves', 'grading:add_note', 'grading:my_notes', 'dashboard:stats']:
            with self.subTest(nom):
                self.assertEqual(self.client.get(reverse(nom)).status_code, 200)

    def test_correcteur_ne_voit_pas_les_noms(self):
        """Correction anonyme : ni fiche élève, ni noms dans les statistiques."""
        from grading.models import Note
        self.eleve.statut_validation = 'valide'
        self.eleve.save()
        Note.objects.create(eleve=self.eleve, correcteur=self.correcteur, note=15)
        self.client.force_login(self.correcteur.user)
        self.assertEqual(self.client.get(reverse('students:detail', args=[self.eleve.pk])).status_code, 302)
        self.assertEqual(self.client.get(reverse('students:list')).status_code, 302)
        stats = self.client.get(reverse('dashboard:stats'))
        self.assertNotContains(stats, 'Diop')
        self.assertNotContains(stats, 'Lycée Test')
        self.assertContains(stats, self.eleve.code_eleve)

    def test_pages_staff_existantes(self):
        self.client.force_login(self.admin)
        for nom in ['dashboard:stats', 'grading:assignations_dashboard', 'grading:dashboard', 'students:list']:
            with self.subTest(nom):
                self.assertEqual(self.client.get(reverse(nom)).status_code, 200)

    def test_connexion_redirige_selon_le_role(self):
        r = self.client.post(reverse('accounts:login'), {'username': 'admin', 'password': 'x'})
        self.assertEqual(r.url, reverse('administration:dashboard'))
        self.client.logout()
        r = self.client.post(reverse('accounts:login'), {'username': 'corr', 'password': 'x'})
        self.assertEqual(r.url, reverse('grading:dashboard'))

    def test_connexion_lycee_code_en_minuscules(self):
        r = self.client.post(reverse('accounts:school_login'),
                             {'code_unique': self.ecole.code_unique.lower(), 'mot_de_passe': 'motdepasse1'})
        self.assertEqual(r.url, reverse('schools:dashboard'))
