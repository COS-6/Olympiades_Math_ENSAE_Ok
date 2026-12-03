from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import models
from django.db import IntegrityError
from datetime import datetime
from .models import Note, AssignationCorrecteur
from students.models import Eleve
from accounts.models import Correcteur

@login_required
def grading_dashboard(request):
    """Dashboard des notes - uniquement les élèves assignés"""
    try:
        correcteur = request.user.correcteur

        # Récupérer seulement les notes des élèves assignés à ce correcteur
        notes = Note.objects.filter(correcteur=correcteur).select_related('eleve')

    except Correcteur.DoesNotExist:
        messages.error(request, "Vous n'êtes pas un correcteur.")
        return redirect('dashboard:home')

    context = {
        'notes': notes,
        'total_notes': notes.count(),
    }
    return render(request, 'grading/dashboard.html', context)

@login_required
def add_note(request):
    """Vue pour ajouter une note - uniquement aux élèves assignés"""
    try:
        correcteur = request.user.correcteur
    except Correcteur.DoesNotExist:
        messages.error(request, "Vous n'êtes pas un correcteur.")
        return redirect('dashboard:home')

    if request.method == "POST":
        eleve_id = request.POST.get("eleve_id")
        note_value = request.POST.get("note")
        commentaire = request.POST.get("commentaire", "")

        try:
            eleve = Eleve.objects.get(id=eleve_id)

            # Vérifier que l'élève est assigné à ce correcteur
            if not AssignationCorrecteur.objects.filter(
                correcteur=correcteur,
                eleve=eleve,
                annee=datetime.now().year
            ).exists():
                messages.error(request, "❌ Cet élève ne vous est pas assigné.")
                return redirect("grading:add_note")

            # Vérifier que l'élève n'est pas rejeté
            if eleve.statut_validation and 'rejet' in eleve.statut_validation.lower():
                messages.error(request, "❌ Impossible d'attribuer une note à un élève rejeté.")
                return redirect("grading:add_note")

            # Vérifier s'il existe déjà une note pour cette année
            if Note.objects.filter(eleve=eleve, annee=eleve.annee_participation).exists():
                messages.error(
                    request,
                    f"❌ {eleve.nom_complet} a déjà une note pour l'année {eleve.annee_participation}. "
                    "Utilisez la fonction 'Modifier' si nécessaire."
                )
                return redirect("grading:add_note")

            # Créer la note
            Note.objects.create(
                eleve=eleve,
                note=note_value,
                commentaire=commentaire,
                annee=eleve.annee_participation,
                correcteur=correcteur,
                classe=eleve.classe
            )

            messages.success(request, f"✅ Note enregistrée pour {eleve.nom_complet} !")
            return redirect("grading:add_note")

        except Eleve.DoesNotExist:
            messages.error(request, "❌ Élève non trouvé.")
        except IntegrityError:
            messages.error(request, "⚠️ Erreur de base de données.")

        return redirect("grading:add_note")

    # GET - Afficher seulement les élèves assignés
    eleves_assignes = Eleve.objects.filter(
        assignations__correcteur=correcteur,
        assignations__annee=datetime.now().year
    ).exclude(
        statut_validation__icontains='rejet'
    ).exclude(
        id__in=Note.objects.values_list('eleve_id', flat=True)
    ).distinct()

    return render(request, "grading/add_note.html", {"eleves": eleves_assignes})

@login_required
def edit_note(request, pk):
    """Modifier une note - vérification de l'assignation"""
    note = get_object_or_404(Note, pk=pk)

    try:
        correcteur = request.user.correcteur

        # Vérifier que la note appartient au correcteur ou que c'est un admin
        if note.correcteur != correcteur and not request.user.is_staff:
            messages.error(request, 'Vous ne pouvez modifier que vos propres notes.')
            return redirect('grading:dashboard')

        # Vérifier que l'élève est toujours assigné au correcteur (pour les non-admins)
        if not request.user.is_staff:
            if not AssignationCorrecteur.objects.filter(
                correcteur=correcteur,
                eleve=note.eleve,
                annee=datetime.now().year
            ).exists():
                messages.error(request, "Cet élève ne vous est plus assigné.")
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
    """Supprimer une note - vérification de l'assignation"""
    note = get_object_or_404(Note, pk=pk)

    try:
        correcteur = request.user.correcteur

        # Vérifier que la note appartient au correcteur ou que c'est un admin
        if note.correcteur != correcteur and not request.user.is_staff:
            messages.error(request, 'Vous ne pouvez supprimer que vos propres notes.')
            return redirect('grading:dashboard')

        # Vérifier que l'élève est toujours assigné au correcteur (pour les non-admins)
        if not request.user.is_staff:
            if not AssignationCorrecteur.objects.filter(
                correcteur=correcteur,
                eleve=note.eleve,
                annee=datetime.now().year
            ).exists():
                messages.error(request, "Cet élève ne vous est plus assigné.")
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
    """Mes notes - uniquement les élèves assignés"""
    try:
        correcteur = request.user.correcteur

        # Récupérer seulement les notes des élèves assignés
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

