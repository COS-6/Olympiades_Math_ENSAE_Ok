# Proposition d'améliorations — modèle de données et accès

Ce document recense ce qui peut encore être amélioré après la refonte de l'interface, classé par priorité.

## État d'avancement (3 décembre 2026)

| Point | État |
|-------|------|
| 1.1 Secrets exposés | **À faire sur le serveur** : changer le mot de passe MySQL et la clé secrète (voir `docs/DEPLOIEMENT.md`) |
| 1.2 Force brute | **Fait** : blocage maison (`accounts/securite.py`), 5 échecs par identifiant ou 20 par adresse IP en 15 min, sur les deux formulaires. Plus simple à déployer que django-axes (aucune dépendance). |
| 1.3 HSTS | **Fait** : un an, réglable par `DJANGO_HSTS_SECONDS` |
| 1.4 Sauvegardes | **Fait** : commande `sauvegarder_base` (base et media, 30 jours). **À planifier** dans PythonAnywhere › Tasks |
| 2.1 Lycée lié à une année | **Fait** : table `Participation`, clés étrangères vers l'édition (colonnes inchangées) |
| 2.2 Quota | **Fait** : par édition, sous verrou, paramétrable (`quota_par_niveau`) |
| 2.3 Code candidat | **Fait** : `OLYM-26-0042`, dérivé de l'identifiant ; les anciens codes sont conservés |
| 2.4 Notes et classement | **Fait en partie** : rangs avec ex-aequo, classe et édition toujours recopiées de l'élève. Double correction : non faite |
| 2.5 Édition active unique | **Fait** dans le code, sous verrou (MySQL ne gère pas les index uniques conditionnels) |
| 2.6 Doublons Correcteur / User | Non fait (faible enjeu) |
| 2.7 Traçabilité | **Fait** : `valide_par`, `motif_rejet` visible par le lycée. Notification par e-mail : non faite |
| 3.1 Rôles par groupes | **Fait** : Organisation, Validateur, Correcteur, Lycée ; page « Équipe » ; `Profile` supprimé |
| 3.2 Comptes lycées | **Fait** : un compte Django par lycée, changement et réinitialisation du mot de passe par e-mail |
| 3.3 Anonymat | **Fait** : fiche élève et liste refusées aux correcteurs, statistiques sans nom pour eux |
| 3.4 Déconnexion POST | **Fait** |
| 3.5 Données personnelles | **Fait** : page « Données personnelles », case de confirmation à l'inscription, commande `anonymiser_donnees`. **À faire** : déclaration à la CDP |
| 4. CI, Sentry | Non fait. `DJANGO_ADMINS` permet de recevoir les erreurs 500 par e-mail. Code mort `generate_test_data` supprimé |

**Effort :** S = moins d'une demi-journée · M = 1 à 2 jours · L = 3 jours ou plus

---

## 1. À traiter tout de suite

| # | Sujet | Problème | Proposition | Effort |
|---|-------|----------|-------------|--------|
| 1.1 | **Secrets exposés** | Le mot de passe MySQL et la clé secrète ont circulé hors du serveur (historique Git, échanges). | Changer le mot de passe MySQL (onglet *Databases* de PythonAnywhere), générer une nouvelle `DJANGO_SECRET_KEY`, mettre à jour `.env` sur le serveur. | S |
| 1.2 | **Force brute** | Aucune limite de tentatives sur `/accounts/login/` ni sur la connexion lycée. | Ajouter `django-axes` : blocage après 5 échecs pendant 30 min, sur les deux formulaires. | S |
| 1.3 | **HTTPS strict** | `check --deploy` signale l'absence de HSTS. | `SECURE_HSTS_SECONDS = 31536000` une fois le HTTPS confirmé. | S |
| 1.4 | **Sauvegardes** | Pas de sauvegarde automatique de la base. | Tâche planifiée quotidienne PythonAnywhere : `mysqldump` compressé, conservé 30 jours. | S |

## 2. Modèle de données

### 2.1 L'école est liée à une seule année (haute, L)
`Ecole.annee_participation` et `Ecole.email` (unique) empêchent un lycée de participer deux années de suite sans créer de doublon.

**Proposition :**
- `Ecole` devient permanente : identité, contacts, accès.
- Nouvelle table `Participation(ecole, edition, date_inscription, statut)`, unique sur (ecole, edition).
- `Eleve.annee_participation`, `Note.annee` et `AssignationCorrecteur.annee` deviennent des **clés étrangères vers `Annee`** (renommée `Edition`), au lieu d'entiers libres. Cela supprime les incohérences, par exemple une note de 2026 sur un élève de 2025.

### 2.2 Quota de 5 élèves par niveau (haute, S)
- Le contrôle compte toutes les années confondues : un lycée qui a eu 5 élèves en 2025 est bloqué en 2026.
- Deux inscriptions simultanées peuvent passer le contrôle, ce qui donne 6 élèves.
- Le chiffre 5 est écrit en dur à plusieurs endroits.

