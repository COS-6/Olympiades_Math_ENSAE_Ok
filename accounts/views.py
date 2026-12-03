from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from schools.models import Ecole

from . import securite
from .roles import espace_accueil


def _redirection_sure(request, defaut):
    """Suit ?next= seulement s'il pointe vers ce site (évite les redirections ouvertes)."""
    cible = request.POST.get('next') or request.GET.get('next')
    if cible and url_has_allowed_host_and_scheme(cible, allowed_hosts={request.get_host()},
                                                 require_https=request.is_secure()):
        return redirect(cible)
    return redirect(defaut)


def _tentative(request, identifiant, username, password, message_echec):
    """Authentifie en appliquant la limite d'échecs. Renvoie l'utilisateur ou None."""
    minutes = securite.minutes_de_blocage(request, identifiant)
    if minutes:
        messages.error(request, "Trop de tentatives échouées. Par sécurité, réessayez dans "
                                f"{minutes} minute{'s' if minutes > 1 else ''}.")
        return None
    user = authenticate(request, username=username, password=password) if username else None
    if user is None:
        securite.enregistrer_echec(request, identifiant)
        messages.error(request, message_echec)
        return None
    securite.effacer_echecs(identifiant)
    return user


def login_view(request):
    """Connexion de l'équipe (organisation, validateurs, correcteurs)."""
    if request.method == 'POST':
        username = (request.POST.get('username') or '').strip()
        user = _tentative(request, username, username, request.POST.get('password'),
                          'Identifiant ou mot de passe incorrect.')
        if user is not None:
            login(request, user)
            messages.success(request, f'Bienvenue {user.get_full_name() or user.username} !')
            return _redirection_sure(request, espace_accueil(user))

    return render(request, 'accounts/login.html', {'next': request.GET.get('next', '')})


def school_login_view(request):
    """Connexion des lycées avec leur code d'accès."""
    if request.method == 'POST':
        code = (request.POST.get('code_unique') or '').strip().upper()
        ecole = Ecole.objects.select_related('user').filter(code_unique=code).first()
        username = ecole.user.username if ecole and ecole.user else None
        user = _tentative(request, code, username, request.POST.get('mot_de_passe'),
                          "Code d'accès ou mot de passe incorrect.")
        if user is not None:
            if ecole.statut != 'actif' or not user.is_active:
                messages.error(request, "Le compte de ce lycée est désactivé. Contactez l'organisation.")
            else:
                login(request, user)
                messages.success(request, f'Bienvenue {ecole.nom} !')
                return redirect('schools:dashboard')

    return render(request, 'accounts/school_login.html')


@require_POST
def logout_view(request):
    """Déconnexion (POST uniquement : un lien externe ne peut pas déconnecter)."""
    logout(request)
    messages.info(request, 'Vous êtes déconnecté.')
    return redirect('publications:home')


@login_required
def change_password(request):
    """Changement de mot de passe (tous les comptes, lycées compris)."""
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Votre mot de passe a été changé.')
            return redirect(espace_accueil(user))
        messages.error(request, 'Veuillez corriger les erreurs.')
    return render(request, 'accounts/change_password.html', {'form': form})


class MotDePasseOublieView(auth_views.PasswordResetView):
    template_name = 'accounts/password_reset.html'
    email_template_name = 'accounts/email/password_reset.txt'
    subject_template_name = 'accounts/email/password_reset_subject.txt'
    success_url = reverse_lazy('accounts:password_reset_done')


class MotDePasseEnvoyeView(auth_views.PasswordResetDoneView):
    template_name = 'accounts/password_reset_done.html'


class NouveauMotDePasseView(auth_views.PasswordResetConfirmView):
    template_name = 'accounts/password_reset_confirm.html'
    success_url = reverse_lazy('accounts:password_reset_complete')


class MotDePasseModifieView(auth_views.PasswordResetCompleteView):
    template_name = 'accounts/password_reset_complete.html'
