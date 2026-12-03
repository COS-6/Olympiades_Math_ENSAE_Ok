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


class EchecConnexion(models.Model):
    """Tentative de connexion échouée, pour bloquer les attaques par force brute."""

    identifiant = models.CharField(max_length=150, db_index=True)
    adresse_ip = models.GenericIPAddressField(null=True, blank=True, db_index=True)
    date = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "Échec de connexion"
        verbose_name_plural = "Échecs de connexion"
        ordering = ['-date']

    def __str__(self):
        return f"{self.identifiant} ({self.adresse_ip}) — {self.date:%d/%m/%Y %H:%M}"
