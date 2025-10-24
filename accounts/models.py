from django.db import models
from django.contrib.auth.models import User

class Correcteur(models.Model):
    """Modèle représentant un correcteur"""
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='correcteur', verbose_name="Utilisateur")
    nom = models.CharField(max_length=100, verbose_name="Nom")
    prenom = models.CharField(max_length=100, verbose_name="Prénom")
    email = models.EmailField(unique=True, verbose_name="Email")
    telephone = models.CharField(max_length=20, verbose_name="Téléphone")
    specialite = models.CharField(max_length=100, verbose_name="Spécialité")
    date_creation = models.DateTimeField(auto_now_add=True, verbose_name="Date de création")
    
    class Meta:
        verbose_name = "Correcteur"
        verbose_name_plural = "Correcteurs"
        ordering = ['nom', 'prenom']
    
    def __str__(self):
        return f"{self.prenom} {self.nom} - {self.specialite}"
    
    @property
    def nom_complet(self):
        """Retourne le nom complet du correcteur"""
        return f"{self.prenom} {self.nom}"
    
    @property
    def nombre_notes(self):
        """Retourne le nombre de notes saisies par le correcteur"""
        return self.notes.count()


class Profile(models.Model):
    """Profil étendu pour les administrateurs"""
    
    ROLE_CHOICES = [
        ('admin', 'Administrateur'),
        ('super_admin', 'Super Administrateur'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='admin')
    telephone = models.CharField(max_length=20, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = "Profil"
        verbose_name_plural = "Profils"
    
    def __str__(self):
        return f"{self.user.get_full_name()} - {self.get_role_display()}"
