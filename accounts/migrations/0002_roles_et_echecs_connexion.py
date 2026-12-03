"""Rôles portés par les groupes Django et journal des échecs de connexion.

- Crée les groupes Organisation, Validateur, Correcteur et Lycée.
- Les comptes « staff » existants rejoignent Organisation, les correcteurs
  rejoignent Correcteur.
- Supprime le modèle Profile, qui n'était utilisé nulle part.
"""
from django.db import migrations, models

GROUPES = ['Organisation', 'Validateur', 'Correcteur', 'Lycée']


def creer_groupes(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    User = apps.get_model('auth', 'User')
    Correcteur = apps.get_model('accounts', 'Correcteur')
    groupes = {nom: Group.objects.get_or_create(name=nom)[0] for nom in GROUPES}
    for user in User.objects.filter(is_staff=True):
        user.groups.add(groupes['Organisation'])
    for correcteur in Correcteur.objects.select_related('user'):
        correcteur.user.groups.add(groupes['Correcteur'])


class Migration(migrations.Migration):

    dependencies = [
        ('auth', '0012_alter_user_first_name_max_length'),
        ('accounts', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='EchecConnexion',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('identifiant', models.CharField(db_index=True, max_length=150)),
                ('adresse_ip', models.GenericIPAddressField(blank=True, db_index=True, null=True)),
                ('date', models.DateTimeField(auto_now_add=True, db_index=True)),
            ],
            options={
                'verbose_name': 'Échec de connexion',
                'verbose_name_plural': 'Échecs de connexion',
                'ordering': ['-date'],
            },
        ),
        migrations.RunPython(creer_groupes, migrations.RunPython.noop),
        migrations.DeleteModel(name='Profile'),
    ]
