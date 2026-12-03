"""Éditions : quota paramétrable et création des éditions manquantes.

Avant que les années deviennent des clés étrangères (migration suivante),
chaque année utilisée par un lycée, un élève, une note ou une assignation
doit exister dans la table des éditions. Les éditions manquantes sont créées
inactives, du 1er janvier au 31 décembre.
"""
from datetime import date

from django.db import migrations, models


def creer_editions_manquantes(apps, schema_editor):
    Annee = apps.get_model('grading', 'Annee')
    annees = set()
    for app, modele, champ in [('schools', 'Ecole', 'annee_participation'),
                               ('students', 'Eleve', 'annee_participation'),
                               ('grading', 'Note', 'annee'),
                               ('grading', 'AssignationCorrecteur', 'annee')]:
        Model = apps.get_model(app, modele)
        annees.update(Model.objects.order_by().values_list(champ, flat=True).distinct())
    existantes = set(Annee.objects.values_list('annee', flat=True))
    for a in sorted(x for x in annees if x is not None and x not in existantes):
        Annee.objects.create(annee=a, date_debut=date(a, 1, 1), date_fin=date(a, 12, 31), active=False)


class Migration(migrations.Migration):

    dependencies = [
        ('grading', '0003_annee_et_assignations'),
        ('schools', '0001_initial'),
        ('students', '0001_initial'),
    ]

    operations = [
        migrations.AlterModelOptions(
            name='annee',
            options={'ordering': ['-annee'], 'verbose_name': 'Édition', 'verbose_name_plural': 'Éditions'},
        ),
        migrations.AddField(
            model_name='annee',
            name='quota_par_niveau',
            field=models.PositiveSmallIntegerField(
                default=5, verbose_name='Élèves maximum par niveau',
                help_text="Nombre maximum d'élèves qu'un lycée peut présenter en Première, et autant en Terminale."),
        ),
        migrations.RunPython(creer_editions_manquantes, migrations.RunPython.noop),
    ]
