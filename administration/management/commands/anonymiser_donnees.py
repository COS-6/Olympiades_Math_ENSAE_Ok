"""
Anonymise les données nominatives des candidats des éditions anciennes.

    python manage.py anonymiser_donnees             # simulation : affiche ce qui serait fait
    python manage.py anonymiser_donnees --appliquer # applique l'anonymisation

Sont concernées les éditions terminées depuis plus de
DUREE_CONSERVATION_ANNEES ans (réglage, 3 par défaut). Pour chaque candidat,
le nom, le prénom, la date et le lieu de naissance, le téléphone et l'e-mail
sont effacés. Le code candidat, le niveau, le lycée, le statut et la note
sont conservés pour les statistiques. L'opération est irréversible.

À planifier une fois par an, après une sauvegarde.
"""
from datetime import date

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from grading.models import Annee
from students.models import Eleve

NOM_ANONYME = 'ANONYME'


class Command(BaseCommand):
    help = "Anonymise les candidats des éditions plus anciennes que la durée de conservation."

    def add_arguments(self, parser):
        parser.add_argument('--appliquer', action='store_true',
                            help="Applique réellement l'anonymisation (sinon : simulation).")
        parser.add_argument('--annees', type=int, default=settings.DUREE_CONSERVATION_ANNEES,
                            help="Durée de conservation en années (défaut : réglage DUREE_CONSERVATION_ANNEES).")

    def handle(self, *args, appliquer, annees, **options):
        aujourdhui = timezone.localdate()
        limite = date(aujourdhui.year - annees, aujourdhui.month, min(aujourdhui.day, 28))
        editions = list(Annee.objects.filter(date_fin__lt=limite, active=False).values_list('annee', flat=True))
        if not editions:
            self.stdout.write(f"Aucune édition terminée avant le {limite:%d/%m/%Y} : rien à faire.")
            return

        eleves = Eleve.objects.filter(annee_participation__in=editions).exclude(nom=NOM_ANONYME)
        nombre = eleves.count()
        self.stdout.write(f"Éditions concernées : {', '.join(map(str, sorted(editions)))} — "
                          f"{nombre} candidat(s) à anonymiser.")
        if not appliquer:
            self.stdout.write(self.style.WARNING("Simulation : rien n'a été modifié. Relancer avec --appliquer."))
            return

        with transaction.atomic():
            for eleve in eleves.select_for_update().only('pk', 'code_eleve', 'annee_participation'):
                Eleve.objects.filter(pk=eleve.pk).update(
                    nom=NOM_ANONYME,
                    prenom=eleve.code_eleve,
                    date_naissance=date(eleve.annee_participation_id, 1, 1),
                    lieu_naissance='',
                    telephone='',
                    email=f'{eleve.code_eleve.lower()}@anonyme.invalid',
                )
        self.stdout.write(self.style.SUCCESS(f"{nombre} candidat(s) anonymisé(s)."))
