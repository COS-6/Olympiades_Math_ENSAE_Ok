from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from students.models import Eleve
from accounts.models import Correcteur

class Note(models.Model):
    """Modèle représentant une note attribuée à un élève"""
    
    CLASSE_CHOICES = [
        ('Première', 'Première'),
        ('Terminale', 'Terminale'),
    ]
    
    eleve = models.ForeignKey(Eleve, on_delete=models.CASCADE, related_name='notes', verbose_name="Élève")
    note = models.DecimalField(
        max_digits=5, 
        decimal_places=2, 
        validators=[MinValueValidator(0), MaxValueValidator(20)],
        verbose_name="Note"
    )
    rang_niveau = models.IntegerField(null=True, blank=True, verbose_name="Rang au niveau")
    correcteur = models.ForeignKey(Correcteur, on_delete=models.CASCADE, related_name='notes', verbose_name="Correcteur")
    classe = models.CharField(max_length=20, choices=CLASSE_CHOICES, verbose_name="Classe")
    annee = models.IntegerField(verbose_name="Année")
    date_saisie = models.DateTimeField(auto_now_add=True, verbose_name="Date de saisie")
    date_modification = models.DateTimeField(auto_now=True, verbose_name="Date de modification")
    commentaire = models.TextField(blank=True, verbose_name="Commentaire")
    
    class Meta:
        verbose_name = "Note"
        verbose_name_plural = "Notes"
        ordering = ['-note']
        unique_together = ['eleve', 'annee']
    
    def __str__(self):
        return f"{self.eleve.nom_complet} - {self.note}/20"
    
    def save(self, *args, **kwargs):
        # Copier la classe de l'élève si non définie
        if not self.classe:
            self.classe = self.eleve.classe
        # Copier l'année de participation si non définie
        if not self.annee:
            self.annee = self.eleve.annee_participation
        super().save(*args, **kwargs)
    
    @classmethod
    def calculer_rang(cls, classe, annee):
        """Calcule et met à jour les rangs pour une classe et une année données"""
        notes = cls.objects.filter(classe=classe, annee=annee).order_by('-note')
        for rang, note_obj in enumerate(notes, start=1):
            note_obj.rang_niveau = rang
            note_obj.save(update_fields=['rang_niveau'])
