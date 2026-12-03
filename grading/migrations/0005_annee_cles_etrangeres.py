"""Les années des notes et des assignations deviennent des clés étrangères.

Les colonnes gardent leur nom et leur type (numéro d'année) : seule une
contrainte d'intégrité vers la table des éditions est ajoutée.
"""
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('grading', '0004_editions'),
    ]

    operations = [
        migrations.AlterField(
            model_name='assignationcorrecteur',
            name='annee',
            field=models.ForeignKey(db_column='annee', on_delete=django.db.models.deletion.PROTECT,
                                    related_name='assignations', to='grading.annee', to_field='annee',
                                    verbose_name='Édition'),
        ),
        migrations.AlterField(
            model_name='note',
            name='annee',
            field=models.ForeignKey(db_column='annee', on_delete=django.db.models.deletion.PROTECT,
                                    related_name='notes', to='grading.annee', to_field='annee',
                                    verbose_name='Édition'),
        ),
        migrations.AlterField(
            model_name='note',
            name='classe',
            field=models.CharField(choices=[('Première', 'Première'), ('Terminale', 'Terminale')],
                                   editable=False, max_length=20, verbose_name='Classe'),
        ),
    ]
