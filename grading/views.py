from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import models
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from datetime import datetime

from accounts.models import Correcteur
from accounts.roles import est_correcteur, est_organisation
from students.models import Eleve

from .models import Annee, AssignationCorrecteur, Note

def _annee_active():
    """Année de l'édition active (à défaut, l'année civile en cours)."""
    from .models import Annee
    annee = Annee.objects.filter(active=True).first()
    return annee.annee if annee else datetime.now().year


@login_required
def grading_dashboard(request):
    """Tableau de bord de correction.

    - Correcteur : ses copies assignées (anonymes) et son avancement.
    - Administration : vue d'ensemble de toutes les notes de l'édition.
    """
    annee = _annee_active()
    correcteur = getattr(request.user, 'correcteur', None)

    if correcteur is None and not est_organisation(request.user):
        messages.error(request, "Vous n'êtes pas un correcteur.")
        return redirect('dashboard:home')

    if correcteur is not None:
        assignations = (AssignationCorrecteur.objects
                        .filter(correcteur=correcteur, annee=annee)
                        .select_related('eleve')
                        .order_by('eleve__classe', 'eleve__code_eleve'))
        notes = {n.eleve_id: n for n in Note.objects.filter(correcteur=correcteur, annee=annee)}
        copies = [(a.eleve, notes.get(a.eleve_id)) for a in assignations]
        total = len(copies)
        corrigees = sum(1 for _, n in copies if n)
        moyenne = Note.objects.filter(correcteur=correcteur, annee=annee).aggregate(m=models.Avg('note'))['m']
        return render(request, 'grading/dashboard.html', {
            'mode': 'correcteur', 'annee': annee, 'copies': copies,
            'total': total, 'corrigees': corrigees, 'restantes': total - corrigees,
            'progression': round(100 * corrigees / total) if total else 0, 'moyenne': moyenne,
        })

    classe = request.GET.get('classe', '')
    notes = Note.objects.filter(annee=annee).select_related('eleve', 'eleve__ecole', 'correcteur')
    if classe in ('Première', 'Terminale'):
        notes = notes.filter(classe=classe)
    notes = notes.order_by('classe', 'rang_niveau', '-note')
    stats = Note.objects.filter(annee=annee).aggregate(
        m=models.Avg('note'), mx=models.Max('note'), mn=models.Min('note'), n=models.Count('id'))
    nb_valides = Eleve.objects.filter(annee_participation=annee, statut_validation='valide').count()
    return render(request, 'grading/dashboard.html', {
        'mode': 'admin', 'annee': annee, 'notes': notes, 'classe': classe, 'stats': stats,
        'nb_valides': nb_valides,
        'progression': round(100 * stats['n'] / nb_valides) if nb_valides else 0,
    })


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
                annee=_annee_active()
            ).exists():
                messages.error(request, "❌ Cet élève ne vous est pas assigné.")
                return redirect("grading:add_note")

            # Seules les candidatures validées sont corrigées
            if eleve.statut_validation != 'valide':
                messages.error(request, "Seules les copies des candidatures validées peuvent être notées.")
                return redirect("grading:add_note")

            # Une seule note par copie et par édition
            if Note.objects.filter(eleve=eleve, annee=eleve.annee_participation_id).exists():
                messages.error(request, f"La copie {eleve.code_eleve} a déjà une note. "
                                        "Utilisez « Modifier » si nécessaire.")
                return redirect("grading:add_note")

            note = Note(eleve=eleve, note=note_value, commentaire=commentaire, correcteur=correcteur)
            note.full_clean(exclude=['classe', 'annee'])
            note.save()
            Note.calculer_rang(note.classe, note.annee_id)

            # Message anonyme : le correcteur ne connaît que le code de la copie
            messages.success(request, f"Note enregistrée pour la copie {eleve.code_eleve}.")
            return redirect("grading:dashboard")

        except (Eleve.DoesNotExist, ValueError):
            messages.error(request, "Copie introuvable.")
        except ValidationError as e:
            messages.error(request, " ".join(e.message_dict.get('note', e.messages)))
        except IntegrityError:
            messages.error(request, "Cette copie a déjà une note.")

        return redirect("grading:add_note")

    # GET - Afficher seulement les élèves assignés
    eleves_assignes = Eleve.objects.filter(
        assignations__correcteur=correcteur,
        assignations__annee=_annee_active(),
        statut_validation='valide',
    ).exclude(
        id__in=Note.objects.values_list('eleve_id', flat=True)
    ).distinct().order_by('classe', 'code_eleve')

    return render(request, "grading/add_note.html", {"eleves": eleves_assignes})

