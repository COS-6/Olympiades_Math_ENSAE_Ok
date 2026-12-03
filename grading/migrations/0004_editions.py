"""Éditions : quota paramétrable et création des éditions manquantes.

Avant que les années deviennent des clés étrangères (migration suivante),
chaque année utilisée par un lycée, un élève, une note ou une assignation
doit exister dans la table des éditions. Les éditions manquantes sont créées
inactives, du 1er janvier au 31 décembre.

La migration peut être relancée après une interruption : MySQL ne sait pas
annuler un ajout de colonne, la colonne quota_par_niveau peut donc déjà
exister.
"""
from datetime import date

from django.db import migrations, models


SOURCES = [('schools', 'Ecole', 'annee_participation'),
           ('students', 'Eleve', 'annee_participation'),
           ('grading', 'Note', 'annee'),
           ('grading', 'AssignationCorrecteur', 'annee')]


class AddFieldSiAbsent(migrations.AddField):
    """AddField qui n'ajoute pas la colonne si elle existe déjà."""

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        model = to_state.apps.get_model(app_label, self.model_name)
        with schema_editor.connection.cursor() as cursor:
            colonnes = [c.name for c in schema_editor.connection.introspection.get_table_description(
                cursor, model._meta.db_table)]
        if model._meta.get_field(self.name).column not in colonnes:
            super().database_forwards(app_label, schema_editor, from_state, to_state)


def creer_editions_manquantes(apps, schema_editor):
    Annee = apps.get_model('grading', 'Annee')
    annees, invalides = set(), []
    for app, modele, champ in SOURCES:
        Model = apps.get_model(app, modele)
        for pk, valeur in Model.objects.order_by().values_list('pk', champ):
            if valeur is None:
                continue
            if not 1900 <= valeur <= 2200:
                invalides.append(f"{Model._meta.db_table} id={pk} : {champ}={valeur}")
            annees.add(valeur)
    if invalides:
        raise RuntimeError(
            "Années invalides à corriger avant de relancer migrate :\n  " + "\n  ".join(invalides))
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
        AddFieldSiAbsent(
            model_name='annee',
            name='quota_par_niveau',
            field=models.PositiveSmallIntegerField(
                default=5, verbose_name='Élèves maximum par niveau',
                help_text="Nombre maximum d'élèves qu'un lycée peut présenter en Première, et autant en Terminale."),
        ),
        migrations.RunPython(creer_editions_manquantes, migrations.RunPython.noop),
    ]
