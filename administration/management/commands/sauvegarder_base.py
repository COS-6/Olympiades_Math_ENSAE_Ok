"""
Sauvegarde de la base de données et des fichiers téléversés.

    python manage.py sauvegarder_base [--dossier backups] [--jours 30]

- MySQL : ``mysqldump`` (transaction cohérente, sans verrouiller le site),
  compressé en .sql.gz. Le mot de passe est passé par variable
  d'environnement, jamais en argument de ligne de commande.
- SQLite : copie cohérente via l'API de sauvegarde de SQLite.
- Fichiers téléversés (media/) : archive .tar.gz.

Les sauvegardes de plus de ``--jours`` jours sont supprimées.

À planifier chaque nuit (PythonAnywhere › Tasks), par exemple :
    cd ~/olympiades_ensae && ~/.virtualenvs/<venv>/bin/python manage.py sauvegarder_base
"""
import gzip
import os
import shutil
import sqlite3
import subprocess
import tarfile
import time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone


class Command(BaseCommand):
    help = "Sauvegarde la base de données et les fichiers téléversés, puis supprime les anciennes sauvegardes."

    def add_arguments(self, parser):
        parser.add_argument('--dossier', default=str(settings.BASE_DIR / 'backups'),
                            help="Dossier de destination (défaut : backups/ du projet).")
        parser.add_argument('--jours', type=int, default=30,
                            help="Durée de conservation des sauvegardes, en jours (défaut : 30).")
        parser.add_argument('--sans-media', action='store_true', help="Ne pas archiver le dossier media/.")

    def handle(self, *args, dossier, jours, sans_media, **options):
        dossier = Path(dossier)
        dossier.mkdir(parents=True, exist_ok=True)
        horodatage = timezone.localtime().strftime('%Y%m%d-%H%M%S')

        moteur = connection.vendor
        if moteur == 'mysql':
            fichier = self._mysql(dossier / f'base-{horodatage}.sql.gz')
        elif moteur == 'sqlite':
            fichier = self._sqlite(dossier / f'base-{horodatage}.sqlite3')
        else:
            raise CommandError(f"Moteur de base non pris en charge : {moteur}")
        self.stdout.write(self.style.SUCCESS(f"Base sauvegardée : {fichier} ({self._taille(fichier)})"))

        media = Path(settings.MEDIA_ROOT)
        if not sans_media and media.is_dir() and any(media.iterdir()):
            archive = dossier / f'media-{horodatage}.tar.gz'
            with tarfile.open(archive, 'w:gz') as tar:
                tar.add(media, arcname='media')
            self.stdout.write(self.style.SUCCESS(f"Fichiers sauvegardés : {archive} ({self._taille(archive)})"))

        limite = time.time() - jours * 86400
        supprimes = 0
        for ancien in dossier.glob('*'):
            if ancien.is_file() and ancien.name.startswith(('base-', 'media-')) and ancien.stat().st_mtime < limite:
                ancien.unlink()
                supprimes += 1
        if supprimes:
            self.stdout.write(f"{supprimes} sauvegarde(s) de plus de {jours} jours supprimée(s).")

    def _mysql(self, destination):
        db = settings.DATABASES['default']
        if not shutil.which('mysqldump'):
            raise CommandError("mysqldump est introuvable sur ce serveur.")
        commande = ['mysqldump', '--single-transaction', '--quick', '--no-tablespaces',
                    '--routines', '--default-character-set=utf8mb4',
                    '-h', db.get('HOST') or 'localhost', '-u', db['USER']]
        if db.get('PORT'):
            commande += ['-P', str(db['PORT'])]
        commande.append(db['NAME'])
        env = {**os.environ, 'MYSQL_PWD': db.get('PASSWORD') or ''}
        temporaire = destination.with_suffix('.part')
        try:
            with gzip.open(temporaire, 'wb') as sortie:
                processus = subprocess.Popen(commande, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
                shutil.copyfileobj(processus.stdout, sortie)
                _, erreurs = processus.communicate()
            if processus.returncode != 0:
                raise CommandError("mysqldump a échoué : " + erreurs.decode(errors='replace').strip())
            temporaire.rename(destination)
        finally:
            if temporaire.exists():
                temporaire.unlink()
        return destination

    def _sqlite(self, destination):
        source = sqlite3.connect(settings.DATABASES['default']['NAME'])
        cible = sqlite3.connect(destination)
        try:
            source.backup(cible)
        finally:
            cible.close()
            source.close()
        return destination

    @staticmethod
    def _taille(fichier):
        octets = fichier.stat().st_size
        for unite in ('o', 'Ko', 'Mo', 'Go'):
            if octets < 1024:
                return f"{octets:.0f} {unite}"
            octets /= 1024
        return f"{octets:.1f} To"
