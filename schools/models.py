import secrets
import string

from django.conf import settings
from django.db import models

class Ecole(models.Model):
    """Modèle représentant un lycée participant aux Olympiades"""
    
    STATUT_CHOICES = [
        ('actif', 'Actif'),
        ('desactive', 'Désactivé'),
    ]
    
    nom = models.CharField(max_length=200, verbose_name="Nom de l'établissement")
    region = models.CharField(max_length=100, verbose_name="Région")
    departement = models.CharField(max_length=100, verbose_name="Département")
    commune = models.CharField(max_length=100, verbose_name="Commune")
    email = models.EmailField(unique=True, verbose_name="Email")
    telephone = models.CharField(max_length=20, verbose_name="Téléphone")
    code_unique = models.CharField(max_length=20, unique=True, editable=False, verbose_name="Code unique")
    # Compte de connexion du lycée (identifiant = code unique). Le mot de passe
    # est géré par Django : changement, réinitialisation par e-mail, blocage.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='ecole', verbose_name="Compte de connexion",
    )
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='actif', verbose_name="Statut")
    date_creation = models.DateTimeField(auto_now_add=True, verbose_name="Date de création")
    
    class Meta:
        verbose_name = "École"
        verbose_name_plural = "Écoles"
        ordering = ['nom']
    
    def __str__(self):
        return f"{self.nom} - {self.region}"
    
    def save(self, *args, **kwargs):
        if not self.code_unique:
            self.code_unique = self.generer_code_unique()
        super().save(*args, **kwargs)

    def generer_code_unique(self):
        """Génère un code d'accès unique pour le lycée."""
        while True:
            code = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(10))
            if not Ecole.objects.filter(code_unique=code).exists():
                return code

    def creer_ou_synchroniser_compte(self, mot_de_passe=None):
        """Crée le compte de connexion du lycée, ou le met à jour.

        Le compte est actif seulement si le lycée l'est. Renvoie l'utilisateur.
        """
        from django.contrib.auth.models import Group, User

        from accounts.roles import LYCEE

        user = self.user or User(username=self.code_unique)
        user.email = self.email
        user.first_name = self.nom[:150]
        user.is_active = self.statut == 'actif'
        if mot_de_passe:
            user.set_password(mot_de_passe)
        elif not user.pk:
            user.set_unusable_password()
        user.save()
        user.groups.add(Group.objects.get_or_create(name=LYCEE)[0])
        if self.user_id != user.pk:
            self.user = user
            super().save(update_fields=['user'])
        return user

    def participe_a(self, annee):
        annee = getattr(annee, 'annee', annee)
        return self.participations.filter(annee=annee).exists()

    def eleves_de(self, annee):
        return self.eleves.filter(annee_participation=getattr(annee, 'annee', annee))

    def places_restantes(self, classe, annee):
        """Places encore disponibles dans un niveau pour une édition."""
        if annee is None:
            return 0
        pris = self.eleves.filter(annee_participation=annee.annee, classe=classe).count()
        return max(annee.quota_par_niveau - pris, 0)

    @property
    def nombre_eleves(self):
        """Nombre total d'élèves inscrits (toutes éditions)."""
        return self.eleves.count()


class Participation(models.Model):
    """Inscription d'un lycée à une édition du concours."""

    ecole = models.ForeignKey(Ecole, on_delete=models.CASCADE, related_name='participations', verbose_name="Lycée")
    annee = models.ForeignKey(
        'grading.Annee', to_field='annee', db_column='annee',
        on_delete=models.PROTECT, related_name='participations', verbose_name="Édition",
    )
    date_inscription = models.DateTimeField(auto_now_add=True, verbose_name="Inscrit le")

    class Meta:
        verbose_name = "Participation"
        verbose_name_plural = "Participations"
        ordering = ['-annee', 'ecole__nom']
        constraints = [
            models.UniqueConstraint(fields=['ecole', 'annee'], name='participation_unique_par_edition'),
        ]

    def __str__(self):
        return f"{self.ecole.nom} — {self.annee_id}"
