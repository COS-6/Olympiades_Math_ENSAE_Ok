import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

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
    annee_participation = models.ForeignKey(
        'grading.Annee', to_field='annee', db_column='annee_participation',
        on_delete=models.PROTECT, related_name='eleves', verbose_name="Édition",
    )
    statut_validation = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_attente', verbose_name="Statut de validation")
    date_inscription = models.DateTimeField(auto_now_add=True, verbose_name="Date d'inscription")
    date_validation = models.DateTimeField(null=True, blank=True, verbose_name="Date de décision")
    valide_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='decisions_candidatures', verbose_name="Décision prise par",
    )
    motif_rejet = models.CharField(max_length=300, blank=True, verbose_name="Motif du rejet",
                                   help_text="Visible par le lycée.")
    
    class Meta:
        verbose_name = "Élève"
        verbose_name_plural = "Élèves"
        ordering = ['nom', 'prenom']
        unique_together = ['email', 'annee_participation']
    
    def __str__(self):
        return f"{self.prenom} {self.nom} - {self.classe} {self.serie}"
    
    def save(self, *args, **kwargs):
        if self.code_eleve:
            return super().save(*args, **kwargs)
        # Le code est dérivé de l'identifiant : deux inscriptions simultanées
        # ne peuvent pas obtenir le même. Un code provisoire unique sert le
        # temps d'obtenir l'identifiant.
        with transaction.atomic():
            self.code_eleve = f"TMP-{uuid.uuid4().hex[:16]}"
            super().save(*args, **kwargs)
            self.code_eleve = f"OLYM-{self.annee_participation_id % 100:02d}-{self.pk:04d}"
            super().save(update_fields=['code_eleve'])

    def clean(self):
        """Quota par niveau et par édition (contrôle d'affichage).

        Le contrôle définitif, protégé contre les inscriptions simultanées,
        est fait par ``inscrire()``.
        """
        if self.pk or not self.ecole_id or not self.annee_participation_id or not self.classe:
            return
        places = self.ecole.places_restantes(self.classe, self.annee_participation)
        if places <= 0:
            raise ValidationError(
                f"Le lycée a atteint le maximum de {self.annee_participation.quota_par_niveau} "
                f"élèves en {self.classe} pour l'édition {self.annee_participation_id}.")

    def inscrire(self):
        """Valide et enregistre un nouvel élève en respectant le quota.

        La ligne du lycée est verrouillée pendant le contrôle : deux
        inscriptions simultanées ne peuvent pas dépasser le quota.
        """
        with transaction.atomic():
            Ecole.objects.select_for_update().get(pk=self.ecole_id)
            self.full_clean()
            self.save()

    @property
    def nom_complet(self):
        """Retourne le nom complet de l'élève"""
        return f"{self.prenom} {self.nom}"
    
    def decider(self, statut, user, motif=''):
        """Valide, rejette ou remet en attente la candidature, en gardant la trace de l'auteur."""
        self.statut_validation = statut
        attente = statut == 'en_attente'
        self.date_validation = None if attente else timezone.now()
        self.valide_par = None if attente else user
        self.motif_rejet = (motif or '').strip()[:300] if statut == 'rejete' else ''
        self.save(update_fields=['statut_validation', 'date_validation', 'valide_par', 'motif_rejet'])

    @property
    def peut_etre_modifie(self):
        """Vérifie si l'élève peut être modifié"""
        return self.statut_validation == 'en_attente'