@login_required
def mes_eleves_assignes(request):
    """Liste des élèves assignés au correcteur connecté avec statistiques"""
    try:
        correcteur = request.user.correcteur
    except Correcteur.DoesNotExist:
        messages.error(request, "❌ Vous n'êtes pas un correcteur.")
        return redirect('dashboard:home')

    year = int(request.GET.get('year', datetime.now().year))

    # Récupérer les assignations
    assignations = AssignationCorrecteur.objects.filter(
        correcteur=correcteur,
        annee=year
    ).select_related('eleve', 'eleve__ecole').order_by('eleve__classe', 'eleve__nom')

    # Élèves avec notes
    eleves_avec_notes = set(Note.objects.filter(
        correcteur=correcteur,
        annee=year
    ).values_list('eleve_id', flat=True))

    # Statistiques
    total = assignations.count()
    corriges = len([a for a in assignations if a.eleve_id in eleves_avec_notes])
    en_attente = total - corriges
    progression = (corriges / total * 100) if total > 0 else 0

    context = {
        'assignations': assignations,
        'eleves_avec_notes': eleves_avec_notes,
        'correcteur': correcteur,
        'year': year,
        'total': total,
        'corriges': corriges,
        'en_attente': en_attente,
        'progression': progression,
        'years': range(datetime.now().year - 2, datetime.now().year + 2),
    }

    return render(request, 'grading/mes_eleves.html', context)

# ============== VUES POUR LE DASHBOARD DES ASSIGNATIONS ==============

@login_required
def assignations_dashboard(request):
    """Dashboard de gestion des assignations (admin et correcteurs)"""

    is_correcteur = hasattr(request.user, 'correcteur')
    if not request.user.is_staff and not is_correcteur:
        messages.error(request, '❌ Accès non autorisé.')
        return redirect('dashboard:home')

    year = int(request.GET.get('year', datetime.now().year))
    classe_filter = request.GET.get('classe', '')
    correcteur_filter = request.GET.get('correcteur', '')

    # Statistiques
    stats = AssignationCorrecteur.get_statistiques(year)

    # Liste des assignations
    assignations = AssignationCorrecteur.objects.filter(annee=year).select_related(
        'eleve', 'eleve__ecole', 'correcteur'
    ).order_by('correcteur__nom', 'eleve__classe', 'eleve__nom')

    if classe_filter:
        assignations = assignations.filter(eleve__classe=classe_filter)

    if correcteur_filter:
        assignations = assignations.filter(correcteur_id=correcteur_filter)

    # Si correcteur non-admin, ne montrer que ses assignations
    if is_correcteur and not request.user.is_staff:
        assignations = assignations.filter(correcteur=request.user.correcteur)

    # Élèves avec notes cette année
    eleves_avec_notes = set(Note.objects.filter(annee=year).values_list('eleve_id', flat=True))

    correcteurs = Correcteur.objects.all()

    # Élèves non assignés
    eleves_non_assignes = Eleve.objects.filter(
        statut_validation='valide',
        annee_participation=year
    ).exclude(
        assignations__annee=year
    ).select_related('ecole')

    context = {
        'assignations': assignations,
        'stats': stats,
        'correcteurs': correcteurs,
        'eleves_non_assignes': eleves_non_assignes,
        'eleves_avec_notes': eleves_avec_notes,
        'year': year,
        'classe_filter': classe_filter,
        'correcteur_filter': correcteur_filter,
        'is_admin': request.user.is_staff,
        'years': range(datetime.now().year - 2, datetime.now().year + 2),
    }

    return render(request, 'grading/assignations_dashboard.html', context)


