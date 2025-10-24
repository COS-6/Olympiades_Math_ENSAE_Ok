from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import models
from .models import Note
from students.models import Eleve
from accounts.models import Correcteur

@login_required
def grading_dashboard(request):
    """Dashboard des notes"""
    try:
        correcteur = request.user.correcteur
        notes = Note.objects.filter(correcteur=correcteur).select_related('eleve')
    except Correcteur.DoesNotExist:
        notes = Note.objects.all().select_related('eleve', 'correcteur')
    
    context = {
        'notes': notes,
        'total_notes': notes.count(),
    }
    return render(request, 'grading/dashboard.html', context)

@login_required
def add_note(request):
    """Ajouter une note"""
    try:
        correcteur = request.user.correcteur
    except Correcteur.DoesNotExist:
        messages.error(request, 'Vous devez être un correcteur.')
        return redirect('dashboard:home')
    
    if request.method == 'POST':
        eleve_id = request.POST.get('eleve_id')
        note_value = request.POST.get('note')
        commentaire = request.POST.get('commentaire', '')
        
        eleve = get_object_or_404(Eleve, id=eleve_id)
        
        note = Note(
            eleve=eleve,
            note=note_value,
            correcteur=correcteur,
            classe=eleve.classe,
            annee=eleve.annee_participation,
            commentaire=commentaire
        )
        note.save()
        
        # Recalculer les rangs
        Note.calculer_rang(eleve.classe, eleve.annee_participation)
        
        messages.success(request, 'Note ajoutée avec succès.')
        return redirect('grading:dashboard')
    
    eleves = Eleve.objects.filter(statut_validation='valide')
    return render(request, 'grading/add_note.html', {'eleves': eleves})

@login_required
def edit_note(request, pk):
    """Modifier une note"""
    note = get_object_or_404(Note, pk=pk)
    
    try:
        correcteur = request.user.correcteur
        if note.correcteur != correcteur and not request.user.is_staff:
            messages.error(request, 'Vous ne pouvez modifier que vos propres notes.')
            return redirect('grading:dashboard')
    except Correcteur.DoesNotExist:
        if not request.user.is_staff:
            messages.error(request, 'Permission refusée.')
            return redirect('dashboard:home')
    
    if request.method == 'POST':
        note.note = request.POST.get('note')
        note.commentaire = request.POST.get('commentaire', '')
        note.save()
        
        # Recalculer les rangs
        Note.calculer_rang(note.classe, note.annee)
        
        messages.success(request, 'Note modifiée avec succès.')
        return redirect('grading:dashboard')
    
    return render(request, 'grading/edit_note.html', {'note': note})

@login_required
def delete_note(request, pk):
    """Supprimer une note"""
    note = get_object_or_404(Note, pk=pk)
    
    try:
        correcteur = request.user.correcteur
        if note.correcteur != correcteur and not request.user.is_staff:
            messages.error(request, 'Vous ne pouvez supprimer que vos propres notes.')
            return redirect('grading:dashboard')
    except Correcteur.DoesNotExist:
        if not request.user.is_staff:
            messages.error(request, 'Permission refusée.')
            return redirect('dashboard:home')
    
    if request.method == 'POST':
        classe = note.classe
        annee = note.annee
        note.delete()
        
        # Recalculer les rangs
        Note.calculer_rang(classe, annee)
        
        messages.success(request, 'Note supprimée avec succès.')
        return redirect('grading:dashboard')
    
    return render(request, 'grading/delete_confirm.html', {'note': note})

@login_required
def my_notes(request):
    """Mes notes (pour les correcteurs)"""
    try:
        correcteur = request.user.correcteur
        notes = Note.objects.filter(correcteur=correcteur).select_related('eleve')
        
        context = {
            'notes': notes,
            'total': notes.count(),
            'moyenne': notes.aggregate(avg=models.Avg('note'))['avg'],
        }
        return render(request, 'grading/my_notes.html', context)
    except Correcteur.DoesNotExist:
        messages.error(request, 'Vous n\'êtes pas un correcteur.')
        return redirect('dashboard:home')
