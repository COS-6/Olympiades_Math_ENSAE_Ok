from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth import update_session_auth_hash
from schools.models import Ecole

def login_view(request):
    """Vue de connexion pour les administrateurs et correcteurs"""
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            messages.success(request, f'Bienvenue {user.get_full_name() or user.username} !')

            # 🔽 Redirection selon le type d'utilisateur
            if hasattr(user, 'correcteur'):
                return redirect('grading:dashboard')  # tableau de bord des correcteurs
            elif user.is_superuser or user.is_staff:
                return redirect('dashboard:home')  # tableau de bord admin
            else:
                return redirect('dashboard:home')  # fallback par défaut
        else:
            messages.error(request, 'Identifiants invalides.')

    return render(request, 'accounts/login.html')


def school_login_view(request):
    """Vue de connexion pour les lycées"""
    if request.method == 'POST':
        code_unique = request.POST.get('code_unique')
        mot_de_passe = request.POST.get('mot_de_passe')

        try:
            ecole = Ecole.objects.get(code_unique=code_unique)
            if ecole.verifier_mot_de_passe(mot_de_passe):
                if ecole.statut == 'actif':
                    request.session['ecole_id'] = ecole.id
                    messages.success(request, f'Bienvenue {ecole.nom} !')
                    return redirect('schools:dashboard')
                else:
                    messages.error(request, 'Votre compte est désactivé.')
            else:
                messages.error(request, 'Code unique ou mot de passe incorrect.')
        except Ecole.DoesNotExist:
            messages.error(request, 'Code unique ou mot de passe incorrect.')

    return render(request, 'accounts/school_login.html')

def logout_view(request):
    """Vue de déconnexion"""
    if 'ecole_id' in request.session:
        del request.session['ecole_id']
    logout(request)
    messages.info(request, 'Vous êtes déconnecté.')
    return redirect('accounts:login')

@login_required
def change_password(request):
    """Vue pour changer le mot de passe"""
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Votre mot de passe a été changé avec succès.')
            return redirect('dashboard:home')
        else:
            messages.error(request, 'Veuillez corriger les erreurs.')
    else:
        form = PasswordChangeForm(request.user)

    return render(request, 'accounts/change_password.html', {'form': form})