@login_required
def distribuer_eleves(request):
    """Distribuer les élèves aux correcteurs (admin uniquement)"""
    if not request.user.is_staff:
        messages.error(request, '❌ Seuls les administrateurs peuvent distribuer les élèves.')
        return redirect('grading:assignations_dashboard')

    if request.method == 'POST':
        year = int(request.POST.get('year', datetime.now().year))
        classe = request.POST.get('classe', None)

        if classe == '':
            classe = None

        result = AssignationCorrecteur.distribuer_eleves(year, classe)

        if result['success']:
            messages.success(request, f"✅ {result['message']}")
            dist_msg = " | ".join([f"{k}: {v}" for k, v in result['distribution'].items()])
            messages.info(request, f"📊 Distribution: {dist_msg}")
        else:
            messages.warning(request, f"⚠️ {result['message']}")

    return redirect('grading:assignations_dashboard')


@login_required
def redistribuer_eleves(request):
    """Redistribuer tous les élèves (admin uniquement)"""
    if not request.user.is_staff:
        messages.error(request, '❌ Seuls les administrateurs peuvent redistribuer les élèves.')
        return redirect('grading:assignations_dashboard')

    if request.method == 'POST':
        year = int(request.POST.get('year', datetime.now().year))

        result = AssignationCorrecteur.redistribuer_tous(year)

        if result['success']:
            messages.success(request, f"✅ Redistribution effectuée: {result['message']}")
        else:
            messages.warning(request, f"⚠️ {result['message']}")

    return redirect('grading:assignations_dashboard')


@login_required
def changer_correcteur(request, pk):
    """Changer le correcteur d'une assignation (admin uniquement)"""
    if not request.user.is_staff:
        messages.error(request, '❌ Seuls les administrateurs peuvent changer les assignations.')
        return redirect('grading:assignations_dashboard')

    assignation = get_object_or_404(AssignationCorrecteur, pk=pk)

    if request.method == 'POST':
        nouveau_correcteur_id = request.POST.get('correcteur_id')
        nouveau_correcteur = get_object_or_404(Correcteur, pk=nouveau_correcteur_id)

        ancien = f"{assignation.correcteur.prenom} {assignation.correcteur.nom}"
        nouveau = f"{nouveau_correcteur.prenom} {nouveau_correcteur.nom}"
        eleve_nom = f"{assignation.eleve.prenom} {assignation.eleve.nom}"

        assignation.correcteur = nouveau_correcteur
        assignation.save()

        messages.success(request, f'✅ {eleve_nom} réassigné de {ancien} à {nouveau}.')

    return redirect('grading:assignations_dashboard')


@login_required
def supprimer_assignation(request, pk):
    """Supprimer une assignation (admin uniquement)"""
    if not request.user.is_staff:
        messages.error(request, '❌ Seuls les administrateurs peuvent supprimer les assignations.')
        return redirect('grading:assignations_dashboard')

    assignation = get_object_or_404(AssignationCorrecteur, pk=pk)

    if request.method == 'POST':
        eleve_nom = f"{assignation.eleve.prenom} {assignation.eleve.nom}"
        assignation.delete()
        messages.success(request, f'✅ Assignation de {eleve_nom} supprimée.')

    return redirect('grading:assignations_dashboard')

@login_required
def supprimer_toutes_assignations(request):
    """Supprimer toutes les assignations pour une année donnée"""
    if not request.user.is_staff:
        messages.error(request, 'Vous n\'avez pas la permission d\'effectuer cette action.')
        return redirect('grading:assignations_dashboard')

    if request.method == 'POST':
        year = request.POST.get('year', datetime.now().year)

        try:
            year = int(year)
            from .models import AssignationCorrecteur

            count = AssignationCorrecteur.objects.filter(annee=year).count()
            AssignationCorrecteur.objects.filter(annee=year).delete()

            messages.success(request, f'{count} assignation(s) supprimée(s) pour l\'année {year}.')
        except Exception as e:
            messages.error(request, f'Erreur lors de la suppression: {str(e)}')

    return redirect('grading:assignations_dashboard')