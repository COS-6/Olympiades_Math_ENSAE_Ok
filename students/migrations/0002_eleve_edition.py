"""L'année de participation d'un élève devient une clé étrangère vers l'édition.

La colonne garde son nom et son type (numéro d'année).
"""
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('students', '0001_initial'),
        ('grading', '0004_editions'),
    ]

    operations = [
        migrations.AlterField(
            model_name='eleve',
            name='annee_participation',
            field=models.ForeignKey(db_column='annee_participation', on_delete=django.db.models.deletion.PROTECT,
                                    related_name='eleves', to='grading.annee', to_field='annee',
                                    verbose_name='Édition'),
        ),
    ]
