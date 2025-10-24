from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from .models import Eleve

@login_required
def student_list(request):
    """Liste des élèves"""
    eleves = Eleve.objects.all().select_related('ecole')
    
    # Filtres
    classe = request.GET.get('classe')
    serie = request.GET.get('serie')
    statut = request.GET.get('statut')
    
    if classe:
        eleves = eleves.filter(classe=classe)
    if serie:
        eleves = eleves.filter(serie=serie)
    if statut:
        eleves = eleves.filter(statut_validation=statut)
    
    context = {
        'eleves': eleves,
        'classe_filter': classe,
        'serie_filter': serie,
        'statut_filter': statut,
    }
    return render(request, 'students/list.html', context)

def add_student(request):
    """Ajouter un élève"""
    ecole_id = request.session.get('ecole_id')
    if not ecole_id:
        messages.error(request, 'Vous devez vous connecter.')
        return redirect('accounts:school_login')
    
    from schools.models import Ecole
    ecole = get_object_or_404(Ecole, id=ecole_id)
    
    if request.method == 'POST':
        eleve = Eleve(
            nom=request.POST.get('nom'),
            prenom=request.POST.get('prenom'),
            date_naissance=request.POST.get('date_naissance'),
            lieu_naissance=request.POST.get('lieu_naissance'),
            classe=request.POST.get('classe'),
            serie=request.POST.get('serie'),
            telephone=request.POST.get('telephone'),
            email=request.POST.get('email'),
            ecole=ecole,
            annee_participation=timezone.now().year
        )
        try:
            eleve.full_clean()
            eleve.save()
            messages.success(request, 'Élève inscrit avec succès.')
            return redirect('schools:dashboard')
        except Exception as e:
            messages.error(request, str(e))
    
    return render(request, 'students/add.html', {'ecole': ecole})

def student_detail(request, pk):
    """Détails d'un élève"""
    eleve = get_object_or_404(Eleve, pk=pk)
    return render(request, 'students/detail.html', {'eleve': eleve})

def edit_student(request, pk):
    """Modifier un élève"""
    eleve = get_object_or_404(Eleve, pk=pk)
    
    if not eleve.peut_etre_modifie:
        messages.error(request, 'Cet élève ne peut plus être modifié.')
        return redirect('students:detail', pk=pk)
    
    if request.method == 'POST':
        eleve.nom = request.POST.get('nom')
        eleve.prenom = request.POST.get('prenom')
        eleve.telephone = request.POST.get('telephone')
        eleve.email = request.POST.get('email')
        eleve.save()
        messages.success(request, 'Élève modifié avec succès.')
        return redirect('students:detail', pk=pk)
    
    return render(request, 'students/edit.html', {'eleve': eleve})

def delete_student(request, pk):
    """Supprimer un élève"""
    eleve = get_object_or_404(Eleve, pk=pk)
    
    if not eleve.peut_etre_modifie:
        messages.error(request, 'Cet élève ne peut plus être supprimé.')
        return redirect('students:detail', pk=pk)
    
    if request.method == 'POST':
        eleve.delete()
        messages.success(request, 'Élève supprimé avec succès.')
        return redirect('schools:dashboard')
    
    return render(request, 'students/delete_confirm.html', {'eleve': eleve})

@login_required
def validate_student(request, pk):
    """Valider un élève"""
    if not request.user.is_staff:
        messages.error(request, 'Vous n\'avez pas la permission.')
        return redirect('dashboard:home')
    
    eleve = get_object_or_404(Eleve, pk=pk)
    eleve.statut_validation = 'valide'
    eleve.date_validation = timezone.now()
    eleve.save()
    messages.success(request, f'Élève {eleve.nom_complet} validé.')
    return redirect('students:list')

@login_required
def reject_student(request, pk):
    """Rejeter un élève"""
    if not request.user.is_staff:
        messages.error(request, 'Vous n\'avez pas la permission.')
        return redirect('dashboard:home')
    
    eleve = get_object_or_404(Eleve, pk=pk)
    eleve.statut_validation = 'rejete'
    eleve.date_validation = timezone.now()
    eleve.save()
    messages.success(request, f'Élève {eleve.nom_complet} rejeté.')
    return redirect('students:list')
