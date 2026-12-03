from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from .models import Ecole

def school_dashboard(request):
    """Dashboard du lycée"""
    ecole_id = request.session.get('ecole_id')
    if not ecole_id:
        messages.error(request, 'Vous devez vous connecter.')
        return redirect('accounts:school_login')

    ecole = get_object_or_404(Ecole, id=ecole_id)

    eleves = ecole.eleves.all()
    premiere_count = eleves.filter(classe="Première").count()
    terminale_count = eleves.filter(classe="Terminale").count()

    # ✅ CORRECTION : Utiliser le bon champ de validation
    valides_count = eleves.filter(statut_validation='valide').count()

    context = {
        'ecole': ecole,
        'eleves': eleves,
        'premiere_count': premiere_count,
        'terminale_count': terminale_count,
        'valides_count': valides_count,
    }

    return render(request, 'schools/dashboard.html', context)


def school_profile(request):
    """Profil du lycée"""
    ecole_id = request.session.get('ecole_id')
    if not ecole_id:
        messages.error(request, 'Vous devez vous connecter.')
        return redirect('accounts:school_login')

    ecole = get_object_or_404(Ecole, id=ecole_id)
    return render(request, 'schools/profile.html', {'ecole': ecole})


def edit_school_profile(request):
    """Modifier le profil du lycée"""
    ecole_id = request.session.get('ecole_id')
    if not ecole_id:
        messages.error(request, 'Vous devez vous connecter.')
        return redirect('accounts:school_login')

    ecole = get_object_or_404(Ecole, id=ecole_id)

    if request.method == 'POST':
        ecole.email = request.POST.get('email')
        ecole.telephone = request.POST.get('telephone')
        ecole.save()
        messages.success(request, 'Profil mis à jour avec succès.')
        return redirect('schools:profile')

    return render(request, 'schools/edit_profile.html', {'ecole': ecole})
