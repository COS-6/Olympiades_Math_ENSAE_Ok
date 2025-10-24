# Application Django - Olympiades Mathématiques ENSAE

## Description

Application web de gestion des Olympiades Nationales de Mathématiques de l'ENSAE développée avec Django 4.2.

## Fonctionnalités

- ✅ Gestion des lycées participants
- ✅ Inscription et validation des élèves candidats
- ✅ Saisie et suivi des notes par les correcteurs
- ✅ Administration complète du système
- ✅ Dashboard dynamique avec visualisations statistiques
- ✅ Interface responsive (Bootstrap 5)
- ✅ Authentification et autorisation par rôles
- ✅ Export PDF et Excel des résultats

## Prérequis

- Python 3.10 ou supérieur
- pip (gestionnaire de paquets Python)
- Git

## Installation en local

### 1. Cloner le projet

```bash
git clone <votre-repo>
cd olympiades_ensae
```

### 2. Créer un environnement virtuel

**Windows:**
```bash
python -m venv venv
venv\Scripts\activate
```

**Linux/Mac:**
```bash
python -m venv venv
source venv/bin/activate
```

### 3. Installer les dépendances

```bash
pip install -r requirements.txt
```

### 4. Configurer la base de données

```bash
python manage.py makemigrations
python manage.py migrate
```

### 5. Créer un superutilisateur

```bash
python manage.py createsuperuser
```

Suivez les instructions pour créer votre compte administrateur.

### 6. Collecter les fichiers statiques

```bash
python manage.py collectstatic --noinput
```

### 7. Lancer le serveur de développement

```bash
python manage.py runserver
```

L'application sera accessible à l'adresse: **http://127.0.0.1:8000/**

## Structure du projet

```
olympiades_ensae/
├── olympiades_config/       # Configuration du projet
├── schools/                 # Application gestion des lycées
├── students/                # Application gestion des élèves
├── grading/                 # Application gestion des notes
├── accounts/                # Application authentification
├── dashboard/               # Application dashboard
├── static/                  # Fichiers statiques (CSS, JS, images)
├── media/                   # Fichiers médias uploadés
├── templates/               # Templates HTML globaux
├── requirements.txt         # Dépendances Python
└── manage.py               # Script de gestion Django
```

## Modèles de données

### École (Lycée)
- Informations de l'établissement
- Code unique d'authentification
- Statut (actif/désactivé)
- Relation OneToMany avec les élèves

### Élève
- Code unique auto-généré (OLYM-XXXX)
- Informations personnelles et scolaires
- Statut de validation (en attente/validé/rejeté)
- Relation avec l'école
- Contrainte: Maximum 10 élèves par lycée (5 par niveau)

### Correcteur
- Lié à un utilisateur Django
- Informations personnelles
- Spécialité
- Relation avec les notes

### Note
- Note sur 20
- Rang au niveau
- Relation avec élève et correcteur
- Calcul automatique des rangs

## Rôles et permissions

### 1. Lycée
- Connexion via code unique + mot de passe
- Inscription d'élèves (max 10)
- Modification des élèves non validés
- Consultation du dashboard lycée

### 2. Administrateur
- Validation/rejet des élèves
- Recherche et filtres avancés
- Génération de rapports
- Réinitialisation de mots de passe

### 3. Super Administrateur
- Tous les droits administrateur
- Création de comptes lycées
- Gestion des administrateurs
- Supervision des correcteurs

### 4. Correcteur
- Saisie et modification de notes
- Consultation de statistiques
- Gestion de son lot d'élèves

## Commandes utiles

### Migrations
```bash
python manage.py makemigrations
python manage.py migrate
python manage.py showmigrations
```

### Administration
```bash
python manage.py createsuperuser
python manage.py changepassword <username>
```

### Base de données
```bash
# Sauvegarder
python manage.py dumpdata > backup.json

# Restaurer
python manage.py loaddata backup.json

# Vider la base
python manage.py flush
```

### Tests
```bash
python manage.py test
```

### Shell Django
```bash
python manage.py shell
```

## Déploiement en production

Consultez le **Guide de Déploiement** (fichier Word séparé) pour les instructions détaillées de déploiement sur:
- PythonAnywhere
- Heroku
- VPS Linux

## Technologies utilisées

- **Backend:** Django 4.2.7
- **Frontend:** Bootstrap 5, HTML5, CSS3, JavaScript
- **Base de données:** SQLite (dev) / PostgreSQL (prod)
- **Formulaires:** django-crispy-forms avec Bootstrap 5
- **Export:** ReportLab (PDF), openpyxl (Excel)
- **Import:** django-import-export

## Sécurité

- Mots de passe hachés avec PBKDF2
- Protection CSRF
- Validation des formulaires (front-end et back-end)
- Permissions par rôles
- Variables d'environnement pour les secrets

## Support et contribution

Pour toute question ou problème:
1. Consultez la documentation officielle Django
2. Vérifiez les logs d'erreur
3. Consultez le guide de déploiement

## Licence

Projet développé pour l'ENSAE - Tous droits réservés

## Auteur

Développé par Cheikh Oumar SAKHO (AS) pour les Olympiades Mathématiques ENSAE
Version 1.0 - Octobre 2025
