"""Comptes de connexion des lycées et participations par édition.

- Chaque lycée reçoit un compte Django (identifiant = code d'accès). Son mot
  de passe actuel est repris tel quel (même format de hachage) : les lycées
  se connectent comme avant.
- L'année de participation du lycée devient une ligne de Participation.
"""
import django.db.models.deletion
from django.conf import settings
from django.contrib.auth.hashers import identify_hasher, make_password
from django.db import migrations, models


def _hache(valeur):
    try:
        identify_hasher(valeur)
        return valeur
    except ValueError:  # mot de passe stocké en clair (ancienne saisie)
        return make_password(valeur) if valeur else make_password(None)


def creer_comptes_et_participations(apps, schema_editor):
    Ecole = apps.get_model('schools', 'Ecole')
    Participation = apps.get_model('schools', 'Participation')
    User = apps.get_model('auth', 'User')
    Group = apps.get_model('auth', 'Group')
    lycee, _ = Group.objects.get_or_create(name='Lycée')

    for ecole in Ecole.objects.all():
        if ecole.annee_participation:
            Participation.objects.get_or_create(ecole=ecole, annee_id=ecole.annee_participation)
        if ecole.user_id:
            continue
        username = ecole.code_unique
        if User.objects.filter(username=username).exists():
            username = f"lycee-{ecole.code_unique}"
        user = User.objects.create(
            username=username, email=ecole.email, first_name=ecole.nom[:150],
            password=_hache(ecole.mot_de_passe), is_active=(ecole.statut == 'actif'),
        )
        user.groups.add(lycee)
        ecole.user = user
        ecole.save(update_fields=['user'])


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('schools', '0001_initial'),
        ('grading', '0004_editions'),
        ('accounts', '0002_roles_et_echecs_connexion'),
    ]

    operations = [
        migrations.AddField(
            model_name='ecole',
            name='user',
            field=models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                       related_name='ecole', to=settings.AUTH_USER_MODEL,
                                       verbose_name='Compte de connexion'),
        ),
        migrations.CreateModel(
            name='Participation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('date_inscription', models.DateTimeField(auto_now_add=True, verbose_name='Inscrit le')),
                ('annee', models.ForeignKey(db_column='annee', on_delete=django.db.models.deletion.PROTECT,
                                            related_name='participations', to='grading.annee', to_field='annee',
                                            verbose_name='Édition')),
                ('ecole', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,
                                            related_name='participations', to='schools.ecole', verbose_name='Lycée')),
            ],
            options={
                'verbose_name': 'Participation',
                'verbose_name_plural': 'Participations',
                'ordering': ['-annee', 'ecole__nom'],
            },
        ),
        migrations.AddConstraint(
            model_name='participation',
            constraint=models.UniqueConstraint(fields=('ecole', 'annee'), name='participation_unique_par_edition'),
        ),
        migrations.RunPython(creer_comptes_et_participations, migrations.RunPython.noop),
    ]
