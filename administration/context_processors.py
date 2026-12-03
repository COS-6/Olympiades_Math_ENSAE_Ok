"""Variables communes à tous les gabarits : rôle, lycée connecté, édition active."""
from datetime import date


def _annee_active():
    from grading.models import Annee
    try:
        return Annee.objects.filter(active=True).first()
    except Exception:  # table absente (base non migrée)
        return None


def navigation(request):
    from accounts.roles import ecole_de, role as role_de

    user = getattr(request, 'user', None)
    role = role_de(user) if user is not None else None
    ecole = ecole_de(user) if role == 'ecole' else None

    annee = _annee_active()
    annee_num = annee.annee if annee else date.today().year

    nb_en_attente = 0
    if role in ('admin', 'validateur'):
        from students.models import Eleve
        nb_en_attente = Eleve.objects.filter(
            statut_validation='en_attente', annee_participation=annee_num
        ).count()

    return {
        'nav_role': role,
        'nav_ecole': ecole,
        'nav_annee': annee,
        'nav_annee_num': annee_num,
        'nav_en_attente': nb_en_attente,
        # Les noms des candidats ne sont visibles que de l'organisation,
        # des validateurs et du lycée concerné (correction anonyme).
        'voit_noms': role in ('admin', 'validateur'),
    }
