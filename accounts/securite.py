"""Limitation des tentatives de connexion (protection contre la force brute).

Après ``MAX_ECHECS`` échecs sur un même identifiant en ``FENETRE``, ou
``MAX_ECHECS_IP`` échecs depuis une même adresse, les connexions sont
refusées jusqu'à l'expiration de la fenêtre. Un succès efface les échecs de
l'identifiant. Les échecs sont stockés en base : la limite vaut pour tous les
processus du serveur.
"""
from datetime import timedelta

from django.utils import timezone

from .models import EchecConnexion

MAX_ECHECS = 5
MAX_ECHECS_IP = 20
FENETRE = timedelta(minutes=15)


def adresse_ip(request):
    # Sur PythonAnywhere, le proxy frontal transmet l'adresse du client dans X-Real-IP.
    ip = request.META.get('HTTP_X_REAL_IP') or request.META.get('REMOTE_ADDR')
    return ip or None


def _normaliser(identifiant):
    return (identifiant or '').strip().lower()[:150]


def minutes_de_blocage(request, identifiant):
    """0 si la connexion est permise, sinon le nombre de minutes à attendre."""
    depuis = timezone.now() - FENETRE
    recents = EchecConnexion.objects.filter(date__gte=depuis)
    par_compte = recents.filter(identifiant=_normaliser(identifiant))
    ip = adresse_ip(request)
    par_ip = recents.filter(adresse_ip=ip) if ip else recents.none()
    for qs, limite in ((par_compte, MAX_ECHECS), (par_ip, MAX_ECHECS_IP)):
        if qs.count() >= limite:
            premier = qs.order_by('-date')[limite - 1].date
            reste = premier + FENETRE - timezone.now()
            return max(1, int(reste.total_seconds() // 60) + 1)
    return 0


def enregistrer_echec(request, identifiant):
    EchecConnexion.objects.create(identifiant=_normaliser(identifiant), adresse_ip=adresse_ip(request))
    # Ménage : on ne garde qu'une journée d'historique.
    EchecConnexion.objects.filter(date__lt=timezone.now() - timedelta(days=1)).delete()


def effacer_echecs(identifiant):
    EchecConnexion.objects.filter(identifiant=_normaliser(identifiant)).delete()
