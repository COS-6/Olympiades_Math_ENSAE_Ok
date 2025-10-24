from django.db import models
from django.contrib.auth.hashers import make_password, check_password
import secrets
import string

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
    mot_de_passe = models.CharField(max_length=128, verbose_name="Mot de passe")
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='actif', verbose_name="Statut")
    date_creation = models.DateTimeField(auto_now_add=True, verbose_name="Date de création")
    annee_participation = models.IntegerField(verbose_name="Année de participation")
    
    class Meta:
        verbose_name = "École"
        verbose_name_plural = "Écoles"
        ordering = ['nom']
    
    def __str__(self):
        return f"{self.nom} - {self.region}"
    
    def save(self, *args, **kwargs):
        if not self.code_unique:
            self.code_unique = self.generer_code_unique()
        if not self.pk and not self.mot_de_passe.startswith('pbkdf2_'):
            # Hasher le mot de passe seulement si ce n'est pas déjà fait
            self.mot_de_passe = make_password(self.mot_de_passe)
        super().save(*args, **kwargs)
    
    def generer_code_unique(self):
        """Génère un code unique pour le lycée"""
        while True:
            code = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(10))
            if not Ecole.objects.filter(code_unique=code).exists():
                return code
    
    def verifier_mot_de_passe(self, mot_de_passe):
        """Vérifie si le mot de passe fourni est correct"""
        return check_password(mot_de_passe, self.mot_de_passe)
    
    def changer_mot_de_passe(self, nouveau_mot_de_passe):
        """Change le mot de passe du lycée"""
        self.mot_de_passe = make_password(nouveau_mot_de_passe)
        self.save()
    
    @property
    def nombre_eleves(self):
        """Retourne le nombre d'élèves inscrits"""
        return self.eleves.count()
    
    @property
    def nombre_eleves_valides(self):
        """Retourne le nombre d'élèves validés"""
        return self.eleves.filter(statut_validation='valide').count()
    
    @property
    def peut_inscrire_premiere(self):
        """Vérifie si le lycée peut inscrire un élève de Première"""
        return self.eleves.filter(classe='Première').count() < 5
    
    @property
    def peut_inscrire_terminale(self):
        """Vérifie si le lycée peut inscrire un élève de Terminale"""
        return self.eleves.filter(classe='Terminale').count() < 5
