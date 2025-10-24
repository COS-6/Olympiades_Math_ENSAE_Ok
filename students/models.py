from django.db import models
from django.core.exceptions import ValidationError
from schools.models import Ecole

class Eleve(models.Model):
    """Modèle représentant un élève candidat aux Olympiades"""
    
    CLASSE_CHOICES = [
        ('Première', 'Première'),
        ('Terminale', 'Terminale'),
    ]
    
    SERIE_CHOICES = [
        ('S1', 'S1'),
        ('S2', 'S2'),
    ]
    
    STATUT_CHOICES = [
        ('en_attente', 'En attente'),
        ('valide', 'Validé'),
        ('rejete', 'Rejeté'),
    ]
    
    code_eleve = models.CharField(max_length=20, unique=True, editable=False, verbose_name="Code élève")
    nom = models.CharField(max_length=100, verbose_name="Nom")
    prenom = models.CharField(max_length=100, verbose_name="Prénom")
    date_naissance = models.DateField(verbose_name="Date de naissance")
    lieu_naissance = models.CharField(max_length=100, verbose_name="Lieu de naissance")
    classe = models.CharField(max_length=20, choices=CLASSE_CHOICES, verbose_name="Classe")
    serie = models.CharField(max_length=2, choices=SERIE_CHOICES, verbose_name="Série")
    telephone = models.CharField(max_length=20, verbose_name="Téléphone")
    email = models.EmailField(verbose_name="Email")
    ecole = models.ForeignKey(Ecole, on_delete=models.CASCADE, related_name='eleves', verbose_name="École")
    annee_participation = models.IntegerField(verbose_name="Année de participation")
    statut_validation = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_attente', verbose_name="Statut de validation")
    date_inscription = models.DateTimeField(auto_now_add=True, verbose_name="Date d'inscription")
    date_validation = models.DateTimeField(null=True, blank=True, verbose_name="Date de validation")
    
    class Meta:
        verbose_name = "Élève"
        verbose_name_plural = "Élèves"
        ordering = ['nom', 'prenom']
        unique_together = ['email', 'annee_participation']
    
    def __str__(self):
        return f"{self.prenom} {self.nom} - {self.classe} {self.serie}"
    
    def save(self, *args, **kwargs):
        if not self.code_eleve:
            self.code_eleve = self.generer_code_eleve()
        super().save(*args, **kwargs)
    
    def generer_code_eleve(self):
        """Génère un code unique pour l'élève"""
        dernier_eleve = Eleve.objects.order_by('-id').first()
        if dernier_eleve and dernier_eleve.code_eleve.startswith('OLYM-'):
            dernier_numero = int(dernier_eleve.code_eleve.split('-')[1])
            nouveau_numero = dernier_numero + 1
        else:
            nouveau_numero = 1
        return f"OLYM-{nouveau_numero:04d}"
    
    def clean(self):
        """Validation personnalisée"""
        # Vérifier que le lycée n'a pas dépassé la limite pour cette classe
        if self.classe == 'Première' and not self.ecole.peut_inscrire_premiere and not self.pk:
            raise ValidationError("Le lycée a atteint le maximum de 5 élèves pour la classe de Première.")
        if self.classe == 'Terminale' and not self.ecole.peut_inscrire_terminale and not self.pk:
            raise ValidationError("Le lycée a atteint le maximum de 5 élèves pour la classe de Terminale.")
    
    @property
    def nom_complet(self):
        """Retourne le nom complet de l'élève"""
        return f"{self.prenom} {self.nom}"
    
    @property
    def peut_etre_modifie(self):
        """Vérifie si l'élève peut être modifié"""
        return self.statut_validation == 'en_attente'
