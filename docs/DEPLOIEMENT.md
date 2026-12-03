# Déployer la version « rôles, éditions et sécurité » sur PythonAnywhere

Cette version modifie la structure de la base. Suivez les étapes **dans l'ordre**, dans une console Bash PythonAnywhere.

Remplacez `<projet>` par le dossier du projet, celui qui contient `manage.py`, et `<venv>` par le chemin de votre environnement virtuel.

## 1. Sauvegarder la base AVANT tout

```bash
cd <projet>
mysqldump --single-transaction --no-tablespaces -h <hote_mysql> -u <utilisateur> -p '<nom_base>' | gzip > ~/sauvegarde-avant-maj.sql.gz
```

Le mot de passe MySQL est demandé. Vérifiez que le fichier n'est pas vide :

```bash
ls -lh ~/sauvegarde-avant-maj.sql.gz
```

## 2. Récupérer le code

```bash
git status            # doit être propre : aucune modification locale
git pull
<venv>/bin/pip install -r requirements.txt
```

## 3. Vérifier, puis migrer

```bash
<venv>/bin/python manage.py showmigrations grading schools students accounts
```

`grading 0002` doit être coché `[X]`. Ensuite :

```bash
<venv>/bin/python manage.py migrate
```

La migration :
- crée les éditions manquantes ;
- crée un compte de connexion par lycée en reprenant son mot de passe actuel, donc **les lycées se connectent comme avant** ;
- inscrit chaque lycée à son édition ;
- place les comptes « staff » dans le groupe Organisation.

**En cas d'erreur pendant `migrate`**, ne relancez pas à l'aveugle. Copiez le message d'erreur et restaurez la sauvegarde si besoin :

```bash
gunzip < ~/sauvegarde-avant-maj.sql.gz | mysql -h <hote_mysql> -u <utilisateur> -p '<nom_base>'
```

## 4. Fichiers statiques et redémarrage

```bash
<venv>/bin/python manage.py collectstatic --noinput
<venv>/bin/python manage.py check --deploy
```

Ensuite, dans l'onglet **Web** :
- *Static files* : ajoutez `/media/` → `<projet>/media` s'il n'existe pas encore ;
- vérifiez que **Force HTTPS** est activé (nécessaire pour HSTS) ;
- cliquez sur **Reload**.

## 5. Renouveler les secrets (exposés auparavant)

1. Onglet **Databases** : changez le mot de passe MySQL.
2. Générez une nouvelle clé secrète :
   ```bash
   <venv>/bin/python -c "import secrets; print(secrets.token_urlsafe(50))"
   ```
3. Dans `<projet>/.env`, mettez à jour `DJANGO_SECRET_KEY` et le mot de passe dans `DATABASE_URL`.
4. Cliquez sur **Reload**. Changer la clé secrète déconnecte tous les utilisateurs : c'est normal.

## 6. E-mails (« Mot de passe oublié »)

Sans configuration, les e-mails sont seulement écrits dans le journal du serveur. Pour les envoyer vraiment, ajoutez dans `.env` (exemple Gmail, avec un « mot de passe d'application ») :

```
EMAIL_URL=smtp+tls://adresse%40gmail.com:mot-de-passe-application@smtp.gmail.com:587
DEFAULT_FROM_EMAIL=Olympiades ENSAE <adresse@gmail.com>
DJANGO_ADMINS=Organisation:adresse@gmail.com
```

## 7. Tâches planifiées (onglet Tasks)

| Fréquence | Commande |
|-----------|----------|
| Chaque jour | `cd <projet> && <venv>/bin/python manage.py sauvegarder_base` |
| Une fois par an | `cd <projet> && <venv>/bin/python manage.py anonymiser_donnees --appliquer` |

Les sauvegardes sont écrites dans `<projet>/backups/` et conservées 30 jours. Téléchargez-en une de temps en temps hors du serveur.

## 8. Après la mise en ligne

- Dans **Administration › Équipe**, vérifiez les rôles. Ajoutez des validateurs si besoin.
- À l'ouverture d'une nouvelle édition, utilisez **Éditions › Reconduire les lycées**. Un lycée ne peut inscrire des élèves que s'il est inscrit à l'édition active.
- Ne lancez jamais `seed_demo` en production. La commande refuse de toute façon si `DEBUG` est désactivé.
