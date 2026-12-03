from django.contrib import messages
from django.shortcuts import redirect, render

from accounts.roles import lycee_requis
from administration.context_processors import _annee_active


@lycee_requis
def school_dashboard(request, ecole):
    """Tableau de bord du lycée pour l'édition active."""
    annee = _annee_active()
    eleves = ecole.eleves_de(annee).order_by('classe', 'nom') if annee else ecole.eleves.none()
    quota = annee.quota_par_niveau if annee else 0
    premiere = eleves.filter(classe='Première').count()
    terminale = eleves.filter(classe='Terminale').count()
    participe = bool(annee) and ecole.participe_a(annee)

    return render(request, 'schools/dashboard.html', {
        'ecole': ecole,
        'annee': annee,
        'participe': participe,
        'eleves': eleves,
        'quota': quota,
        'quota_total': quota * 2,
        'premiere_count': premiere,
        'terminale_count': terminale,
        'valides_count': eleves.filter(statut_validation='valide').count(),
        'peut_inscrire': participe and (premiere < quota or terminale < quota),
        'anciennes': ecole.eleves.exclude(annee_participation=annee.annee if annee else None)
                                 .order_by('-annee_participation_id', 'classe', 'nom'),
    })


@lycee_requis
def school_profile(request, ecole):
    return render(request, 'schools/profile.html', {
        'ecole': ecole,
        'participations': ecole.participations.order_by('-annee_id'),
    })


@lycee_requis
def edit_school_profile(request, ecole):
    """Le lycée met à jour ses coordonnées (l'e-mail sert aussi à la réinitialisation)."""
    from django import forms

    class ContactForm(forms.ModelForm):
        class Meta:
            model = type(ecole)
            fields = ['email', 'telephone']

    form = ContactForm(request.POST or None, instance=ecole)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            ecole.creer_ou_synchroniser_compte()
            messages.success(request, 'Profil mis à jour.')
            return redirect('schools:profile')
        messages.error(request, 'Veuillez corriger les erreurs.')
    return render(request, 'schools/edit_profile.html', {'ecole': ecole, 'form': form})