**Proposition :**
- Compter par édition.
- Vérifier dans une transaction avec `select_for_update`.
- Rendre le quota paramétrable (`Edition.quota_par_niveau`).

### 2.3 Code candidat `OLYM-XXXX` (moyenne, S)
Le code est calculé comme « dernier + 1 ». Deux inscriptions simultanées peuvent obtenir le même code, et la seconde échoue.

**Proposition :** dériver le code de l'identifiant après enregistrement, et préfixer par l'année (`OLYM-26-0042`).

### 2.4 Notes et classement (moyenne, M)
- `Note.classe` et `Note.annee` recopient les champs de l'élève et peuvent diverger si l'élève est modifié.
- `calculer_rang` fait une requête par note et ne gère pas les ex-aequo.

**Proposition :**
- Calculer le rang avec `Window(Rank())`, qui gère les ex-aequo.
- Supprimer les champs recopiés.
- Option : double correction, avec la moyenne des deux notes et une alerte si l'écart dépasse 3 points.

### 2.5 Table `gestion_annee` (basse, S)
Elle a été créée hors migrations. La migration `0003` la rattache sans la recréer. Ensuite :
- ajouter `UniqueConstraint(fields=['active'], condition=Q(active=True))` pour garantir une seule édition active ;
- renommer la table.

### 2.6 Doublons `Correcteur` / `User` (basse, S)
`nom`, `prenom` et `email` existent dans les deux modèles. L'écran Correcteurs les synchronise. Il suffirait de ne garder dans `Correcteur` que `telephone` et `specialite`.

### 2.7 Traçabilité des décisions (moyenne, S)
- Ajouter `Eleve.valide_par`.
- Ajouter `Eleve.motif_rejet`, visible par le lycée.
- Envoyer un e-mail au lycée à chaque décision.

## 3. Accès et rôles

### 3.1 Rôles explicites avec les groupes Django (haute, M)
Le rôle est aujourd'hui *déduit* : `is_staff` signifie administrateur, la présence d'un `Correcteur` signifie correcteur. Le modèle `Profile` n'est utilisé nulle part.

**Proposition :** supprimer `Profile` et créer des groupes avec des permissions :

| Groupe | Peut… |
|--------|-------|
| Organisation | tout gérer |
| Validateur | valider ou rejeter les candidatures, voir les statistiques |
| Correcteur | voir ses copies anonymes, saisir ses notes |
| Rédaction (option) | publier les actualités |

### 3.2 Authentification des lycées (haute, M)
Les lycées utilisent un système maison : `ecole_id` en session et un mot de passe stocké dans `Ecole`. Ce système n'offre ni changement de mot de passe, ni réinitialisation par e-mail, ni blocage après plusieurs échecs.

**Proposition :** créer un `User` Django par lycée, lié à `Ecole`. L'application n'a alors plus qu'une seule authentification, et les lycées gagnent « mot de passe oublié ».

### 3.3 Anonymat de la correction (moyenne, S)
Un correcteur peut encore ouvrir `/students/<id>/`, qui affiche le nom et le lycée de l'élève.

**Proposition :** lui refuser cette fiche, ou n'y afficher que le code.

### 3.4 Déconnexion en POST (basse, S)
Un simple lien GET permet à un site tiers de déconnecter un utilisateur. La déconnexion doit passer en POST.

### 3.5 Données personnelles de mineurs (moyenne, M)
- Ajouter une mention d'information sur le formulaire.
- Fixer une durée de conservation, puis anonymiser les éditions anciennes.
- Réserver l'export au groupe Organisation.
- Assurer la conformité à la loi sénégalaise n° 2008-12 (déclaration à la CDP).

## 4. Qualité et exploitation

| Sujet | Proposition | Effort |
|-------|-------------|--------|
| Tests | Les 22 tests s'exécutent avec `python manage.py test`. Les lancer à chaque push via GitHub Actions. | S |
| Code mort | Supprimer l'ancienne commande `generate_test_data` dans `grading/tests.py`, remplacée par `seed_demo`. | S |
| Flux de travail | Ne plus modifier le code sur le serveur : développer en local, pousser sur GitHub, puis `git pull` sur le serveur. | — |
| Erreurs | Configurer `ADMINS` (e-mail sur erreur 500) ou Sentry. | S |
| Fichiers | Vérifier le type réel des images téléversées. | S |

---

## Ordre suggéré

1. **Cette semaine :**
   - 1.1 à 1.4 ;
   - 2.2 ;
   - 3.3.
2. **Avant la prochaine édition :** 2.1, 3.1 et 3.2. Ces trois points touchent le schéma de la base : il faut les faire ensemble, avec une migration de données testée sur une copie de la production.
3. **Ensuite :**
   - 2.4 ;
   - 2.7 ;
   - 3.5 ;
   - intégration continue.
