from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from students.models import Eleve
from accounts.models import Correcteur
from datetime import datetime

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


class AssignationCorrecteur(models.Model):
    """Modèle représentant l'assignation d'un élève à un correcteur"""

    eleve = models.ForeignKey(
        Eleve,
        on_delete=models.CASCADE,
        related_name='assignations',
        verbose_name="Élève",
        db_column='eleve_id'
    )
    correcteur = models.ForeignKey(
        Correcteur,
        on_delete=models.CASCADE,
        related_name='assignations',
        verbose_name="Correcteur",
        db_column='correcteur_id'
    )
    date_assignation = models.DateTimeField(auto_now_add=True, verbose_name="Date d'assignation")
    annee = models.IntegerField(verbose_name="Année")

    class Meta:
        verbose_name = "Assignation Correcteur"
        verbose_name_plural = "Assignations Correcteurs"
        db_table = 'grading_assignationcorrecteur'
        unique_together = ['eleve', 'correcteur', 'annee']
        ordering = ['correcteur', 'eleve__classe', 'eleve__nom']

    def __str__(self):
        return f"{self.eleve.nom} {self.eleve.prenom} → {self.correcteur.nom} {self.correcteur.prenom}"

    @classmethod
    def distribuer_eleves(cls, annee, classe=None):
        """Distribue équitablement les élèves validés aux correcteurs."""
        from django.db import transaction

        correcteurs = list(Correcteur.objects.all())
        if not correcteurs:
            return {'success': False, 'message': 'Aucun correcteur disponible'}

        # Élèves validés non encore assignés pour cette année
        eleves_query = Eleve.objects.filter(
            statut_validation='valide',
            annee_participation=annee
        ).exclude(
            assignations__annee=annee
        )

        if classe:
            eleves_query = eleves_query.filter(classe=classe)

        eleves = list(eleves_query.order_by('classe', 'serie', 'nom'))

        if not eleves:
            return {'success': False, 'message': 'Aucun élève à assigner'}

        nb_correcteurs = len(correcteurs)
        assignations_creees = 0

        with transaction.atomic():
            for i, eleve in enumerate(eleves):
                correcteur = correcteurs[i % nb_correcteurs]
                cls.objects.create(
                    eleve=eleve,
                    correcteur=correcteur,
                    annee=annee
                )
                assignations_creees += 1

        # Statistiques de distribution
        stats = {}
        for correcteur in correcteurs:
            count = cls.objects.filter(correcteur=correcteur, annee=annee).count()
            stats[f"{correcteur.prenom} {correcteur.nom}"] = count

        return {
            'success': True,
            'message': f'{assignations_creees} élève(s) assigné(s)',
            'total_assignes': assignations_creees,
            'distribution': stats
        }

    @classmethod
    def redistribuer_tous(cls, annee):
        """Supprime toutes les assignations et redistribue équitablement"""
        from django.db import transaction

        with transaction.atomic():
            cls.objects.filter(annee=annee).delete()
            return cls.distribuer_eleves(annee)

    @classmethod
    def get_statistiques(cls, annee):
        """Retourne les statistiques d'assignation pour une année"""
        from django.db.models import Count, Q

        correcteurs = Correcteur.objects.annotate(
            total_assignes=Count('assignations', filter=Q(assignations__annee=annee))
        )

        total_eleves_valides = Eleve.objects.filter(
            statut_validation='valide',
            annee_participation=annee
        ).count()

        total_assignes = cls.objects.filter(annee=annee).count()
        total_non_assignes = total_eleves_valides - total_assignes

        return {
            'correcteurs': correcteurs,
            'total_eleves_valides': total_eleves_valides,
            'total_assignes': total_assignes,
            'total_non_assignes': total_non_assignes,
        }

class Annee(models.Model):
    """Modèle pour gérer les années de participation"""

    annee = models.IntegerField(unique=True, verbose_name="Année")
    date_debut = models.DateField(verbose_name="Date de début")
    date_fin = models.DateField(verbose_name="Date de fin")
    active = models.BooleanField(default=False, verbose_name="Active")

    class Meta:
        verbose_name = "Année"
        verbose_name_plural = "Années"
        db_table = 'gestion_annee'  # Utilise votre table existante
        ordering = ['-annee']

    def __str__(self):
        status = "✓ Active" if self.active else ""
        return f"{self.annee} {status}"

    def save(self, *args, **kwargs):
        # Si cette année est activée, désactiver les autres
        if self.active:
            Annee.objects.exclude(pk=self.pk).update(active=False)
        super().save(*args, **kwargs)

    @classmethod
    def get_annee_active(cls):
        """Retourne l'année active ou l'année courante par défaut"""
        try:
            return cls.objects.get(active=True)
        except cls.DoesNotExist:
            return None

    @classmethod
    def get_annee_active_int(cls):
        """Retourne l'entier de l'année active ou l'année courante"""
        annee = cls.get_annee_active()
        if annee:
            return annee.annee
        return datetime.now().year