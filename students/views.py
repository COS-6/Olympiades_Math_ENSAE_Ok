from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.roles import ecole_de, lycee_requis, peut_valider, validation_requise
from administration.context_processors import _annee_active

from .models import Eleve


def _est_proprietaire(request, eleve):
    ecole = ecole_de(request.user)
    return ecole is not None and ecole.pk == eleve.ecole_id


def _peut_consulter(request, eleve):
    """Équipe de validation ou lycée de l'élève.

    Les correcteurs n'y ont pas accès : la fiche montre le nom et le lycée,
    ce qui lèverait l'anonymat de la correction.
    """
    return peut_valider(request.user) or _est_proprietaire(request, eleve)


def _peut_modifier(request, eleve):
    return peut_valider(request.user) or _est_proprietaire(request, eleve)


def _refuser(request):
    messages.error(request, "Vous n'avez pas accès à cet élève.")
    if ecole_de(request.user):
        return redirect('schools:dashboard')
    if request.user.is_authenticated:
        return redirect('dashboard:home')
    return redirect('accounts:login')


@validation_requise
def student_list(request):
    """Ancienne liste des élèves (conservée pour les liens existants)."""
    eleves = Eleve.objects.all().select_related('ecole')
    classe = request.GET.get('classe')
    serie = request.GET.get('serie')
    statut = request.GET.get('statut')
    if classe:
        eleves = eleves.filter(classe=classe)
    if serie:
        eleves = eleves.filter(serie=serie)
    if statut:
        eleves = eleves.filter(statut_validation=statut)
    return render(request, 'students/list.html', {
        'eleves': eleves, 'classe_filter': classe, 'serie_filter': serie, 'statut_filter': statut,
    })


@lycee_requis
def add_student(request, ecole):
    """Inscription d'un élève par son lycée, dans la limite du quota de l'édition."""
    annee = _annee_active()
    if annee is None or not ecole.participe_a(annee):
        messages.error(request, "Votre lycée n'est pas inscrit à l'édition en cours : "
                                "les inscriptions ne sont pas possibles.")
        return redirect('schools:dashboard')

    erreurs = {}
    if request.method == 'POST':
        eleve = Eleve(
            nom=(request.POST.get('nom') or '').strip(),
            prenom=(request.POST.get('prenom') or '').strip(),
            date_naissance=request.POST.get('date_naissance') or None,
            lieu_naissance=(request.POST.get('lieu_naissance') or '').strip(),
            classe=request.POST.get('classe'),
            serie=request.POST.get('serie'),
            telephone=(request.POST.get('telephone') or '').strip(),
            email=(request.POST.get('email') or '').strip(),
            ecole=ecole,
            annee_participation=annee,
        )
        try:
            if not request.POST.get('consentement'):
                raise ValidationError({'consentement': ["Cette confirmation est obligatoire."]})
            eleve.inscrire()
            messages.success(request, f'{eleve.nom_complet} est inscrit(e) (code {eleve.code_eleve}). '
                                      'Sa candidature est en attente de validation.')
            return redirect('schools:dashboard')
        except ValidationError as e:
            erreurs = e.message_dict
            for msg in erreurs.pop('__all__', []):
                messages.error(request, msg)
            if erreurs:
                messages.error(request, 'Certains champs sont à corriger.')

    return render(request, 'students/add.html', {
        'ecole': ecole, 'annee': annee, 'quota': annee.quota_par_niveau,
        'erreurs': erreurs, 'valeurs': request.POST if request.method == 'POST' else {},
        'places_premiere': ecole.places_restantes('Première', annee),
        'places_terminale': ecole.places_restantes('Terminale', annee),
        'duree_conservation': settings.DUREE_CONSERVATION_ANNEES,
    })


def student_detail(request, pk):
    eleve = get_object_or_404(Eleve.objects.select_related('ecole', 'valide_par'), pk=pk)
    if not _peut_consulter(request, eleve):
        return _refuser(request)
    return render(request, 'students/detail.html', {
        'eleve': eleve,
        'peut_modifier': _peut_modifier(request, eleve),
        'peut_decider': peut_valider(request.user),
    })


def edit_student(request, pk):
    eleve = get_object_or_404(Eleve, pk=pk)
    if not _peut_modifier(request, eleve):
        return _refuser(request)
    if not eleve.peut_etre_modifie:
        messages.error(request, 'Cet élève ne peut plus être modifié.')
        return redirect('students:detail', pk=pk)

    if request.method == 'POST':
        eleve.nom = (request.POST.get('nom') or '').strip()
        eleve.prenom = (request.POST.get('prenom') or '').strip()
        eleve.telephone = (request.POST.get('telephone') or '').strip()
        eleve.email = (request.POST.get('email') or '').strip()
        try:
            eleve.full_clean()
            eleve.save()
            messages.success(request, 'Élève modifié avec succès.')
            return redirect('students:detail', pk=pk)
        except ValidationError as e:
            for champ, msgs in e.message_dict.items():
                for msg in msgs:
                    messages.error(request, msg)
    return render(request, 'students/edit.html', {'eleve': eleve})


def delete_student(request, pk):
    eleve = get_object_or_404(Eleve, pk=pk)
    if not _peut_modifier(request, eleve):
        return _refuser(request)
    if not eleve.peut_etre_modifie:
        messages.error(request, 'Cet élève ne peut plus être supprimé.')
        return redirect('students:detail', pk=pk)
    if request.method == 'POST':
        eleve.delete()
        messages.success(request, 'Élève supprimé avec succès.')
        return redirect('schools:dashboard' if ecole_de(request.user) else 'administration:eleves')
    return render(request, 'students/delete_confirm.html', {'eleve': eleve})


def _decider(request, pk, statut):
    eleve = get_object_or_404(Eleve, pk=pk)
    eleve.decider(statut, request.user, request.POST.get('motif', ''))
    return eleve


@require_POST
@login_required
def validate_student(request, pk):
    if not peut_valider(request.user):
        messages.error(request, "Vous n'avez pas la permission.")
        return redirect('dashboard:home')
    eleve = _decider(request, pk, 'valide')
    messages.success(request, f'Candidature de {eleve.nom_complet} validée.')
    return redirect('students:detail', pk=pk)


@require_POST
@login_required
def reject_student(request, pk):
    if not peut_valider(request.user):
        messages.error(request, "Vous n'avez pas la permission.")
        return redirect('dashboard:home')
    eleve = _decider(request, pk, 'rejete')
    messages.success(request, f'Candidature de {eleve.nom_complet} rejetée.')
    return redirect('students:detail', pk=pk)
