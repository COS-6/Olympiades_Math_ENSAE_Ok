"""Retire l'année et le mot de passe stockés sur le lycée.

Ils sont remplacés par les participations et par le compte de connexion
(migration précédente).
"""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('schools', '0002_comptes_et_participations'),
    ]

    operations = [
        migrations.RemoveField(model_name='ecole', name='annee_participation'),
        migrations.RemoveField(model_name='ecole', name='mot_de_passe'),
    ]
