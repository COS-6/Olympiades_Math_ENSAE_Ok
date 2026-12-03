"""Rôles de l'application, portés par les groupes Django.

| Groupe        | Accès                                                          |
|---------------|----------------------------------------------------------------|
| Organisation  | tout l'espace d'administration                                 |
| Validateur    | candidatures (validation, rejet) et statistiques               |
| Correcteur    | copies assignées (anonymes) et saisie des notes                |
| Lycée         | espace du lycée : inscription et suivi de ses élèves           |

Les superutilisateurs ont les droits de l'Organisation. ``is_staff`` ne sert
plus qu'à ouvrir l'admin technique de Django (/admin/).
"""
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

ORGANISATION = 'Organisation'
VALIDATEUR = 'Validateur'
CORRECTEUR = 'Correcteur'
LYCEE = 'Lycée'

GROUPES_EQUIPE = [(ORGANISATION, "Organisation — accès complet"),
                  (VALIDATEUR, "Validateur — candidatures et statistiques")]


def _groupes(user):
    if not hasattr(user, '_groupes_olympiades'):
        user._groupes_olympiades = set(user.groups.values_list('name', flat=True))
    return user._groupes_olympiades


def _connecte(user):
    return user is not None and user.is_authenticated and user.is_active


def est_organisation(user):
    return _connecte(user) and (user.is_superuser or ORGANISATION in _groupes(user))


def peut_valider(user):
    """Peut consulter et trancher les candidatures (et voir les noms)."""
    return est_organisation(user) or (_connecte(user) and VALIDATEUR in _groupes(user))


def est_correcteur(user):
    return _connecte(user) and hasattr(user, 'correcteur')


def ecole_de(user):
    """Lycée lié au compte connecté (actif), sinon None."""
    if not _connecte(user):
        return None
    ecole = getattr(user, 'ecole', None)
    return ecole if ecole is not None and ecole.statut == 'actif' else None


def role(user):
    if est_organisation(user):
        return 'admin'
    if peut_valider(user):
        return 'validateur'
    if est_correcteur(user):
        return 'correcteur'
    if ecole_de(user):
        return 'ecole'
    if _connecte(user):
        return 'utilisateur'
    return None


def espace_accueil(user):
    """Nom d'URL de la page d'accueil de chaque rôle."""
    return {
        'admin': 'administration:dashboard',
        'validateur': 'administration:eleves',
        'correcteur': 'grading:dashboard',
        'ecole': 'schools:dashboard',
    }.get(role(user), 'dashboard:home')


def exige(test, message="Vous n'avez pas accès à cette page."):
    """Décorateur : connexion obligatoire puis test du rôle."""
    def decorateur(view):
        @login_required
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not test(request.user):
                messages.error(request, message)
                return redirect('dashboard:home')
            return view(request, *args, **kwargs)
        return wrapper
    return decorateur


organisation_requise = exige(est_organisation, "Cet espace est réservé à l'organisation du concours.")
validation_requise = exige(peut_valider, "Cet espace est réservé à l'équipe de validation.")


def lycee_requis(view):
    """Connexion par un compte lycée actif ; passe le lycée à la vue."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        ecole = ecole_de(request.user)
        if ecole is None:
            messages.error(request, "Connectez-vous avec le code d'accès de votre lycée.")
            return redirect('accounts:school_login')
        return view(request, ecole, *args, **kwargs)
    return wrapper
