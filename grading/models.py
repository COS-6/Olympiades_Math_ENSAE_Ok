from datetime import datetime

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction

from accounts.models import Correcteur
from students.models import Eleve


def fk_edition(related_name, verbose_name="Édition", db_column='annee'):
    """Clé étrangère vers l'édition, stockée sous forme de numéro d'année.

    La colonne garde son nom et son type (entier) : seule une contrainte
    d'intégrité est ajoutée. Filtrer par ``annee=2026`` reste possible.
    """
    return models.ForeignKey(
        'grading.Annee', to_field='annee', db_column=db_column,
        on_delete=models.PROTECT, related_name=related_name, verbose_name=verbose_name,
    )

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
    # Copies de l'élève, recalculées à chaque enregistrement (voir save()).
    classe = models.CharField(max_length=20, choices=CLASSE_CHOICES, editable=False, verbose_name="Classe")
    annee = fk_edition('notes')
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
        # La classe et l'édition viennent toujours de l'élève : elles ne
        # peuvent pas diverger de sa fiche.
        self.classe = self.eleve.classe
        self.annee_id = self.eleve.annee_participation_id
        super().save(*args, **kwargs)

    @classmethod
    def calculer_rang(cls, classe, annee):
        """Recalcule les rangs d'un niveau pour une édition.

        Les ex-aequo partagent le même rang (15, 15, 14 → 1, 1, 3).
        """
        annee = getattr(annee, 'annee', annee)
        with transaction.atomic():
            notes = list(cls.objects.select_for_update()
                         .filter(classe=classe, annee=annee).order_by('-note', 'pk'))
            rang, precedente = 0, None
            for position, n in enumerate(notes, start=1):
                if n.note != precedente:
                    rang, precedente = position, n.note
                n.rang_niveau = rang
            cls.objects.bulk_update(notes, ['rang_niveau'])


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
    annee = fk_edition('assignations')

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

        annee = getattr(annee, 'annee', annee)
        correcteurs = list(Correcteur.objects.filter(user__is_active=True))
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
                    annee_id=annee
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
    """Une édition du concours (une par année)."""

    annee = models.IntegerField(unique=True, verbose_name="Année")
    date_debut = models.DateField(verbose_name="Date de début")
    date_fin = models.DateField(verbose_name="Date de fin")
    active = models.BooleanField(default=False, verbose_name="Active")
    quota_par_niveau = models.PositiveSmallIntegerField(
        default=5, verbose_name="Élèves maximum par niveau",
        help_text="Nombre maximum d'élèves qu'un lycée peut présenter en Première, et autant en Terminale.",
    )

    class Meta:
        verbose_name = "Édition"
        verbose_name_plural = "Éditions"
        db_table = 'gestion_annee'  # table existante en production
        ordering = ['-annee']

    def __str__(self):
        return str(self.annee)

    def save(self, *args, **kwargs):
        # Une seule édition active à la fois. MySQL ne gère pas les index
        # uniques conditionnels : la règle est appliquée ici, sous verrou.
        with transaction.atomic():
            if self.active:
                Annee.objects.select_for_update().exclude(pk=self.pk).filter(active=True).update(active=False)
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