@login_required
def edit_note(request, pk):
    """Modifier une note - vérification de l'assignation"""
    note = get_object_or_404(Note, pk=pk)

    try:
        correcteur = request.user.correcteur

        # Vérifier que la note appartient au correcteur ou que c'est un admin
        if note.correcteur != correcteur and not est_organisation(request.user):
            messages.error(request, 'Vous ne pouvez modifier que vos propres notes.')
            return redirect('grading:dashboard')

        # Vérifier que l'élève est toujours assigné au correcteur (pour les non-admins)
        if not est_organisation(request.user):
            if not AssignationCorrecteur.objects.filter(
                correcteur=correcteur,
                eleve=note.eleve,
                annee=_annee_active()
            ).exists():
                messages.error(request, "Cet élève ne vous est plus assigné.")
                return redirect('grading:dashboard')

    except Correcteur.DoesNotExist:
        if not est_organisation(request.user):
            messages.error(request, 'Permission refusée.')
            return redirect('dashboard:home')

    if request.method == 'POST':
        note.note = request.POST.get('note')
        note.commentaire = request.POST.get('commentaire', '')
        try:
            note.full_clean(exclude=['classe', 'annee'])
        except ValidationError as e:
            messages.error(request, " ".join(e.message_dict.get('note', e.messages)))
            return render(request, 'grading/edit_note.html', {'note': note})
        note.save()
        Note.calculer_rang(note.classe, note.annee_id)
        messages.success(request, f'Note de la copie {note.eleve.code_eleve} modifiée.')
        return redirect('grading:dashboard')

    return render(request, 'grading/edit_note.html', {'note': note})

@login_required
def delete_note(request, pk):
    """Supprimer une note - vérification de l'assignation"""
    note = get_object_or_404(Note, pk=pk)

    try:
        correcteur = request.user.correcteur

        # Vérifier que la note appartient au correcteur ou que c'est un admin
        if note.correcteur != correcteur and not est_organisation(request.user):
            messages.error(request, 'Vous ne pouvez supprimer que vos propres notes.')
            return redirect('grading:dashboard')

        # Vérifier que l'élève est toujours assigné au correcteur (pour les non-admins)
        if not est_organisation(request.user):
            if not AssignationCorrecteur.objects.filter(
                correcteur=correcteur,
                eleve=note.eleve,
                annee=_annee_active()
            ).exists():
                messages.error(request, "Cet élève ne vous est plus assigné.")
                return redirect('grading:dashboard')

    except Correcteur.DoesNotExist:
        if not est_organisation(request.user):
            messages.error(request, 'Permission refusée.')
            return redirect('dashboard:home')

    if request.method == 'POST':
        classe = note.classe
        annee = note.annee_id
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
        notes = Note.objects.filter(correcteur=correcteur).select_related('eleve').order_by('-annee_id', 'classe', '-note')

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

    year = int(request.GET.get('year', _annee_active()))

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
        'years': Annee.objects.order_by('-annee').values_list('annee', flat=True),
    }

    return render(request, 'grading/mes_eleves.html', context)

# ============== VUES POUR LE DASHBOARD DES ASSIGNATIONS ==============

@login_required
def assignations_dashboard(request):
    """Dashboard de gestion des assignations (admin et correcteurs)"""

    is_correcteur = est_correcteur(request.user)
    if not est_organisation(request.user) and not is_correcteur:
        messages.error(request, '❌ Accès non autorisé.')
        return redirect('dashboard:home')

    year = int(request.GET.get('year', _annee_active()))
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
    if is_correcteur and not est_organisation(request.user):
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
        'is_admin': est_organisation(request.user),
        'years': Annee.objects.order_by('-annee').values_list('annee', flat=True),
    }

    return render(request, 'grading/assignations_dashboard.html', context)


@login_required
def distribuer_eleves(request):
    """Distribuer les élèves aux correcteurs (admin uniquement)"""
    if not est_organisation(request.user):
        messages.error(request, '❌ Seuls les administrateurs peuvent distribuer les élèves.')
        return redirect('grading:assignations_dashboard')

    if request.method == 'POST':
        year = int(request.POST.get('year', _annee_active()))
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
    if not est_organisation(request.user):
        messages.error(request, '❌ Seuls les administrateurs peuvent redistribuer les élèves.')
        return redirect('grading:assignations_dashboard')

    if request.method == 'POST':
        year = int(request.POST.get('year', _annee_active()))

        result = AssignationCorrecteur.redistribuer_tous(year)

        if result['success']:
            messages.success(request, f"✅ Redistribution effectuée: {result['message']}")
        else:
            messages.warning(request, f"⚠️ {result['message']}")

    return redirect('grading:assignations_dashboard')


@login_required
def changer_correcteur(request, pk):
    """Changer le correcteur d'une assignation (admin uniquement)"""
    if not est_organisation(request.user):
        messages.error(request, '❌ Seuls les administrateurs peuvent changer les assignations.')
        return redirect('grading:assignations_dashboard')

    assignation = get_object_or_404(AssignationCorrecteur, pk=pk)

    if request.method == 'POST':
        nouveau_correcteur_id = request.POST.get('correcteur_id')
        nouveau_correcteur = get_object_or_404(Correcteur, pk=nouveau_correcteur_id)

        if not nouveau_correcteur.user.is_active:
            messages.error(request, "Ce correcteur est désactivé.")
            return redirect('grading:assignations_dashboard')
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
    if not est_organisation(request.user):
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
    if not est_organisation(request.user):
        messages.error(request, 'Vous n\'avez pas la permission d\'effectuer cette action.')
        return redirect('grading:assignations_dashboard')

    if request.method == 'POST':
        year = request.POST.get('year', _annee_active())

        try:
            year = int(year)
            from .models import AssignationCorrecteur

            count = AssignationCorrecteur.objects.filter(annee=year).count()
            AssignationCorrecteur.objects.filter(annee=year).delete()

            messages.success(request, f'{count} assignation(s) supprimée(s) pour l\'année {year}.')
        except Exception as e:
            messages.error(request, f'Erreur lors de la suppression: {str(e)}')

    return redirect('grading:assignations_dashboard')